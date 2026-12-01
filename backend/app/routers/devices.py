"""管理员：设备档案、入库、分配、回收、验收。"""

from datetime import date

from fastapi import APIRouter, File, HTTPException, Response, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..deps import DB, AdminUser
from ..models import Device, DeviceTransaction, Employee, TxAction
from ..schemas import (
    AssignIn,
    DeviceCreate,
    DeviceOut,
    DeviceUpdate,
    ImportErrorOut,
    ImportResultOut,
    ReasonIn,
    RecallIn,
    TransactionOut,
)
from ..services import assignment, device_import
from ..services import loan as loan_svc
from ..services.transfer import stock_in, transition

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


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/import-template")
def import_template(_: AdminUser):
    return Response(
        device_import.template(), media_type=XLSX,
        headers={"Content-Disposition": "attachment; filename*=UTF-8''device_import_template.xlsx"},
    )


@router.post("/import", response_model=ImportResultOut)
async def import_devices(db: DB, admin: AdminUser, file: UploadFile = File(...), dry_run: bool = True):
    """先 dry_run=true 校验，再 dry_run=false 正式导入。任何一行有错都不会导入。"""
    data = await file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "文件不能超过 10MB")
    res = device_import.parse(db, data)
    errors = [ImportErrorOut(row=e.row, field=e.field, message=e.message) for e in res.errors]
    if errors or dry_run:
        return ImportResultOut(total=len(res.rows), errors=errors, created=[])
    created = []
    for row in res.rows:
        fields = {k: v for k, v in row.items() if not k.startswith("_")}
        device = Device(**fields, code=next_device_code(db))
        stock_in(db, device, admin, f"批量导入（{file.filename or 'Excel'} 第 {row['_row']} 行）")
        created.append(device.code)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "SN 或 IMEI 与已有设备重复，请重新校验") from None
    return ImportResultOut(total=len(created), errors=[], created=created)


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
        raise HTTPException(409, "SN 或 IMEI 与其他设备重复") from None
    return device


@router.post("/{device_id}/scrap", response_model=DeviceOut)
def scrap_device(device_id: int, body: RecallIn, db: DB, admin: AdminUser):
    """报废（不可逆）。设备必须先回到库存。"""
    device = get_device_or_404(db, device_id, lock=True)
    transition(db, device, TxAction.SCRAP, admin, reason=body.reason)
    db.commit()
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
