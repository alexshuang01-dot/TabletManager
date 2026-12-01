from datetime import date

from fastapi import APIRouter, Query, Response
from sqlalchemy import func, select

from ..deps import DB, AdminUser
from ..models import (
    ApplicationStatus,
    Device,
    DeviceApplication,
    DeviceLoan,
    DeviceStatus,
    Employee,
    IdleReport,
    IdleReportStatus,
    LoanRequest,
    LoanRequestStatus,
    LoanStatus,
)
from ..schemas import DashboardOut, HolderCount, OverviewOut, TrendPoint, TxPageOut
from ..services import idle
from ..services import stats as stats_svc

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: DB, _: AdminUser):
    by_status = {s: 0 for s in DeviceStatus}
    for status, count in db.execute(select(Device.status, func.count()).group_by(Device.status)):
        by_status[status] = count
    total = sum(by_status.values())
    usable = total - by_status[DeviceStatus.SCRAPPED]
    in_use = (
        by_status[DeviceStatus.ASSIGNED] + by_status[DeviceStatus.LOANED] + by_status[DeviceStatus.LOAN_RETURNING]
    )

    pending_apps = db.scalar(
        select(func.count()).select_from(DeviceApplication).where(DeviceApplication.status == ApplicationStatus.PENDING)
    )
    pending_loans = db.scalar(
        select(func.count()).select_from(LoanRequest).where(LoanRequest.status == LoanRequestStatus.PENDING)
    )
    overdue = db.scalar(
        select(func.count()).select_from(DeviceLoan).where(
            DeviceLoan.status.in_((LoanStatus.PENDING_SIGN, LoanStatus.ACTIVE, LoanStatus.RETURNING)),
            DeviceLoan.due_date < date.today(),
        )
    )
    idle_infos = idle.compute(db)
    pending_idle = db.scalar(
        select(func.count()).select_from(IdleReport).where(IdleReport.status == IdleReportStatus.PENDING)
    )
    holders = db.execute(
        select(Employee.id, Employee.name, func.count(Device.id))
        .join(Device, Device.holder_id == Employee.id)
        .group_by(Employee.id, Employee.name)
        .order_by(func.count(Device.id).desc())
    ).all()

    return DashboardOut(
        total=total,
        by_status=by_status,
        pending_applications=pending_apps or 0,
        pending_sign=by_status[DeviceStatus.PENDING_SIGN] + by_status[DeviceStatus.LOAN_PENDING],
        returning=by_status[DeviceStatus.RETURNING] + by_status[DeviceStatus.LOAN_RETURNING],
        pending_loan_requests=pending_loans or 0,
        overdue_loans=overdue or 0,
        idle_warning=sum(1 for i in idle_infos if i.level >= 1),
        idle_suggest_recall=sum(1 for i in idle_infos if i.level >= len(idle.DEFAULT_THRESHOLDS)),
        pending_idle_reports=pending_idle or 0,
        utilization=round(in_use / usable, 4) if usable else 0.0,
        holders=[HolderCount(employee_id=i, name=n, count=c) for i, n, c in holders],
    )


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _xlsx(data: bytes, name: str) -> Response:
    return Response(data, media_type=XLSX, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{name}"})


def _filter(employee_id, q, action, date_from, date_to) -> stats_svc.TxFilter:
    return stats_svc.TxFilter(employee_id=employee_id, q=q or None, action=action or None,
                              date_from=date_from, date_to=date_to)


@router.get("/overview", response_model=OverviewOut)
def overview(db: DB, _: AdminUser):
    return stats_svc.overview(db)


@router.get("/trend", response_model=list[TrendPoint])
def trend(db: DB, _: AdminUser, months: int = Query(12, ge=1, le=36)):
    return stats_svc.trend(db, months)


@router.get("/transactions", response_model=TxPageOut)
def transactions(
    db: DB, _: AdminUser,
    employee_id: int | None = None, q: str | None = None, action: str | None = None,
    date_from: date | None = None, date_to: date | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=200),
):
    total, items = stats_svc.search_transactions(db, _filter(employee_id, q, action, date_from, date_to), page, page_size)
    return TxPageOut(total=total, items=items)


@router.get("/export/devices")
def export_devices(db: DB, _: AdminUser):
    return _xlsx(stats_svc.export_devices(db), f"devices-{date.today():%Y%m%d}.xlsx")


@router.get("/export/transactions")
def export_transactions(
    db: DB, _: AdminUser,
    employee_id: int | None = None, q: str | None = None, action: str | None = None,
    date_from: date | None = None, date_to: date | None = None,
):
    data = stats_svc.export_transactions(db, _filter(employee_id, q, action, date_from, date_to))
    return _xlsx(data, f"transactions-{date.today():%Y%m%d}.xlsx")
