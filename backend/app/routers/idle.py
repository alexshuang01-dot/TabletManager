"""闲置管理：管理员查看闲置清单、审核闲置申报、配置阈值；销售确认在用、申报闲置。"""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from ..deps import DB, AdminUser, CurrentUser
from ..models import IdleReport
from ..schemas import IdleDeviceOut, IdleReportIn, IdleReportOut, IdleReviewIn, ThresholdsIO, UsageIn
from ..services import idle
from .my import _mine

router = APIRouter(prefix="/api", tags=["idle"])


# ----- 管理员 -----
@router.get("/idle/devices", response_model=list[IdleDeviceOut])
def idle_devices(db: DB, _: AdminUser, min_level: int = 0):
    return [i for i in idle.compute(db) if i.level >= min_level]


@router.get("/idle/reports", response_model=list[IdleReportOut])
def idle_reports(db: DB, _: AdminUser, status: str | None = None):
    q = select(IdleReport).order_by(IdleReport.id.desc())
    if status:
        q = q.where(IdleReport.status == status)
    return db.scalars(q).all()


@router.post("/idle/reports/{report_id}/review", response_model=IdleReportOut)
def review_report(report_id: int, body: IdleReviewIn, db: DB, admin: AdminUser):
    report = db.scalar(select(IdleReport).where(IdleReport.id == report_id).with_for_update())
    if report is None:
        raise HTTPException(404, "申报不存在")
    idle.review(db, report, admin, body.decision, body.comment)
    db.commit()
    db.refresh(report)
    return report


@router.get("/settings/idle-thresholds", response_model=ThresholdsIO)
def get_thresholds(db: DB, _: AdminUser):
    return ThresholdsIO(days=idle.get_thresholds(db), labels=idle.LEVEL_LABELS[1:])


@router.put("/settings/idle-thresholds", response_model=ThresholdsIO)
def put_thresholds(body: ThresholdsIO, db: DB, admin: AdminUser):
    days = idle.set_thresholds(db, body.days, admin)
    db.commit()
    return ThresholdsIO(days=days, labels=idle.LEVEL_LABELS[1:])


# ----- 销售 -----
@router.get("/my/usage", response_model=list[IdleDeviceOut])
def my_usage(db: DB, user: CurrentUser):
    return idle.compute(db, owner_id=user.id)


@router.post("/my/devices/{device_id}/confirm-use", status_code=204)
def confirm_use(device_id: int, body: UsageIn, db: DB, user: CurrentUser):
    device = _mine(db, user, device_id, lock=True)
    idle.confirm_in_use(db, device, user, body.note)
    db.commit()


@router.post("/my/devices/{device_id}/report-idle", status_code=204)
def report_idle(device_id: int, body: IdleReportIn, db: DB, user: CurrentUser):
    device = _mine(db, user, device_id, lock=True)
    idle.report_idle(db, device, user, body.reason)
    db.commit()
