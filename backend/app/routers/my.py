"""销售端：我的设备、签收、归还。所有查询都限定为当前用户本人。"""

from fastapi import APIRouter, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..deps import DB, CurrentUser
from ..models import Device, DeviceStatus, DeviceTransaction, Employee
from ..schemas import DeviceOut, ReasonIn, TransactionOut
from ..services import assignment
from ..services import loan as loan_svc

router = APIRouter(prefix="/api/my", tags=["my"])


def _mine(db: Session, user: Employee, device_id: int, *, lock: bool = False) -> Device:
    q = select(Device).where(
        Device.id == device_id, or_(Device.owner_id == user.id, Device.holder_id == user.id)
    )
    if lock:
        q = q.with_for_update()
    device = db.scalar(q)
    if device is None:  # 不区分“不存在”和“不是你的”，避免泄露信息
        raise HTTPException(404, "设备不存在")
    return device


@router.get("/devices", response_model=list[DeviceOut])
def my_devices(db: DB, user: CurrentUser):
    return db.scalars(
        select(Device).where(or_(Device.owner_id == user.id, Device.holder_id == user.id)).order_by(Device.id)
    ).all()


@router.get("/devices/{device_id}/transactions", response_model=list[TransactionOut])
def my_device_history(device_id: int, db: DB, user: CurrentUser):
    """只返回与本人相关的流转记录，不暴露设备在其他人手里的历史。"""
    _mine(db, user, device_id)
    return db.scalars(
        select(DeviceTransaction)
        .where(
            DeviceTransaction.device_id == device_id,
            or_(DeviceTransaction.from_holder_id == user.id, DeviceTransaction.to_holder_id == user.id),
        )
        .order_by(DeviceTransaction.id.desc())
    ).all()


@router.post("/devices/{device_id}/sign", response_model=DeviceOut)
def sign(device_id: int, db: DB, user: CurrentUser):
    device = _mine(db, user, device_id, lock=True)
    if device.status == DeviceStatus.LOAN_PENDING:
        loan_svc.sign(db, device, user)
    else:
        assignment.sign(db, device, user)
    db.commit()
    return device


@router.post("/devices/{device_id}/return", response_model=DeviceOut)
def return_device(device_id: int, body: ReasonIn, db: DB, user: CurrentUser):
    device = _mine(db, user, device_id, lock=True)
    if device.status == DeviceStatus.LOANED:
        loan_svc.request_return(db, device, user, body.reason)
    else:
        assignment.request_return(db, device, user, body.reason)
    db.commit()
    return device
