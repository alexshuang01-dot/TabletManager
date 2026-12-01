"""数据统计：概览、月度趋势、流转记录查询、Excel 导出。

使用率 = (长期配备 + 临时借出 + 借用归还中) / (设备总数 − 已报废)。
历史某一时刻的设备状态由流转流水回放得到：取每台设备在该时刻之前的最后一条流水的 to_status。
"""

import io
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import Select, func, or_, select, text
from sqlalchemy.orm import Session, aliased

from ..config import settings
from ..models import Device, DeviceLoan, DeviceStatus, DeviceTransaction, Employee, Role, TxAction
from . import idle

S = DeviceStatus
IN_USE = (S.ASSIGNED, S.LOANED, S.LOAN_RETURNING)

# 月度活动统计口径：动作 → 指标
ACTIVITY = {
    "stock_in": (TxAction.STOCK_IN,),
    "assigned": (TxAction.SIGN,),
    "loaned": (TxAction.LOAN_SIGN,),
    "returned": (TxAction.ACCEPT_RETURN, TxAction.LOAN_ACCEPT),
}


def _tz() -> ZoneInfo:
    return ZoneInfo(settings.timezone)


def utilization(counts: dict[str, int]) -> float | None:
    usable = sum(counts.values()) - counts.get(S.SCRAPPED, 0)
    return round(sum(counts.get(s, 0) for s in IN_USE) / usable, 4) if usable else None


# ---------- 概览 ----------
def overview(db: Session) -> dict:
    by_status = {s.value: 0 for s in S}
    for status, n in db.execute(select(Device.status, func.count()).group_by(Device.status)):
        by_status[status] = n

    infos = idle.compute(db)
    idle_levels = Counter(i.level for i in infos)
    max_idle = defaultdict(int)
    for i in infos:
        max_idle[i.owner.id] = max(max_idle[i.owner.id], i.idle_days)

    # 部门：按当前实际持有人的部门统计
    by_dept = [
        {"department": d or "未填部门", "count": n}
        for d, n in db.execute(
            select(Employee.department, func.count(Device.id))
            .join(Device, Device.holder_id == Employee.id)
            .group_by(Employee.department)
            .order_by(func.count(Device.id).desc())
        )
    ]

    by_model = [
        {"model": f"{b} {m}", "total": t, "in_use": u}
        for b, m, t, u in db.execute(
            select(
                Device.brand, Device.model, func.count(),
                func.count().filter(Device.status.in_(IN_USE)),
            )
            .where(Device.status != S.SCRAPPED)
            .group_by(Device.brand, Device.model)
            .order_by(func.count().desc())
        )
    ]

    owned = dict(db.execute(
        select(Device.owner_id, func.count()).where(Device.owner_id.is_not(None)).group_by(Device.owner_id)).all())
    borrowing = dict(db.execute(
        select(DeviceLoan.borrower_id, func.count())
        .where(DeviceLoan.status.in_(("pending_sign", "active", "returning")))
        .group_by(DeviceLoan.borrower_id)).all())
    people = db.scalars(select(Employee).where(Employee.active, Employee.role == Role.SALES).order_by(Employee.id)).all()
    holders = sorted(
        (
            {
                "employee_id": e.id, "name": e.name, "department": e.department,
                "owned": owned.get(e.id, 0), "borrowing": borrowing.get(e.id, 0), "max_idle_days": max_idle.get(e.id),
            }
            for e in people
        ),
        key=lambda h: (-(h["owned"] + h["borrowing"]), h["employee_id"]),
    )

    month_start = datetime.now(_tz()).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    loans_this_month = db.scalar(
        select(func.count()).select_from(DeviceLoan)
        .where(DeviceLoan.created_at >= month_start, DeviceLoan.status != "cancelled"))

    return {
        "total": sum(by_status.values()),
        "by_status": by_status,
        "utilization": utilization(by_status) or 0.0,
        "idle_levels": [idle_levels.get(lv, 0) for lv in range(len(idle.LEVEL_LABELS))],
        "idle_level_labels": idle.LEVEL_LABELS,
        "loans_this_month": loans_this_month or 0,
        "by_department": by_dept,
        "by_model": by_model,
        "holders": holders,
    }


# ---------- 月度趋势 ----------
def _month_starts(n: int) -> list[date]:
    today = datetime.now(_tz()).date().replace(day=1)
    months = []
    y, m = today.year, today.month
    for _ in range(n):
        months.append(date(y, m, 1))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return months[::-1]


def _status_at(db: Session, moment: datetime) -> dict[str, int]:
    rows = db.execute(text("""
        SELECT to_status, count(*) FROM (
            SELECT DISTINCT ON (device_id) device_id, to_status
            FROM device_transactions WHERE created_at < :t
            ORDER BY device_id, created_at DESC, id DESC
        ) s GROUP BY to_status
    """), {"t": moment}).all()
    return dict(rows)


def trend(db: Session, months: int = 12) -> list[dict]:
    tz = _tz()
    starts = _month_starts(months)
    first = datetime.combine(starts[0], datetime.min.time(), tz)
    month_col = func.to_char(func.timezone(settings.timezone, DeviceTransaction.created_at), "YYYY-MM")
    counts: dict[tuple[str, str], int] = {
        (mon, act): n
        for mon, act, n in db.execute(
            select(month_col, DeviceTransaction.action, func.count())
            .where(DeviceTransaction.created_at >= first)
            .group_by(month_col, DeviceTransaction.action)
        )
    }
    now = datetime.now(UTC)
    result = []
    for i, start in enumerate(starts):
        key = f"{start:%Y-%m}"
        end = (datetime.combine(starts[i + 1], datetime.min.time(), tz) if i + 1 < len(starts) else now)
        row = {"month": key}
        for metric, actions in ACTIVITY.items():
            row[metric] = sum(counts.get((key, a.value), 0) for a in actions)
        snapshot = _status_at(db, end)
        row["utilization"] = utilization(snapshot)
        row["total"] = sum(snapshot.values()) - snapshot.get(S.SCRAPPED, 0)
        result.append(row)
    return result


