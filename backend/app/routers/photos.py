"""设备照片。管理员可上传/删除；设备的配备人和持有人可以查看。"""

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from ..config import settings
from ..deps import DB, AdminUser, CurrentUser
from ..models import Device, DevicePhoto, Employee, Role
from ..schemas import PhotoOut
from ..services import photos
from .devices import get_device_or_404

router = APIRouter(prefix="/api", tags=["photos"])


def _can_view(user: Employee, device: Device) -> bool:
    return user.role == Role.ADMIN or user.id in (device.owner_id, device.holder_id)


def _get_photo(db, photo_id: int) -> DevicePhoto:
    p = db.get(DevicePhoto, photo_id)
    if p is None:
        raise HTTPException(404, "照片不存在")
    return p


@router.get("/devices/{device_id}/photos", response_model=list[PhotoOut])
def list_photos(device_id: int, db: DB, user: CurrentUser):
    device = db.get(Device, device_id)
    if device is None or not _can_view(user, device):
        raise HTTPException(404, "设备不存在")
    return db.scalars(select(DevicePhoto).where(DevicePhoto.device_id == device_id).order_by(DevicePhoto.id)).all()


@router.post("/devices/{device_id}/photos", response_model=PhotoOut, status_code=201)
async def upload_photo(device_id: int, db: DB, admin: AdminUser, file: UploadFile = File(...)):
    device = get_device_or_404(db, device_id)
    limit = settings.max_photo_mb * 1024 * 1024
    data = await file.read(limit + 1)
    photo = photos.save(db, device, data, file.filename, admin)
    db.commit()
    return photo


@router.get("/photos/{photo_id}")
def get_photo(photo_id: int, db: DB, user: CurrentUser):
    photo = _get_photo(db, photo_id)
    device = db.get(Device, photo.device_id)
    if not _can_view(user, device):
        raise HTTPException(404, "照片不存在")
    path = photos.path_of(photo)
    if not path.exists():
        raise HTTPException(404, "照片文件丢失")
    return FileResponse(path, media_type=photo.content_type, headers={"Cache-Control": "private, max-age=86400"})


@router.delete("/photos/{photo_id}", status_code=204)
def delete_photo(photo_id: int, db: DB, _: AdminUser):
    photos.delete(db, _get_photo(db, photo_id))
    db.commit()
