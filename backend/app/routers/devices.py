"""管理员：设备档案、入库、分配、回收、验收。"""

from datetime import date

from fastapi import APIRouter, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..deps import DB, AdminUser
from ..models import Device, DeviceTransaction, Employee
from ..schemas import (
    AssignIn,
    DeviceCreate,
    DeviceOut,
    DeviceUpdate,
    ReasonIn,
    RecallIn,
    TransactionOut,
)
from ..services import assignment
from ..services import loan as loan_svc
from ..services.transfer import stock_in

router = APIRouter(prefix="/api/devices", tags=["devices"])


def next_device_code(db: Session) -> str:
    prefix = f"{settings.device_code_prefix}-{date.today():%Y%m}-"
    last = db.scalar(
        select(Device.code).where(Device.code.like(f"{prefix}%")).order_by(Device.code.desc()).limit(1)
    )
    seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{seq:04d}"


def get_device_or_404(db: Session, device_id: int, *, lock: bool = False) -> Device:
    q = select(Device).where(Device.id == device_id)
    if lock:
        q = q.with_for_update()
    device = db.scalar(q)
    if device is None:
        raise HTTPException(404, "设备不存在")
    return device


@router.get("", response_model=list[DeviceOut])
def list_devices(db: DB, _: AdminUser, status: str | None = None, q: str | None = None):
    stmt = select(Device).order_by(Device.id.desc())
    if status:
        stmt = stmt.where(Device.status == status)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(Device.code.ilike(like), Device.sn.ilike(like), Device.model.ilike(like), Device.brand.ilike(like))
        )
    return db.scalars(stmt).all()


@router.post("", response_model=DeviceOut, status_code=201)
def create_device(body: DeviceCreate, db: DB, admin: AdminUser):
    device = Device(**body.model_dump(), code=next_device_code(db))
    stock_in(db, device, admin)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "SN、IMEI 或设备编号重复") from None
    db.refresh(device)
    return device


@router.get("/{device_id}", response_model=DeviceOut)
def get_device(device_id: int, db: DB, _: AdminUser):
    return get_device_or_404(db, device_id)


@router.patch("/{device_id}", response_model=DeviceOut)
def update_device(device_id: int, body: DeviceUpdate, db: DB, _: AdminUser):
    device = get_device_or_404(db, device_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(device, k, v)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "IMEI 重复") from None
    return device


@router.get("/{device_id}/transactions", response_model=list[TransactionOut])
def device_history(device_id: int, db: DB, _: AdminUser):
    get_device_or_404(db, device_id)
    return db.scalars(
        select(DeviceTransaction).where(DeviceTransaction.device_id == device_id).order_by(DeviceTransaction.id.desc())
    ).all()


@router.post("/{device_id}/assign", response_model=DeviceOut)
def assign_device(device_id: int, body: AssignIn, db: DB, admin: AdminUser):
    device = get_device_or_404(db, device_id, lock=True)
    employee = db.get(Employee, body.employee_id)
    if employee is None:
        raise HTTPException(404, "员工不存在")
    assignment.assign(db, device, employee, admin, reason=body.reason)
    db.commit()
    return device


@router.post("/{device_id}/cancel-assign", response_model=DeviceOut)
def cancel_assign(device_id: int, body: ReasonIn, db: DB, admin: AdminUser):
    device = get_device_or_404(db, device_id, lock=True)
    assignment.cancel_assign(db, device, admin, body.reason)
    db.commit()
    return device


@router.post("/{device_id}/recall", response_model=DeviceOut)
def recall_device(device_id: int, body: RecallIn, db: DB, admin: AdminUser):
    device = get_device_or_404(db, device_id, lock=True)
    assignment.recall(db, device, admin, body.reason)
    db.commit()
    return device


@router.post("/{device_id}/accept-return", response_model=DeviceOut)
def accept_return(device_id: int, body: ReasonIn, db: DB, admin: AdminUser):
    device = get_device_or_404(db, device_id, lock=True)
    assignment.accept_return(db, device, admin, body.reason)
    db.commit()
    return device


@router.post("/{device_id}/cancel-loan", response_model=DeviceOut)
def cancel_loan(device_id: int, body: ReasonIn, db: DB, admin: AdminUser):
    device = get_device_or_404(db, device_id, lock=True)
    loan_svc.cancel(db, device, admin, body.reason)
    db.commit()
    return device


@router.post("/{device_id}/accept-loan", response_model=DeviceOut)
def accept_loan(device_id: int, body: ReasonIn, db: DB, admin: AdminUser):
    device = get_device_or_404(db, device_id, lock=True)
    loan_svc.accept(db, device, admin, body.reason)
    db.commit()
    return device
