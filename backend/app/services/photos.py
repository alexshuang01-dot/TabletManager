"""设备照片：存本地目录，数据库只记元数据。文件名随机生成，按文件头识别真实格式。"""

import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from ..config import settings
from ..models import Device, DevicePhoto, Employee
from .transfer import TransitionError

MAX_PER_DEVICE = 10

# 文件头 → (content_type, 扩展名)
_SIGNATURES = [
    (b"\xff\xd8\xff", ("image/jpeg", ".jpg")),
    (b"\x89PNG\r\n\x1a\n", ("image/png", ".png")),
]


def _sniff(data: bytes) -> tuple[str, str] | None:
    for sig, kind in _SIGNATURES:
        if data.startswith(sig):
            return kind
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ("image/webp", ".webp")
    return None


def upload_dir() -> Path:
    p = Path(settings.upload_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def save(db: Session, device: Device, data: bytes, original_name: str | None, user: Employee) -> DevicePhoto:
    if len(data) > settings.max_photo_mb * 1024 * 1024:
        raise TransitionError(f"照片不能超过 {settings.max_photo_mb}MB")
    kind = _sniff(data)
    if kind is None:
        raise TransitionError("只支持 JPG、PNG、WebP 格式的图片")
    count = db.query(DevicePhoto).filter(DevicePhoto.device_id == device.id).count()
    if count >= MAX_PER_DEVICE:
        raise TransitionError(f"每台设备最多 {MAX_PER_DEVICE} 张照片")
    content_type, ext = kind
    stored = uuid.uuid4().hex + ext
    (upload_dir() / stored).write_bytes(data)
    photo = DevicePhoto(
        device_id=device.id, stored_name=stored, original_name=(original_name or "")[:255] or None,
        content_type=content_type, size=len(data), uploaded_by_id=user.id,
    )
    db.add(photo)
    return photo


def path_of(photo: DevicePhoto) -> Path:
    return upload_dir() / photo.stored_name


def delete(db: Session, photo: DevicePhoto) -> None:
    db.delete(photo)
    path_of(photo).unlink(missing_ok=True)
