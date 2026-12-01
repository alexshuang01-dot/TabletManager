from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import Employee, Role

bearer = HTTPBearer(auto_error=False)

DB = Annotated[Session, Depends(get_db)]


def create_token(employee_id: int) -> str:
    payload = {
        "sub": str(employee_id),
        "exp": datetime.now(UTC) + timedelta(hours=settings.jwt_expire_hours),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def current_user(
    db: DB,
    cred: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Employee:
    if cred is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "未登录")
    try:
        payload = jwt.decode(cred.credentials, settings.jwt_secret, algorithms=["HS256"])
        emp_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "登录已失效") from None
    user = db.get(Employee, emp_id)
    if user is None or not user.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "用户不存在或已停用")
    return user


def require_admin(user: Annotated[Employee, Depends(current_user)]) -> Employee:
    if user.role != Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "需要管理员权限")
    return user


CurrentUser = Annotated[Employee, Depends(current_user)]
AdminUser = Annotated[Employee, Depends(require_admin)]
