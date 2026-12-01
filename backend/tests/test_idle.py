from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from app.db import SessionLocal
from app.models import DeviceAssignment, DeviceUsageReport

from .conftest import login


def _assign_and_sign(client, admin, sales_headers, device_id, emp_id):
    assert client.post(f"/api/devices/{device_id}/assign", headers=admin, json={"employee_id": emp_id}).status_code == 200
    assert client.post(f"/api/my/devices/{device_id}/sign", headers=sales_headers).status_code == 200


def _age_signed(device_id, days):
    with SessionLocal() as db:
        db.execute(
            update(DeviceAssignment)
            .where(DeviceAssignment.device_id == device_id)
            .values(signed_at=datetime.now(UTC) - timedelta(days=days))
        )
        db.commit()


def _setup(client):
    admin, li, wang = login(client, "张管理"), login(client, "李销售"), login(client, "王销售")
    emps = {e["name"]: e["id"] for e in client.get("/api/employees", headers=admin).json()}
    devs = sorted(d["id"] for d in client.get("/api/devices", headers=admin).json())
    return admin, li, wang, emps, devs


def test_idle_levels_and_confirm_use(client):
    admin, li, wang, emps, devs = _setup(client)
    _assign_and_sign(client, admin, li, devs[0], emps["李销售"])
    _assign_and_sign(client, admin, wang, devs[1], emps["王销售"])
    _age_signed(devs[0], 95)
    _age_signed(devs[1], 20)

    rows = client.get("/api/idle/devices", headers=admin).json()
    assert [(r["device"]["id"], r["idle_days"], r["level_label"]) for r in rows] == [
        (devs[0], 95, "建议回收"),
        (devs[1], 20, "关注"),
    ]
    assert rows[0]["last_used_source"] == "签收"
    stats = client.get("/api/stats/dashboard", headers=admin).json()
    assert stats["idle_warning"] == 2 and stats["idle_suggest_recall"] == 1

    # 销售确认在用 -> 清零
    assert client.post(f"/api/my/devices/{devs[0]}/confirm-use", headers=li, json={}).status_code == 204
    mine = client.get("/api/my/usage", headers=li).json()
    assert len(mine) == 1 and mine[0]["idle_days"] == 0 and mine[0]["last_used_source"] == "确认在用"

    # 不能替别人确认；别人看不到我的闲置数据
    assert client.post(f"/api/my/devices/{devs[1]}/confirm-use", headers=li, json={}).status_code == 404
    assert [r["device"]["id"] for r in client.get("/api/my/usage", headers=wang).json()] == [devs[1]]

    # 系统不自动回收
    assert client.get("/api/devices", headers=admin).json()[-1]["status"] == "assigned"


def test_thresholds_configurable(client):
    admin, li, _, emps, devs = _setup(client)
    _assign_and_sign(client, admin, li, devs[0], emps["李销售"])
    _age_signed(devs[0], 20)

    assert client.get("/api/settings/idle-thresholds", headers=admin).json()["days"] == [15, 30, 60, 90]
    assert client.put("/api/settings/idle-thresholds", headers=admin, json={"days": [30, 20, 60, 90]}).status_code == 409
    assert client.put("/api/settings/idle-thresholds", headers=li, json={"days": [5, 10, 15, 20]}).status_code == 403
    r = client.put("/api/settings/idle-thresholds", headers=admin, json={"days": [5, 10, 15, 20]})
    assert r.status_code == 200
    assert client.get("/api/idle/devices", headers=admin).json()[0]["level_label"] == "建议回收"


