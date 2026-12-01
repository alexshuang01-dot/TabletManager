"""活动临时借用：申请 → 审批并分配设备 → 签收 → 归还 → 验收。

借用不覆盖长期配备关系：device.owner_id 在整个借用过程中保持不变，
验收后设备自动回到原配备人手中（没有配备人则回库存）。
"""

from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    Activity,
    Device,
    DeviceLoan,
    Employee,
    LoanRequest,
    LoanRequestStatus,
    LoanStatus,
    Role,
    TxAction,
)
from . import assignment
from .transfer import TransitionError, transition

L = LoanStatus


def get_or_create_activity(db: Session, name: str, activity_date: date, location: str | None, creator: Employee) -> Activity:
    """同名同日期的活动视为同一个，避免多个销售各建一条。"""
    act = db.scalar(select(Activity).where(Activity.name == name, Activity.activity_date == activity_date))
    if act is None:
        act = Activity(name=name, activity_date=activity_date, location=location, created_by_id=creator.id)
        db.add(act)
        db.flush()
    elif location and not act.location:
        act.location = location
    return act


def _open_loan(db: Session, device: Device, statuses: set[str]) -> DeviceLoan:
    loan = db.scalar(
        select(DeviceLoan)
        .where(DeviceLoan.device_id == device.id, DeviceLoan.status.in_(statuses))
        .order_by(DeviceLoan.id.desc())
    )
    if loan is None:
        raise TransitionError(f"设备 {device.code} 没有进行中的借用记录")
    return loan


def _maybe_complete(req: LoanRequest) -> None:
    if req.status == LoanRequestStatus.APPROVED and all(l.status in (L.CLOSED, L.CANCELLED) for l in req.loans):
        req.status = LoanRequestStatus.COMPLETED


def approve(db: Session, req: LoanRequest, devices: list[Device], admin: Employee, comment: str | None) -> None:
    if req.status != LoanRequestStatus.PENDING:
        raise TransitionError("申请已处理")
    if not devices:
        raise TransitionError("至少选择一台设备")
    if len(devices) > req.quantity:
        raise TransitionError(f"最多分配 {req.quantity} 台")
    if len({d.id for d in devices}) != len(devices):
        raise TransitionError("设备重复")
    borrower = req.applicant
    if not borrower.active or borrower.role != Role.SALES:
        raise TransitionError("借用人不是在职销售")

    for d in devices:
        original_owner = d.owner_id
        reason = f"活动借用：{req.activity.name}（申请 #{req.id}）"
        if original_owner:
            reason += "，从长期配备中临时调出"
        transition(db, d, TxAction.LOAN_OUT, admin, new_holder_id=borrower.id, reason=reason)
        req.loans.append(
            DeviceLoan(device_id=d.id, borrower_id=borrower.id, original_owner_id=original_owner, due_date=req.due_date)
        )
    req.status = LoanRequestStatus.APPROVED
    req.approver_id = admin.id
    req.approved_at = datetime.now(UTC)
    req.approve_comment = comment


def sign(db: Session, device: Device, user: Employee) -> None:
    if device.holder_id != user.id:
        raise TransitionError("只能签收借给自己的设备")
    loan = _open_loan(db, device, {L.PENDING_SIGN})
    transition(db, device, TxAction.LOAN_SIGN, user, reason="借用签收")
    loan.status = L.ACTIVE
    loan.signed_at = datetime.now(UTC)


def request_return(db: Session, device: Device, user: Employee, reason: str | None) -> None:
    if device.holder_id != user.id:
        raise TransitionError("只能归还自己借用的设备")
    loan = _open_loan(db, device, {L.ACTIVE})
    transition(db, device, TxAction.LOAN_RETURN_REQUEST, user, reason=reason or "活动结束归还")
    loan.status = L.RETURNING


def _return_to_stock_if_owner_inactive(db: Session, device: Device, admin: Employee) -> None:
    """原配备人已停用（离职）时，借用结束后不再回到他名下，而是直接回收入库。"""
    if device.owner is not None and not device.owner.active:
        why = f"原配备人{device.owner.name}已停用"
        assignment.recall(db, device, admin, f"{why}，借用结束后回收")
        assignment.accept_return(db, device, admin, f"{why}，验收入库")


def cancel(db: Session, device: Device, admin: Employee, reason: str | None) -> None:
    loan = _open_loan(db, device, {L.PENDING_SIGN})
    transition(db, device, TxAction.LOAN_CANCEL, admin, reason=reason or "撤销借出")
    loan.status = L.CANCELLED
    loan.closed_at = datetime.now(UTC)
    _maybe_complete(loan.request)
    _return_to_stock_if_owner_inactive(db, device, admin)


def accept(db: Session, device: Device, admin: Employee, reason: str | None) -> None:
    """验收归还。借用人未点“归还”而直接交回时，管理员也可以直接验收。"""
    loan = _open_loan(db, device, {L.ACTIVE, L.RETURNING})
    note = reason or ("验收归还，回到原配备人" if device.owner_id else "验收归还，回到库存")
    transition(db, device, TxAction.LOAN_ACCEPT, admin, reason=note)
    loan.status = L.CLOSED
    loan.closed_at = datetime.now(UTC)
    _maybe_complete(loan.request)
    _return_to_stock_if_owner_inactive(db, device, admin)

