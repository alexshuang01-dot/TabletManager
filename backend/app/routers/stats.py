from datetime import date

from fastapi import APIRouter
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
from ..schemas import DashboardOut, HolderCount
from ..services import idle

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
