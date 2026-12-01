"""长期配备业务：分配 / 签收 / 归还 / 回收 / 验收。

每个函数都调用 transfer.transition 写流水，并同步 device_assignments 记录。
不 commit，由路由层统一提交。
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    AssignmentStatus,
    Device,
    DeviceAssignment,
    Employee,
    IdleReport,
    IdleReportStatus,
    Role,
    TxAction,
)
from .transfer import TransitionError, transition

A = AssignmentStatus


def _open_assignment(db: Session, device: Device, statuses: set[str]) -> DeviceAssignment:
    a = db.scalar(
        select(DeviceAssignment)
        .where(DeviceAssignment.device_id == device.id, DeviceAssignment.status.in_(statuses))
        .order_by(DeviceAssignment.id.desc())
    )
    if a is None:
        raise TransitionError(f"设备 {device.code} 没有进行中的配备记录")
    return a


def _close_idle_reports(db: Session, device: Device, status: IdleReportStatus, operator: Employee) -> None:
    """设备离开长期配备时，结束它的待处理闲置申报。"""
    for r in db.scalars(
        select(IdleReport).where(IdleReport.device_id == device.id, IdleReport.status == IdleReportStatus.PENDING)
    ):
        r.status = status
        r.reviewer_id = operator.id
        r.reviewed_at = datetime.now(UTC)


def assign(
    db: Session,
    device: Device,
    employee: Employee,
    operator: Employee,
    *,
    application_id: int | None = None,
    reason: str | None = None,
) -> DeviceAssignment:
    if not employee.active or employee.role != Role.SALES:
        raise TransitionError("只能分配给在职销售")
    transition(db, device, TxAction.ASSIGN, operator, new_holder_id=employee.id, reason=reason or "长期配备")
    a = DeviceAssignment(
        device_id=device.id,
        employee_id=employee.id,
        application_id=application_id,
        status=A.PENDING_SIGN,
        assigned_by_id=operator.id,
    )
    db.add(a)
    return a


def cancel_assign(db: Session, device: Device, operator: Employee, reason: str | None) -> None:
    a = _open_assignment(db, device, {A.PENDING_SIGN})
    transition(db, device, TxAction.CANCEL_ASSIGN, operator, reason=reason or "撤销分配")
    a.status = A.CANCELLED
    a.closed_at = datetime.now(UTC)


def sign(db: Session, device: Device, user: Employee) -> None:
    if device.holder_id != user.id:
        raise TransitionError("只能签收分配给自己的设备")
    a = _open_assignment(db, device, {A.PENDING_SIGN})
    transition(db, device, TxAction.SIGN, user, reason="销售签收")
    a.status = A.ACTIVE
    a.signed_at = datetime.now(UTC)


def request_return(db: Session, device: Device, user: Employee, reason: str | None) -> None:
    if device.owner_id != user.id:
        raise TransitionError("只能归还自己长期配备的设备")
    a = _open_assignment(db, device, {A.ACTIVE})
    transition(db, device, TxAction.RETURN_REQUEST, user, reason=reason or "销售主动归还")
    _close_idle_reports(db, device, IdleReportStatus.RETURNED, user)
    a.status = A.RETURNING
    a.return_reason = reason


def recall(db: Session, device: Device, operator: Employee, reason: str) -> None:
    a = _open_assignment(db, device, {A.ACTIVE})
    transition(db, device, TxAction.RECALL, operator, reason=reason)
    _close_idle_reports(db, device, IdleReportStatus.RECALLED, operator)
    a.status = A.RETURNING
    a.return_reason = reason


def accept_return(db: Session, device: Device, operator: Employee, reason: str | None) -> None:
    a = _open_assignment(db, device, {A.RETURNING})
    transition(db, device, TxAction.ACCEPT_RETURN, operator, reason=reason or "验收入库")
    a.status = A.CLOSED
    a.closed_at = datetime.now(UTC)
