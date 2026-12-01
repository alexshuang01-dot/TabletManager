from datetime import date

from .conftest import login


def _setup(client):
    admin, li, wang = login(client, "张管理"), login(client, "李销售"), login(client, "王销售")
    emps = {e["name"]: e["id"] for e in client.get("/api/employees/manage?include_inactive=true", headers=admin).json()}
    devs = sorted(d["id"] for d in client.get("/api/devices", headers=admin).json())
    return admin, li, wang, emps, devs


def _loan(client, admin, sales, device_ids):
    req = client.post("/api/loan-requests", headers=sales, json={
        "activity_name": "展会", "activity_date": str(date.today()), "start_date": str(date.today()),
        "due_date": str(date.today()), "quantity": len(device_ids),
    }).json()
    assert client.post(f"/api/loan-requests/{req['id']}/approve", headers=admin, json={"device_ids": device_ids}).status_code == 200


def test_create_edit_and_list(client):
    admin, li, *_ = _setup(client)
    r = client.post("/api/employees", headers=admin, json={"name": " 赵销售 ", "department": "销售三部", "mobile": "13800000000"})
    assert r.status_code == 201 and r.json()["name"] == "赵销售"
    zid = r.json()["id"]
    r = client.patch(f"/api/employees/{zid}", headers=admin, json={"department": "销售一部", "dingtalk_userid": "zhao01"})
    assert r.json()["department"] == "销售一部" and r.json()["dingtalk_userid"] == "zhao01"
    # 钉钉 UserID 唯一
    assert client.post("/api/employees", headers=admin, json={"name": "x", "dingtalk_userid": "zhao01"}).status_code == 409
    assert [e["name"] for e in client.get("/api/employees/manage?q=销售一部", headers=admin).json()] == ["李销售", "赵销售"]
    assert client.get("/api/employees/manage", headers=li).status_code == 403


def test_admin_safety_rules(client):
    admin, _, _, emps, _ = _setup(client)
    me = emps["张管理"]
    assert client.post(f"/api/employees/{me}/deactivate", headers=admin, json={}).status_code == 409
    assert client.patch(f"/api/employees/{me}", headers=admin, json={"role": "sales"}).status_code == 409
    # 提拔一个新管理员后，可以停用另一个管理员
    assert client.patch(f"/api/employees/{emps['李销售']}", headers=admin, json={"role": "admin"}).status_code == 200


def test_offboard_handles_all_device_states(client):
    admin, li, wang, emps, devs = _setup(client)
    d_assigned, d_pending, d_lent_out = devs
    # 李销售：一台长期配备、一台待签收、一台自己的配备被借给王销售
    for d in (d_assigned, d_lent_out):
        client.post(f"/api/devices/{d}/assign", headers=admin, json={"employee_id": emps["李销售"]})
        client.post(f"/api/my/devices/{d}/sign", headers=li)
    client.post(f"/api/devices/{d_pending}/assign", headers=admin, json={"employee_id": emps["李销售"]})
    _loan(client, admin, wang, [d_lent_out])
    client.post(f"/api/my/devices/{d_lent_out}/sign", headers=wang)
    client.post("/api/applications", headers=li, json={"reason": "再要一台"})

    h = client.get(f"/api/employees/{emps['李销售']}/holdings", headers=admin).json()
    assert len(h["devices"]) == 3 and h["pending_applications"] == 1

    r = client.post(f"/api/employees/{emps['李销售']}/deactivate", headers=admin, json={"reason": "离职"})
    assert r.status_code == 200, r.text
    res = r.json()
    codes = {d["id"]: d["code"] for d in client.get("/api/devices", headers=admin).json()}
    assert res["recalled"] == [codes[d_assigned]]
    assert res["cancelled_assign"] == [codes[d_pending]]
    assert res["cancelled_requests"] == 1
    assert [f["code"] for f in res["follow_up"]] == [codes[d_lent_out]]

    status = {d["id"]: d["status"] for d in client.get("/api/devices", headers=admin).json()}
    assert status == {d_assigned: "returning", d_pending: "in_stock", d_lent_out: "loaned"}

    # 停用后不能登录、不能被分配
    assert client.get("/api/my/devices", headers=li).status_code == 401
    assert all(e["name"] != "李销售" for e in client.get("/api/employees?role=sales", headers=admin).json())
    assert client.post(f"/api/devices/{d_pending}/assign", headers=admin, json={"employee_id": emps["李销售"]}).status_code == 409

    # 借给王销售的那台归还验收后，不再回到李销售，而是直接回库
    d = client.post(f"/api/devices/{d_lent_out}/accept-loan", headers=admin, json={}).json()
    assert d["status"] == "in_stock" and d["owner"] is None
    actions = [t["action"] for t in reversed(client.get(f"/api/devices/{d_lent_out}/transactions", headers=admin).json())]
    assert actions[-3:] == ["loan_accept", "recall", "accept_return"]


def test_offboard_borrower_and_keep_option(client):
    admin, li, wang, emps, devs = _setup(client)
    # 王销售：一台长期配备（选择不回收），一台借用待签收，一台借用中
    client.post(f"/api/devices/{devs[0]}/assign", headers=admin, json={"employee_id": emps["王销售"]})
    client.post(f"/api/my/devices/{devs[0]}/sign", headers=wang)
    _loan(client, admin, wang, [devs[1], devs[2]])
    client.post(f"/api/my/devices/{devs[2]}/sign", headers=wang)

    res = client.post(f"/api/employees/{emps['王销售']}/deactivate", headers=admin,
                      json={"recall_owned": False}).json()
    assert res["recalled"] == [] and len(res["cancelled_loans"]) == 1
    assert {f["note"][:5] for f in res["follow_up"]} == {"长期配备中", "借用中，需"}

    # 重新启用
    r = client.post(f"/api/employees/{emps['王销售']}/activate", headers=admin)
    assert r.json()["active"] is True and r.json()["owned_count"] == 1
