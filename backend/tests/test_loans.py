from datetime import date, timedelta

from .conftest import login

TODAY = date.today()


def _ids(client, admin):
    emps = {e["name"]: e["id"] for e in client.get("/api/employees", headers=admin).json()}
    devs = sorted(client.get("/api/devices", headers=admin).json(), key=lambda d: d["id"])
    return emps, [d["id"] for d in devs]


def _request(client, headers, **kw):
    body = {
        "activity_name": "春季车展", "activity_date": str(TODAY + timedelta(days=3)), "location": "国展中心",
        "start_date": str(TODAY), "due_date": str(TODAY + timedelta(days=5)), "quantity": 2,
        "users": "李销售、实习生小赵",
    } | kw
    return client.post("/api/loan-requests", headers=headers, json=body)


def test_loan_from_stock_full_flow(client):
    admin, li = login(client, "张管理"), login(client, "李销售")
    _, devs = _ids(client, admin)

    r = _request(client, li)
    assert r.status_code == 201, r.text
    req = r.json()
    assert req["activity"]["name"] == "春季车展" and req["status"] == "pending"

    # 超过申请数量不允许
    r = client.post(f"/api/loan-requests/{req['id']}/approve", headers=admin, json={"device_ids": devs})
    assert r.status_code == 409

    r = client.post(f"/api/loan-requests/{req['id']}/approve", headers=admin, json={"device_ids": devs[:2]})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "approved" and len(r.json()["loans"]) == 2

    mine = {d["id"]: d["status"] for d in client.get("/api/my/devices", headers=li).json()}
    assert mine == {devs[0]: "loan_pending", devs[1]: "loan_pending"}

    for did in devs[:2]:
        assert client.post(f"/api/my/devices/{did}/sign", headers=li).json()["status"] == "loaned"

    # 一台由销售点归还后验收，另一台管理员直接验收
    assert client.post(f"/api/my/devices/{devs[0]}/return", headers=li, json={}).json()["status"] == "loan_returning"
    for did in devs[:2]:
        d = client.post(f"/api/devices/{did}/accept-loan", headers=admin, json={}).json()
        assert d["status"] == "in_stock" and d["holder"] is None

    req = client.get("/api/loan-requests/mine", headers=li).json()[0]
    assert req["status"] == "completed"
    hist = [h["action"] for h in reversed(client.get(f"/api/devices/{devs[0]}/transactions", headers=admin).json())]
    assert hist == ["stock_in", "loan_out", "loan_sign", "loan_return_request", "loan_accept"]


def test_loan_does_not_override_long_term_assignment(client):
    """PRD 3.4：临时借用不能覆盖长期配备关系。"""
    admin, li, wang = login(client, "张管理"), login(client, "李销售"), login(client, "王销售")
    emps, devs = _ids(client, admin)
    did = devs[0]

    # 设备长期配备给王销售
    client.post(f"/api/devices/{did}/assign", headers=admin, json={"employee_id": emps["王销售"]})
    client.post(f"/api/my/devices/{did}/sign", headers=wang)

    # 李销售借用，管理员把王销售的设备临时调出
    req = _request(client, li, quantity=1).json()
    r = client.post(f"/api/loan-requests/{req['id']}/approve", headers=admin, json={"device_ids": [did]})
    assert r.status_code == 200, r.text
    loan = r.json()["loans"][0]
    assert loan["original_owner"]["name"] == "王销售"
    assert loan["device"]["owner"]["name"] == "王销售"
    assert loan["device"]["holder"]["name"] == "李销售"

    # 借出期间王销售不能归还/被回收
    assert client.post(f"/api/my/devices/{did}/return", headers=wang, json={}).status_code == 409
    assert client.post(f"/api/devices/{did}/recall", headers=admin, json={"reason": "x"}).status_code == 409

    client.post(f"/api/my/devices/{did}/sign", headers=li)
    d = client.post(f"/api/devices/{did}/accept-loan", headers=admin, json={}).json()
    # 验收后回到王销售手中，恢复长期配备
    assert d["status"] == "assigned"
    assert d["owner"]["name"] == "王销售" and d["holder"]["name"] == "王销售"


def test_cannot_lend_to_owner_and_cancel_restores(client):
    admin, li = login(client, "张管理"), login(client, "李销售")
    emps, devs = _ids(client, admin)
    did = devs[0]
    client.post(f"/api/devices/{did}/assign", headers=admin, json={"employee_id": emps["李销售"]})
    client.post(f"/api/my/devices/{did}/sign", headers=li)

    req = _request(client, li, quantity=1).json()
    r = client.post(f"/api/loan-requests/{req['id']}/approve", headers=admin, json={"device_ids": [did]})
    assert r.status_code == 409  # 不能借给配备人本人

    # 借给王销售后撤销，设备回到李销售
    wang = login(client, "王销售")
    req2 = _request(client, wang, quantity=1).json()
    client.post(f"/api/loan-requests/{req2['id']}/approve", headers=admin, json={"device_ids": [did]})
    d = client.post(f"/api/devices/{did}/cancel-loan", headers=admin, json={}).json()
    assert d["status"] == "assigned" and d["holder"]["name"] == "李销售"
    assert client.get("/api/loan-requests/mine", headers=wang).json()[0]["status"] == "completed"


def test_validation_overdue_and_isolation(client):
    admin, li, wang = login(client, "张管理"), login(client, "李销售"), login(client, "王销售")
    _, devs = _ids(client, admin)

    # 归还日期早于开始日期
    assert _request(client, li, due_date=str(TODAY - timedelta(days=1))).status_code == 422
    # 管理员不能提借用申请
    assert _request(client, admin).status_code == 403

    # 已逾期的借用
    req = _request(client, li, start_date=str(TODAY - timedelta(days=10)),
                   due_date=str(TODAY - timedelta(days=2)), quantity=1).json()
    client.post(f"/api/loan-requests/{req['id']}/approve", headers=admin, json={"device_ids": [devs[0]]})
    loans = client.get("/api/loans", headers=admin).json()
    assert loans[0]["overdue"] is True
    assert client.get("/api/stats/dashboard", headers=admin).json()["overdue_loans"] == 1
    assert client.get("/api/my/loans", headers=li).json()[0]["overdue"] is True

    # 同名同日活动合并
    _request(client, wang, quantity=1)
    acts = client.get("/api/activities", headers=admin).json()
    assert len(acts) == 1 and acts[0]["request_count"] == 2

    # 隔离：王销售看不到李销售的申请和借用
    assert all(r["applicant"]["name"] == "王销售" for r in client.get("/api/loan-requests/mine", headers=wang).json())
    assert client.get("/api/my/loans", headers=wang).json() == []
    assert client.post(f"/api/my/devices/{devs[0]}/sign", headers=wang).status_code == 404
    assert client.post(f"/api/loan-requests/{req['id']}/cancel", headers=wang).status_code == 404
    assert client.get("/api/loan-requests", headers=li).status_code == 403
