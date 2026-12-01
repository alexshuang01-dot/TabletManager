import io
from datetime import UTC, date, datetime, timedelta

from openpyxl import load_workbook
from sqlalchemy import update

from app.db import SessionLocal
from app.models import DeviceTransaction

from .conftest import login


def _setup(client):
    admin, li = login(client, "张管理"), login(client, "李销售")
    emps = {e["name"]: e["id"] for e in client.get("/api/employees", headers=admin).json()}
    devs = sorted(d["id"] for d in client.get("/api/devices", headers=admin).json())
    return admin, li, emps, devs


def _month_ago(n: int) -> datetime:
    today = date.today().replace(day=15)
    y, m = today.year, today.month - n
    while m <= 0:
        y, m = y - 1, m + 12
    return datetime(y, m, 15, 4, tzinfo=UTC)


def test_overview(client):
    admin, li, emps, devs = _setup(client)
    client.post(f"/api/devices/{devs[0]}/assign", headers=admin, json={"employee_id": emps["李销售"]})
    client.post(f"/api/my/devices/{devs[0]}/sign", headers=li)
    client.post(f"/api/devices/{devs[2]}/scrap", headers=admin, json={"reason": "坏了"})

    o = client.get("/api/stats/overview", headers=admin).json()
    assert o["total"] == 3 and o["by_status"]["assigned"] == 1
    assert o["utilization"] == 0.5  # 1 / (3 - 1 报废)
    assert o["by_department"] == [{"department": "销售一部", "count": 1}]
    assert {m["model"]: (m["total"], m["in_use"]) for m in o["by_model"]} == {
        "Apple iPad Air 11": (1, 1), "Apple iPad 10": (1, 0),
    }
    li_row = next(h for h in o["holders"] if h["name"] == "李销售")
    assert li_row["owned"] == 1 and li_row["max_idle_days"] == 0
    assert o["idle_levels"][0] == 1 and len(o["idle_level_labels"]) == 5
    assert client.get("/api/stats/overview", headers=li).status_code == 403


def test_trend_replays_history(client):
    admin, li, emps, devs = _setup(client)
    # 三台设备三个月前入库；两个月前一台被配备；本月这台被回收入库
    with SessionLocal() as db:
        db.execute(update(DeviceTransaction).values(created_at=_month_ago(3)))
        db.commit()
    client.post(f"/api/devices/{devs[0]}/assign", headers=admin, json={"employee_id": emps["李销售"]})
    client.post(f"/api/my/devices/{devs[0]}/sign", headers=li)
    with SessionLocal() as db:
        db.execute(update(DeviceTransaction).where(DeviceTransaction.action.in_(["assign", "sign"]))
                   .values(created_at=_month_ago(2)))
        db.commit()
    client.post(f"/api/devices/{devs[0]}/recall", headers=admin, json={"reason": "x"})
    client.post(f"/api/devices/{devs[0]}/accept-return", headers=admin, json={})

    t = client.get("/api/stats/trend?months=4", headers=admin).json()
    assert len(t) == 4
    assert [p["stock_in"] for p in t] == [3, 0, 0, 0]
    assert [p["assigned"] for p in t] == [0, 1, 0, 0]
    assert [p["returned"] for p in t] == [0, 0, 0, 1]
    # 月末使用率：3 个月前 0；2 个月前和上个月 1/3；本月回收后 0
    assert [p["utilization"] for p in t] == [0.0, 0.3333, 0.3333, 0.0]
    assert t[-1]["month"] == f"{date.today():%Y-%m}"


def test_transactions_search_and_export(client):
    admin, li, emps, devs = _setup(client)
    client.post(f"/api/devices/{devs[0]}/assign", headers=admin, json={"employee_id": emps["李销售"]})
    client.post(f"/api/my/devices/{devs[0]}/sign", headers=li)

    all_tx = client.get("/api/stats/transactions?page_size=2", headers=admin).json()
    assert all_tx["total"] == 5 and len(all_tx["items"]) == 2
    assert all_tx["items"][0]["action"] == "sign" and all_tx["items"][0]["device"]["code"].startswith("TB-")

    mine = client.get(f"/api/stats/transactions?employee_id={emps['李销售']}", headers=admin).json()
    assert [i["action"] for i in mine["items"]] == ["sign", "assign"]
    assert client.get("/api/stats/transactions?action=stock_in", headers=admin).json()["total"] == 3
    assert client.get("/api/stats/transactions?q=DMPXK5", headers=admin).json()["total"] == 1
    tomorrow = date.today() + timedelta(days=1)
    assert client.get(f"/api/stats/transactions?date_from={tomorrow}", headers=admin).json()["total"] == 0
    assert client.get(f"/api/stats/transactions?date_to={date.today()}", headers=admin).json()["total"] == 5

    r = client.get(f"/api/stats/export/transactions?employee_id={emps['李销售']}", headers=admin)
    ws = load_workbook(io.BytesIO(r.content)).active
    assert ws["A1"].value == "时间" and ws.max_row == 3
    assert ws["D2"].value == "签收" and ws["H2"].value == "李销售"

    r = client.get("/api/stats/export/devices", headers=admin)
    ws = load_workbook(io.BytesIO(r.content)).active
    rows = {row[0]: row for row in ws.iter_rows(min_row=2, values_only=True)}
    assert len(rows) == 3
    row = next(r for r in rows.values() if r[7] == "长期配备")
    assert row[8] == "李销售" and row[14] == 0 and row[15] == "正常"
    assert client.get("/api/stats/export/devices", headers=li).status_code == 403