def test_old_usage_report_from_previous_owner_ignored(client):
    """上一任配备人的“在用”确认不能让新配备人的设备看起来在用。"""
    admin, li, wang, emps, devs = _setup(client)
    d = devs[0]
    _assign_and_sign(client, admin, li, d, emps["李销售"])
    client.post(f"/api/my/devices/{d}/confirm-use", headers=li, json={})
    client.post(f"/api/my/devices/{d}/return", headers=li, json={})
    client.post(f"/api/devices/{d}/accept-return", headers=admin, json={})
    _assign_and_sign(client, admin, wang, d, emps["王销售"])
    _age_signed(d, 40)
    with SessionLocal() as db:  # 李销售的确认时间晚于王销售签收也不算
        db.execute(update(DeviceUsageReport).values(created_at=datetime.now(UTC)))
        db.commit()
    row = client.get("/api/idle/devices", headers=admin).json()[0]
    assert row["owner"]["name"] == "王销售" and row["idle_days"] == 40


def test_idle_report_review_flow(client):
    admin, li, wang, emps, devs = _setup(client)
    _assign_and_sign(client, admin, li, devs[0], emps["李销售"])
    _assign_and_sign(client, admin, wang, devs[1], emps["王销售"])

    assert client.post(f"/api/my/devices/{devs[0]}/report-idle", headers=li, json={"reason": "转内勤了"}).status_code == 204
    # 不能重复申报
    assert client.post(f"/api/my/devices/{devs[0]}/report-idle", headers=li, json={"reason": "x"}).status_code == 409
    assert client.get("/api/stats/dashboard", headers=admin).json()["pending_idle_reports"] == 1
    assert client.get("/api/idle/devices", headers=admin).json()[0]["pending_report"]["reason"] == "转内勤了"

    # 管理员决定回收 -> 设备进入归还中
    rep = client.get("/api/idle/reports?status=pending", headers=admin).json()[0]
    r = client.post(f"/api/idle/reports/{rep['id']}/review", headers=admin, json={"decision": "recall", "comment": "收回调配"})
    assert r.status_code == 200 and r.json()["status"] == "recalled"
    assert r.json()["device"]["status"] == "returning"

    # 王销售申报后又确认在用 -> 申报自动撤回
    client.post(f"/api/my/devices/{devs[1]}/report-idle", headers=wang, json={"reason": "最近不出差"})
    client.post(f"/api/my/devices/{devs[1]}/confirm-use", headers=wang, json={})
    assert client.get("/api/idle/reports", headers=admin).json()[0]["status"] == "withdrawn"

    # 申报后管理员决定继续配备
    client.post(f"/api/my/devices/{devs[1]}/report-idle", headers=wang, json={"reason": "又不用了"})
    rep = client.get("/api/idle/reports?status=pending", headers=admin).json()[0]
    r = client.post(f"/api/idle/reports/{rep['id']}/review", headers=admin, json={"decision": "keep"})
    assert r.json()["status"] == "kept" and r.json()["device"]["status"] == "assigned"

    # 申报后销售自己归还 -> 申报自动关闭
    client.post(f"/api/my/devices/{devs[1]}/report-idle", headers=wang, json={"reason": "确实不用"})
    client.post(f"/api/my/devices/{devs[1]}/return", headers=wang, json={})
    assert client.get("/api/idle/reports?status=pending", headers=admin).json() == []

    # 销售不能访问管理员接口
    assert client.get("/api/idle/devices", headers=li).status_code == 403


def test_loan_counts_as_usage(client):
    from datetime import date

    admin, li, wang, emps, devs = _setup(client)
    d = devs[0]
    _assign_and_sign(client, admin, li, d, emps["李销售"])
    _age_signed(d, 50)
    req = client.post("/api/loan-requests", headers=wang, json={
        "activity_name": "展会", "activity_date": str(date.today()), "start_date": str(date.today()),
        "due_date": str(date.today()), "quantity": 1,
    }).json()
    client.post(f"/api/loan-requests/{req['id']}/approve", headers=admin, json={"device_ids": [d]})
    # 借出期间不在闲置清单
    assert client.get("/api/idle/devices", headers=admin).json() == []
    client.post(f"/api/my/devices/{d}/sign", headers=wang)
    client.post(f"/api/devices/{d}/accept-loan", headers=admin, json={})
    row = client.get("/api/idle/devices", headers=admin).json()[0]
    assert row["idle_days"] == 0 and row["last_used_source"] == "活动借用归还"
