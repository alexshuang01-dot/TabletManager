import io
import struct
import zlib

from openpyxl import Workbook, load_workbook

from .conftest import login


def _png() -> bytes:
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    raw = b"\x00\xff\x00\x00"
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _xlsx(rows, header=None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(header or ["品牌*", "型号*", "SN序列号*", "IMEI", "颜色", "存储容量", "采购日期", "采购价格", "配件清单", "备注"])
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _upload(client, headers, data, dry_run):
    return client.post(f"/api/devices/import?dry_run={str(dry_run).lower()}", headers=headers,
                       files={"file": ("devices.xlsx", data, "application/octet-stream")})


def test_edit_and_scrap(client):
    admin, li = login(client, "张管理"), login(client, "李销售")
    devs = sorted(client.get("/api/devices", headers=admin).json(), key=lambda d: d["id"])
    d0, d1 = devs[0]["id"], devs[1]["id"]

    r = client.patch(f"/api/devices/{d0}", headers=admin, json={"sn": "NEW-SN-1", "remark": "屏幕有划痕"})
    assert r.json()["sn"] == "NEW-SN-1" and r.json()["remark"] == "屏幕有划痕"
    assert client.patch(f"/api/devices/{d1}", headers=admin, json={"sn": "NEW-SN-1"}).status_code == 409
    # 状态不能通过编辑修改
    client.patch(f"/api/devices/{d0}", headers=admin, json={"status": "scrapped"})
    assert client.get(f"/api/devices/{d0}", headers=admin).json()["status"] == "in_stock"

    # 报废必须填原因；配备中的设备不能报废
    assert client.post(f"/api/devices/{d0}/scrap", headers=admin, json={}).status_code == 422
    li_id = next(e["id"] for e in client.get("/api/employees", headers=admin).json() if e["name"] == "李销售")
    client.post(f"/api/devices/{d1}/assign", headers=admin, json={"employee_id": li_id})
    assert client.post(f"/api/devices/{d1}/scrap", headers=admin, json={"reason": "坏了"}).status_code == 409
    r = client.post(f"/api/devices/{d0}/scrap", headers=admin, json={"reason": "主板损坏无法维修"})
    assert r.json()["status"] == "scrapped"
    # 报废后不能再分配
    assert client.post(f"/api/devices/{d0}/assign", headers=admin, json={"employee_id": li_id}).status_code == 409
    assert client.get("/api/stats/dashboard", headers=admin).json()["by_status"]["scrapped"] == 1
    assert client.post(f"/api/devices/{d0}/scrap", headers=li, json={"reason": "x"}).status_code == 403


def test_photos(client):
    admin, li, wang = login(client, "张管理"), login(client, "李销售"), login(client, "王销售")
    did = client.get("/api/devices", headers=admin).json()[0]["id"]
    up = lambda h, data, name="a.png": client.post(f"/api/devices/{did}/photos", headers=h, files={"file": (name, data)})

    r = up(admin, _png())
    assert r.status_code == 201 and r.json()["content_type"] == "image/png"
    pid = r.json()["id"]
    # 伪装成图片的文本文件被拒绝
    assert up(admin, b"<script>alert(1)</script>", "evil.png").status_code == 409
    assert up(li, _png()).status_code == 403

    got = client.get(f"/api/photos/{pid}", headers=admin)
    assert got.status_code == 200 and got.content == _png()

    # 销售：只有配备人/持有人能看
    li_id = next(e["id"] for e in client.get("/api/employees", headers=admin).json() if e["name"] == "李销售")
    assert client.get(f"/api/photos/{pid}", headers=li).status_code == 404
    client.post(f"/api/devices/{did}/assign", headers=admin, json={"employee_id": li_id})
    assert client.get(f"/api/photos/{pid}", headers=li).status_code == 200
    assert len(client.get(f"/api/devices/{did}/photos", headers=li).json()) == 1
    assert client.get(f"/api/devices/{did}/photos", headers=wang).status_code == 404

    assert client.delete(f"/api/photos/{pid}", headers=admin).status_code == 204
    assert client.get(f"/api/photos/{pid}", headers=admin).status_code == 404


def test_import_template_roundtrip(client):
    admin = login(client, "张管理")
    r = client.get("/api/devices/import-template", headers=admin)
    assert r.status_code == 200
    ws = load_workbook(io.BytesIO(r.content)).active
    assert ws["A1"].value == "品牌*" and ws["C2"].value  # 带示例行
    # 模板原样上传：示例行可以通过校验
    res = _upload(client, admin, r.content, dry_run=True).json()
    assert res["errors"] == [] and res["total"] == 1


def test_import_validation_is_all_or_nothing(client):
    admin = login(client, "张管理")
    before = len(client.get("/api/devices", headers=admin).json())
    data = _xlsx([
        ["Apple", "iPad 11", "IMP-001", None, "银色", "128GB", "2026-11-05", 2999, None, None],
        [None, "iPad 11", "IMP-002"],                                  # 缺品牌
        ["Apple", "iPad 11", "IMP-001"],                               # 表内 SN 重复
        ["Apple", "iPad 11", "DMPXK1A2B3C4"],                          # 与库中重复
        ["Apple", "iPad 11", "IMP-003", None, None, None, "11月5日", "abc"],  # 日期、价格错误
        [None, None, None],                                            # 空行忽略
    ])
    res = _upload(client, admin, data, dry_run=False).json()
    assert {(e["row"], e["field"]) for e in res["errors"]} == {
        (3, "品牌"), (4, "SN序列号"), (5, "SN序列号"), (6, "采购日期"), (6, "采购价格"),
    }
    assert res["created"] == []
    assert len(client.get("/api/devices", headers=admin).json()) == before

    # 缺少必填列
    bad = _upload(client, admin, _xlsx([["a", "b"]], header=["品牌", "型号"]), dry_run=True).json()
    assert bad["errors"][0]["field"] == "SN序列号"
    # 不是 Excel
    assert _upload(client, admin, b"not excel", dry_run=True).json()["errors"][0]["field"] == "文件"


def test_import_success(client):
    admin = login(client, "张管理")
    data = _xlsx([
        ["Apple", "iPad 11", 123456789012, None, None, None, "2026/11/05", "¥3,299.5"],  # 数字 SN
        ["Huawei", "MatePad", "IMP-B", "86000000000001"],
    ])
    assert _upload(client, admin, data, dry_run=True).json() == {"total": 2, "errors": [], "created": []}
    res = _upload(client, admin, data, dry_run=False).json()
    assert len(res["created"]) == 2 and res["created"][0].endswith("0004")
    dev = next(d for d in client.get("/api/devices", headers=admin).json() if d["code"] == res["created"][0])
    assert dev["sn"] == "123456789012" and dev["purchase_price"] == "3299.50" and dev["purchase_date"] == "2026-11-05"
    hist = client.get(f"/api/devices/{dev['id']}/transactions", headers=admin).json()
    assert hist[0]["action"] == "stock_in" and "批量导入" in hist[0]["reason"]
    # 再次导入同一文件 -> 全部报重复
    again = _upload(client, admin, data, dry_run=False).json()
    assert len(again["errors"]) == 3 and again["created"] == []  # 2 个 SN + 1 个 IMEI
