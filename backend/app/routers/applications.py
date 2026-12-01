"""长期配备申请：销售提交，管理员审批并指定设备。"""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import DB, AdminUser, CurrentUser
from ..models import ApplicationStatus, DeviceApplication, Role
from ..schemas import ApplicationCreate, ApplicationOut, ApproveIn, RejectIn
from ..services import assignment
from .devices import get_device_or_404

router = APIRouter(prefix="/api/applications", tags=["applications"])


def _get_pending(db: Session, app_id: int) -> DeviceApplication:
    app = db.scalar(select(DeviceApplication).where(DeviceApplication.id == app_id).with_for_update())
    if app is None:
        raise HTTPException(404, "申请不存在")
    if app.status != ApplicationStatus.PENDING:
        raise HTTPException(409, "申请已处理")
    return app


@router.post("", response_model=ApplicationOut, status_code=201)
def create_application(body: ApplicationCreate, db: DB, user: CurrentUser):
    if user.role != Role.SALES:
        raise HTTPException(403, "仅销售可以申请设备")
    app = DeviceApplication(applicant_id=user.id, reason=body.reason)
    db.add(app)
    db.commit()
    db.refresh(app)
    return app


@router.get("/mine", response_model=list[ApplicationOut])
def my_applications(db: DB, user: CurrentUser):
    return db.scalars(
        select(DeviceApplication)
        .where(DeviceApplication.applicant_id == user.id)
        .order_by(DeviceApplication.id.desc())
    ).all()


@router.post("/{app_id}/cancel", response_model=ApplicationOut)
def cancel_application(app_id: int, db: DB, user: CurrentUser):
    app = _get_pending(db, app_id)
    if app.applicant_id != user.id:
        raise HTTPException(404, "申请不存在")
    app.status = ApplicationStatus.CANCELLED
    db.commit()
    return app


@router.get("", response_model=list[ApplicationOut])
def list_applications(db: DB, _: AdminUser, status: str | None = None):
    q = select(DeviceApplication).order_by(DeviceApplication.id.desc())
    if status:
        q = q.where(DeviceApplication.status == status)
    return db.scalars(q).all()


@router.post("/{app_id}/approve", response_model=ApplicationOut)
def approve(app_id: int, body: ApproveIn, db: DB, admin: AdminUser):
    app = _get_pending(db, app_id)
    device = get_device_or_404(db, body.device_id, lock=True)
    assignment.assign(db, device, app.applicant, admin, application_id=app.id, reason=f"审批申请 #{app.id}")
    app.status = ApplicationStatus.APPROVED
    app.approver_id = admin.id
    app.approved_at = datetime.now(UTC)
    app.approve_comment = body.comment
    app.device_id = device.id
    db.commit()
    return app


@router.post("/{app_id}/reject", response_model=ApplicationOut)
def reject(app_id: int, body: RejectIn, db: DB, admin: AdminUser):
    app = _get_pending(db, app_id)
    app.status = ApplicationStatus.REJECTED
    app.approver_id = admin.id
    app.approved_at = datetime.now(UTC)
    app.approve_comment = body.comment
    db.commit()
    return app
