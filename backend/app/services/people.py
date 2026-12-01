"""人员管理：停用（离职）/ 启用员工，以及停用时对其名下设备和申请的处理。

停用时：
  - 撤销该员工待审批的配备申请和借用申请
  - 撤销分配给他、但还没签收的配备和借出
  - 长期配备中的设备：可选择一并发起回收（等设备交回后在设备档案中验收）
  - 无法自动处理的设备（借用中、已调出给别人、归还中）列入“待跟进”，由管理员线下收回
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..models import (
    ApplicationStatus,
    Device,
    DeviceApplication,
    DeviceStatus,
    Employee,
    LoanRequest,
    LoanRequestStatus,
    Role,
)
from . import assignment
from . import loan as loan_svc
from .transfer import TransitionError

S = DeviceStatus

FOLLOW_UP_NOTE = {
    S.LOANED: "借用中，需收回设备后在借用管理中验收",
    S.LOAN_RETURNING: "借用归还中，待验收",
    S.RETURNING: "归还中，待验收入库",
}


@dataclass
class Holdings:
    devices: list[Device]
    pending_applications: int
    pending_loan_requests: int


@dataclass
class OffboardResult:
    recalled: list[str] = field(default_factory=list)          # 已发起回收的设备编号
    cancelled_assign: list[str] = field(default_factory=list)  # 撤销的未签收配备
    cancelled_loans: list[str] = field(default_factory=list)   # 撤销的未签收借出
    cancelled_requests: int = 0                                # 撤销的待审批申请数
    follow_up: list[tuple[str, str]] = field(default_factory=list)  # (设备编号, 说明)


def holdings(db: Session, emp: Employee) -> Holdings:
    devices = db.scalars(
        select(Device).where(or_(Device.owner_id == emp.id, Device.holder_id == emp.id)).order_by(Device.id)
    ).all()
    apps = db.scalar(
        select(func.count()).select_from(DeviceApplication).where(
            DeviceApplication.applicant_id == emp.id, DeviceApplication.status == ApplicationStatus.PENDING)
    )
    loans = db.scalar(
        select(func.count()).select_from(LoanRequest).where(
            LoanRequest.applicant_id == emp.id, LoanRequest.status == LoanRequestStatus.PENDING)
    )
    return Holdings(list(devices), apps or 0, loans or 0)


def _ensure_other_admin_remains(db: Session, emp: Employee) -> None:
    if emp.role != Role.ADMIN or not emp.active:
        return
    others = db.scalar(
        select(func.count()).select_from(Employee).where(
            Employee.role == Role.ADMIN, Employee.active, Employee.id != emp.id)
    )
    if not others:
        raise TransitionError("至少需要保留一名在职管理员")


def check_role_change(db: Session, emp: Employee, new_role: str, operator: Employee) -> None:
    if new_role == emp.role:
        return
    if emp.id == operator.id:
        raise TransitionError("不能修改自己的角色")
    _ensure_other_admin_remains(db, emp)


def deactivate(db: Session, emp: Employee, admin: Employee, *, recall_owned: bool, reason: str | None) -> OffboardResult:
    if emp.id == admin.id:
        raise TransitionError("不能停用自己")
    if not emp.active:
        raise TransitionError("该员工已停用")
    _ensure_other_admin_remains(db, emp)

    why = reason or "员工停用"
    res = OffboardResult()
    now = datetime.now(UTC)

    for a in db.scalars(select(DeviceApplication).where(
            DeviceApplication.applicant_id == emp.id, DeviceApplication.status == ApplicationStatus.PENDING)):
        a.status = ApplicationStatus.CANCELLED
        a.approver_id, a.approved_at, a.approve_comment = admin.id, now, f"{why}，自动撤销"
        res.cancelled_requests += 1
    for r in db.scalars(select(LoanRequest).where(
            LoanRequest.applicant_id == emp.id, LoanRequest.status == LoanRequestStatus.PENDING)):
        r.status = LoanRequestStatus.CANCELLED
        r.approver_id, r.approved_at, r.approve_comment = admin.id, now, f"{why}，自动撤销"
        res.cancelled_requests += 1

    devices = db.scalars(
        select(Device).where(or_(Device.owner_id == emp.id, Device.holder_id == emp.id))
        .order_by(Device.id).with_for_update()
    ).all()
    for d in devices:
        if d.status == S.PENDING_SIGN and d.holder_id == emp.id:
            assignment.cancel_assign(db, d, admin, f"{why}，撤销未签收的分配")
            res.cancelled_assign.append(d.code)
        elif d.status == S.LOAN_PENDING and d.holder_id == emp.id:
            loan_svc.cancel(db, d, admin, f"{why}，撤销未签收的借出")
            res.cancelled_loans.append(d.code)
        elif d.status == S.ASSIGNED and d.owner_id == emp.id:
            if recall_owned:
                assignment.recall(db, d, admin, f"{why}，回收长期配备")
                res.recalled.append(d.code)
            else:
                res.follow_up.append((d.code, "长期配备中，未发起回收"))
        elif d.owner_id == emp.id and d.holder_id != emp.id:
            # 他的配备设备正被别人借用：借用结束验收时会自动回库（见 loan.accept）
            res.follow_up.append((d.code, "已临时借给他人，借用验收后自动回到库存"))
        else:
            res.follow_up.append((d.code, FOLLOW_UP_NOTE.get(d.status, d.status)))

    emp.active = False
    emp.deactivated_at = now
    return res


def reactivate(emp: Employee) -> None:
    if emp.active:
        raise TransitionError("该员工未停用")
    emp.active = True
    emp.deactivated_at = None
