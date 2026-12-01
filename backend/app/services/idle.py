"""闲置管理。

最后使用日期 = 以下时间中最晚的一个：
  - 当前长期配备的签收时间（初始值）
  - 配备人确认“仍在使用”的时间
  - 设备被临时借用后验收归还的时间（借用期间视为在用）

系统只生成预警，不自动回收（PRD 3.3）；是否回收由管理员决定。
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import (
    AssignmentStatus,
    Device,
    DeviceAssignment,
    DeviceLoan,
    DeviceStatus,
    DeviceUsageReport,
    Employee,
    IdleReport,
    IdleReportStatus,
    LoanStatus,
    SystemSetting,
    UsageStatus,
)
from . import assignment
from .transfer import TransitionError

THRESHOLD_KEY = "idle_thresholds"
DEFAULT_THRESHOLDS = [15, 30, 60, 90]
LEVEL_LABELS = ["正常", "关注", "提醒", "重点预警", "建议回收"]


# ---------- 阈值 ----------
def get_thresholds(db: Session) -> list[int]:
    row = db.get(SystemSetting, THRESHOLD_KEY)
    return list(row.value) if row else list(DEFAULT_THRESHOLDS)


def set_thresholds(db: Session, days: list[int], admin: Employee) -> list[int]:
    if len(days) != len(DEFAULT_THRESHOLDS):
        raise TransitionError(f"需要 {len(DEFAULT_THRESHOLDS)} 个阈值")
    if any(d <= 0 for d in days) or any(a >= b for a, b in zip(days, days[1:])):
        raise TransitionError("阈值必须为正整数且逐级递增")
    row = db.get(SystemSetting, THRESHOLD_KEY)
    if row is None:
        db.add(SystemSetting(key=THRESHOLD_KEY, value=days, updated_by_id=admin.id))
    else:
        row.value = days
        row.updated_by_id = admin.id
    return days


def level_of(idle_days: int, thresholds: list[int]) -> int:
    return sum(1 for t in thresholds if idle_days >= t)


# ---------- 闲置计算 ----------
@dataclass
class IdleInfo:
    device: Device
    owner: Employee
    last_used_at: datetime
    last_used_source: str
    idle_days: int
    level: int
    level_label: str
    pending_report: IdleReport | None


def _today() -> date:
    return datetime.now(ZoneInfo(settings.timezone)).date()


def _as_aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def compute(db: Session, *, owner_id: int | None = None) -> list[IdleInfo]:
    """计算所有长期配备中设备的闲置情况，按闲置天数倒序。"""
    q = select(Device).where(Device.status == DeviceStatus.ASSIGNED, Device.owner_id.is_not(None))
    if owner_id is not None:
        q = q.where(Device.owner_id == owner_id)
    devices = db.scalars(q).all()
    if not devices:
        return []
    ids = [d.id for d in devices]

    signed = dict(
        db.execute(
            select(DeviceAssignment.device_id, func.max(DeviceAssignment.signed_at))
            .where(DeviceAssignment.device_id.in_(ids), DeviceAssignment.status == AssignmentStatus.ACTIVE)
            .group_by(DeviceAssignment.device_id)
        ).all()
    )
    reports: dict[tuple[int, int], datetime] = {
        (dev, emp): ts
        for dev, emp, ts in db.execute(
            select(DeviceUsageReport.device_id, DeviceUsageReport.employee_id, func.max(DeviceUsageReport.created_at))
            .where(DeviceUsageReport.device_id.in_(ids), DeviceUsageReport.status == UsageStatus.IN_USE)
            .group_by(DeviceUsageReport.device_id, DeviceUsageReport.employee_id)
        ).all()
    }
    loans = dict(
        db.execute(
            select(DeviceLoan.device_id, func.max(DeviceLoan.closed_at))
            .where(DeviceLoan.device_id.in_(ids), DeviceLoan.status == LoanStatus.CLOSED)
            .group_by(DeviceLoan.device_id)
        ).all()
    )
    pending = {
        r.device_id: r
        for r in db.scalars(
            select(IdleReport).where(IdleReport.device_id.in_(ids), IdleReport.status == IdleReportStatus.PENDING)
        ).all()
    }

    thresholds = get_thresholds(db)
    today = _today()
    tz = ZoneInfo(settings.timezone)
    result = []
    for d in devices:
        candidates = [
            (signed.get(d.id), "签收"),
            (reports.get((d.id, d.owner_id)), "确认在用"),
            (loans.get(d.id), "活动借用归还"),
        ]
        candidates = [(_as_aware(ts), src) for ts, src in candidates if ts is not None]
        if not candidates:  # 理论上不会发生：assigned 一定有签收记录
            candidates = [(_as_aware(d.created_at), "入库")]
        last_at, source = max(candidates, key=lambda c: c[0])
        idle_days = max(0, (today - last_at.astimezone(tz).date()).days)
        lvl = level_of(idle_days, thresholds)
        result.append(IdleInfo(d, d.owner, last_at, source, idle_days, lvl, LEVEL_LABELS[lvl], pending.get(d.id)))
    result.sort(key=lambda i: (-i.idle_days, i.device.id))
    return result


# ---------- 销售操作 ----------
def _check_owner(device: Device, user: Employee) -> None:
    if device.status != DeviceStatus.ASSIGNED or device.owner_id != user.id:
        raise TransitionError("只能对自己长期配备中的设备操作")


def confirm_in_use(db: Session, device: Device, user: Employee, note: str | None) -> DeviceUsageReport:
    _check_owner(device, user)
    report = DeviceUsageReport(device_id=device.id, employee_id=user.id, status=UsageStatus.IN_USE, note=note)
    db.add(report)
    # 重新确认在用，视为撤回之前的闲置申报
    for r in db.scalars(
        select(IdleReport).where(IdleReport.device_id == device.id, IdleReport.status == IdleReportStatus.PENDING)
    ):
        r.status = IdleReportStatus.WITHDRAWN
    return report


def report_idle(db: Session, device: Device, user: Employee, reason: str) -> IdleReport:
    _check_owner(device, user)
    exists = db.scalar(
        select(IdleReport.id).where(IdleReport.device_id == device.id, IdleReport.status == IdleReportStatus.PENDING)
    )
    if exists:
        raise TransitionError("这台设备已有待处理的闲置申报")
    report = IdleReport(device_id=device.id, employee_id=user.id, reason=reason)
    db.add(report)
    return report


# ---------- 管理员审核 ----------
def review(db: Session, report: IdleReport, admin: Employee, decision: str, comment: str | None) -> None:
    if report.status != IdleReportStatus.PENDING:
        raise TransitionError("申报已处理")
    device = report.device
    if decision == "recall":
        if device.status != DeviceStatus.ASSIGNED or device.owner_id != report.employee_id:
            raise TransitionError("设备已不在申报人的长期配备中，无法回收")
        # recall 会把该设备的待处理申报标记为 recalled
        assignment.recall(db, device, admin, f"闲置申报回收：{comment or report.reason}")
    elif decision == "keep":
        report.status = IdleReportStatus.KEPT
    else:
        raise TransitionError("decision 只能是 recall 或 keep")
    report.reviewer_id = admin.id
    report.reviewed_at = datetime.now(UTC)
    report.review_comment = comment