# ---------- 流转记录 ----------
@dataclass
class TxFilter:
    employee_id: int | None = None
    q: str | None = None
    action: str | None = None
    date_from: date | None = None
    date_to: date | None = None


def tx_query(f: TxFilter) -> Select:
    stmt = select(DeviceTransaction).join(Device, Device.id == DeviceTransaction.device_id)
    if f.employee_id:
        e = f.employee_id
        stmt = stmt.where(or_(DeviceTransaction.operator_id == e, DeviceTransaction.from_holder_id == e,
                              DeviceTransaction.to_holder_id == e))
    if f.q:
        like = f"%{f.q.strip()}%"
        stmt = stmt.where(or_(Device.code.ilike(like), Device.sn.ilike(like), Device.model.ilike(like)))
    if f.action:
        stmt = stmt.where(DeviceTransaction.action == f.action)
    tz = _tz()
    if f.date_from:
        stmt = stmt.where(DeviceTransaction.created_at >= datetime.combine(f.date_from, datetime.min.time(), tz))
    if f.date_to:
        stmt = stmt.where(DeviceTransaction.created_at < datetime.combine(f.date_to + timedelta(days=1), datetime.min.time(), tz))
    return stmt


def search_transactions(db: Session, f: TxFilter, page: int, page_size: int) -> tuple[int, list[DeviceTransaction]]:
    stmt = tx_query(f)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(
        stmt.order_by(DeviceTransaction.created_at.desc(), DeviceTransaction.id.desc())
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    return total or 0, list(items)


# ---------- Excel 导出 ----------
STATUS_LABEL = {
    "in_stock": "在库", "pending_sign": "待签收", "assigned": "长期配备", "returning": "归还中",
    "loan_pending": "借出待签收", "loaned": "临时借出", "loan_returning": "借用归还中",
    "repairing": "维修中", "scrapped": "已报废",
}
ACTION_LABEL = {
    "stock_in": "采购入库", "assign": "分配", "cancel_assign": "撤销分配", "sign": "签收",
    "return_request": "提交归还", "recall": "发起回收", "accept_return": "验收入库",
    "loan_out": "临时借出", "loan_cancel": "撤销借出", "loan_sign": "借用签收",
    "loan_return_request": "借用归还", "loan_accept": "借用验收", "scrap": "报废",
}
EXPORT_LIMIT = 50000


def _workbook(title: str, header: list[str], rows, widths: list[int]) -> bytes:
    wb = Workbook(write_only=False)
    ws = wb.active
    ws.title = title
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths):
        ws.column_dimensions[ws.cell(row=1, column=i + 1).column_letter].width = w
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _local(dt: datetime | None) -> str:
    return dt.astimezone(_tz()).strftime("%Y-%m-%d %H:%M") if dt else ""


def export_devices(db: Session) -> bytes:
    idle_by_device = {i.device.id: i for i in idle.compute(db)}
    rows = []
    for d in db.scalars(select(Device).order_by(Device.code)):
        i = idle_by_device.get(d.id)
        rows.append([
            d.code, d.brand, d.model, d.sn, d.imei, d.color, d.storage, STATUS_LABEL.get(d.status, d.status),
            d.owner.name if d.owner else "", d.holder.name if d.holder else "",
            d.holder.department if d.holder else "",
            d.purchase_date, float(d.purchase_price) if d.purchase_price is not None else None,
            _local(i.last_used_at) if i else "", i.idle_days if i else None, i.level_label if i else "",
            d.accessories, d.remark,
        ])
    return _workbook(
        "设备台账",
        ["设备编号", "品牌", "型号", "SN", "IMEI", "颜色", "存储", "状态", "长期配备人", "当前持有人", "持有人部门",
         "采购日期", "采购价格", "最后使用", "闲置天数", "闲置等级", "配件", "备注"],
        rows, [16, 10, 16, 18, 18, 8, 8, 10, 10, 10, 12, 12, 10, 16, 8, 10, 20, 20],
    )


def export_transactions(db: Session, f: TxFilter) -> bytes:
    fh, th, op = aliased(Employee), aliased(Employee), aliased(Employee)
    stmt = (
        tx_query(f)
        .outerjoin(fh, fh.id == DeviceTransaction.from_holder_id)
        .outerjoin(th, th.id == DeviceTransaction.to_holder_id)
        .join(op, op.id == DeviceTransaction.operator_id)
        .with_only_columns(
            DeviceTransaction.created_at, Device.code, Device.brand, Device.model, DeviceTransaction.action,
            DeviceTransaction.from_status, DeviceTransaction.to_status, fh.name, th.name, op.name,
            DeviceTransaction.reason,
        )
        .order_by(DeviceTransaction.created_at.desc(), DeviceTransaction.id.desc())
        .limit(EXPORT_LIMIT)
    )
    rows = [
        [_local(t), code, f"{b} {m}", ACTION_LABEL.get(a, a), STATUS_LABEL.get(fs, fs or ""),
         STATUS_LABEL.get(ts, ts), fhn or "库房", thn or "库房", opn, reason]
        for t, code, b, m, a, fs, ts, fhn, thn, opn, reason in db.execute(stmt)
    ]
    return _workbook(
        "流转记录",
        ["时间", "设备编号", "型号", "操作", "原状态", "新状态", "原持有人", "新持有人", "操作人", "原因"],
        rows, [17, 16, 22, 10, 10, 10, 10, 10, 10, 40],
    )
