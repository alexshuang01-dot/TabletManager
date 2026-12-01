"""活动临时借用：申请、审批、借用列表、活动列表。"""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from ..deps import DB, AdminUser, CurrentUser
from ..models import Activity, Device, DeviceLoan, LoanRequest, LoanRequestStatus, LoanStatus, Role
from ..schemas import ActivitySummary, LoanApproveIn, LoanOut, LoanRequestCreate, LoanRequestOut, RejectIn
from ..services import loan as loan_svc

router = APIRouter(prefix="/api", tags=["loans"])

OPEN_LOAN = (LoanStatus.PENDING_SIGN, LoanStatus.ACTIVE, LoanStatus.RETURNING)


def _get_request(db, req_id: int, *, lock: bool = False) -> LoanRequest:
    q = select(LoanRequest).where(LoanRequest.id == req_id)
    if lock:
        q = q.with_for_update()
    req = db.scalar(q)
    if req is None:
        raise HTTPException(404, "申请不存在")
    return req


# ----- 销售 -----
@router.post("/loan-requests", response_model=LoanRequestOut, status_code=201)
def create_request(body: LoanRequestCreate, db: DB, user: CurrentUser):
    if user.role != Role.SALES:
        raise HTTPException(403, "仅销售可以申请借用")
    act = loan_svc.get_or_create_activity(db, body.activity_name.strip(), body.activity_date, body.location, user)
    req = LoanRequest(
        applicant_id=user.id, activity_id=act.id, start_date=body.start_date, due_date=body.due_date,
        quantity=body.quantity, users=body.users, remark=body.remark,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


@router.get("/loan-requests/mine", response_model=list[LoanRequestOut])
def my_requests(db: DB, user: CurrentUser):
    return db.scalars(
        select(LoanRequest).where(LoanRequest.applicant_id == user.id).order_by(LoanRequest.id.desc())
    ).all()


@router.post("/loan-requests/{req_id}/cancel", response_model=LoanRequestOut)
def cancel_request(req_id: int, db: DB, user: CurrentUser):
    req = _get_request(db, req_id, lock=True)
    if req.applicant_id != user.id:
        raise HTTPException(404, "申请不存在")
    if req.status != LoanRequestStatus.PENDING:
        raise HTTPException(409, "申请已处理，不能撤回")
    req.status = LoanRequestStatus.CANCELLED
    db.commit()
    return req


@router.get("/my/loans", response_model=list[LoanOut])
def my_open_loans(db: DB, user: CurrentUser):
    return db.scalars(
        select(DeviceLoan).where(DeviceLoan.borrower_id == user.id, DeviceLoan.status.in_(OPEN_LOAN))
    ).all()


# ----- 管理员 -----
@router.get("/loan-requests", response_model=list[LoanRequestOut])
def list_requests(db: DB, _: AdminUser, status: str | None = None):
    q = select(LoanRequest).order_by(LoanRequest.id.desc())
    if status:
        q = q.where(LoanRequest.status == status)
    return db.scalars(q).all()


@router.post("/loan-requests/{req_id}/approve", response_model=LoanRequestOut)
def approve_request(req_id: int, body: LoanApproveIn, db: DB, admin: AdminUser):
    req = _get_request(db, req_id, lock=True)
    devices = db.scalars(
        select(Device).where(Device.id.in_(body.device_ids)).order_by(Device.id).with_for_update()
    ).all()
    if len(devices) != len(set(body.device_ids)):
        raise HTTPException(404, "部分设备不存在")
    loan_svc.approve(db, req, list(devices), admin, body.comment)
    db.commit()
    db.refresh(req)
    return req


@router.post("/loan-requests/{req_id}/reject", response_model=LoanRequestOut)
def reject_request(req_id: int, body: RejectIn, db: DB, admin: AdminUser):
    req = _get_request(db, req_id, lock=True)
    if req.status != LoanRequestStatus.PENDING:
        raise HTTPException(409, "申请已处理")
    req.status = LoanRequestStatus.REJECTED
    req.approver_id = admin.id
    req.approved_at = datetime.now(UTC)
    req.approve_comment = body.comment
    db.commit()
    return req


@router.get("/loans", response_model=list[LoanOut])
def list_loans(db: DB, _: AdminUser, open_only: bool = True):
    q = select(DeviceLoan).order_by(DeviceLoan.due_date, DeviceLoan.id)
    if open_only:
        q = q.where(DeviceLoan.status.in_(OPEN_LOAN))
    return db.scalars(q).all()


@router.get("/activities", response_model=list[ActivitySummary])
def list_activities(db: DB, _: AdminUser):
    req_count = (
        select(func.count()).where(LoanRequest.activity_id == Activity.id).correlate(Activity).scalar_subquery()
    )
    dev_count = (
        select(func.count()).select_from(DeviceLoan).join(LoanRequest)
        .where(LoanRequest.activity_id == Activity.id, DeviceLoan.status != LoanStatus.CANCELLED)
        .correlate(Activity).scalar_subquery()
    )
    active_count = (
        select(func.count()).select_from(DeviceLoan).join(LoanRequest)
        .where(LoanRequest.activity_id == Activity.id, DeviceLoan.status.in_(OPEN_LOAN))
        .correlate(Activity).scalar_subquery()
    )
    rows = db.execute(
        select(Activity, req_count, dev_count, active_count).order_by(Activity.activity_date.desc(), Activity.id.desc())
    ).all()
    return [
        ActivitySummary(id=a.id, name=a.name, activity_date=a.activity_date, location=a.location,
                        request_count=r, device_count=d, active_count=c)
        for a, r, d, c in rows
    ]
