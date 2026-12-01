from .conftest import login


def test_full_long_term_chain(client):
    admin = login(client, "张管理")
    li = login(client, "李销售")
    wang = login(client, "王销售")

    # 1. 管理员入库，编号自动生成
    r = client.post("/api/devices", headers=admin, json={"brand": "Apple", "model": "iPad mini", "sn": "SN-T-001"})
    assert r.status_code == 201, r.text
    dev = r.json()
    assert dev["status"] == "in_stock"
    assert dev["code"].startswith("TB-")

    # 2. 销售申请
    r = client.post("/api/applications", headers=li, json={"reason": "新入职需要演示设备"})
    assert r.status_code == 201
    app_id = r.json()["id"]

    # 3. 管理员审批并指定设备
    r = client.post(f"/api/applications/{app_id}/approve", headers=admin, json={"device_id": dev["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "approved"

    # 4. 销售看到待签收设备，另一个销售看不到
    mine = client.get("/api/my/devices", headers=li).json()
    assert [d["status"] for d in mine if d["id"] == dev["id"]] == ["pending_sign"]
    assert all(d["id"] != dev["id"] for d in client.get("/api/my/devices", headers=wang).json())
    assert client.post(f"/api/my/devices/{dev['id']}/sign", headers=wang).status_code == 404

    # 5. 签收
    r = client.post(f"/api/my/devices/{dev['id']}/sign", headers=li)
    assert r.status_code == 200 and r.json()["status"] == "assigned"
    assert r.json()["owner"]["name"] == "李销售"

    # 6. 重复签收被拒绝
    assert client.post(f"/api/my/devices/{dev['id']}/sign", headers=li).status_code == 409

    # 7. 销售归还 -> 管理员验收 -> 回到库存
    r = client.post(f"/api/my/devices/{dev['id']}/return", headers=li, json={"reason": "转岗"})
    assert r.json()["status"] == "returning"
    r = client.post(f"/api/devices/{dev['id']}/accept-return", headers=admin, json={})
    assert r.json()["status"] == "in_stock" and r.json()["owner"] is None

    # 8. 流转记录完整可追溯
    hist = client.get(f"/api/devices/{dev['id']}/transactions", headers=admin).json()
    assert [h["action"] for h in reversed(hist)] == ["stock_in", "assign", "sign", "return_request", "accept_return"]
    assert all(h["operator"] for h in hist)


def test_admin_recall_and_dashboard(client):
    admin = login(client, "张管理")
    wang = login(client, "王销售")
    devices = client.get("/api/devices", headers=admin).json()
    did = devices[0]["id"]
    wang_id = next(u["id"] for u in client.get("/api/employees", headers=admin).json() if u["name"] == "王销售")

    client.post(f"/api/devices/{did}/assign", headers=admin, json={"employee_id": wang_id})
    client.post(f"/api/my/devices/{did}/sign", headers=wang)

    # 回收必须填原因
    assert client.post(f"/api/devices/{did}/recall", headers=admin, json={}).status_code == 422
    r = client.post(f"/api/devices/{did}/recall", headers=admin, json={"reason": "闲置超过90天"})
    assert r.json()["status"] == "returning"

    stats = client.get("/api/stats/dashboard", headers=admin).json()
    assert stats["total"] == 3
    assert stats["returning"] == 1


def test_permissions(client):
    li = login(client, "李销售")
    assert client.get("/api/devices", headers=li).status_code == 403
    assert client.get("/api/stats/dashboard", headers=li).status_code == 403
    assert client.get("/api/devices").status_code == 401


def test_cannot_assign_device_twice(client):
    admin = login(client, "张管理")
    emps = client.get("/api/employees?role=sales", headers=admin).json()
    did = client.get("/api/devices", headers=admin).json()[0]["id"]
    assert client.post(f"/api/devices/{did}/assign", headers=admin, json={"employee_id": emps[0]["id"]}).status_code == 200
    r = client.post(f"/api/devices/{did}/assign", headers=admin, json={"employee_id": emps[1]["id"]})
    assert r.status_code == 409
    # 撤销后可以重新分配
    assert client.post(f"/api/devices/{did}/cancel-assign", headers=admin, json={}).status_code == 200
    assert client.post(f"/api/devices/{did}/assign", headers=admin, json={"employee_id": emps[1]["id"]}).status_code == 200
