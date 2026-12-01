from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from ..config import settings
from ..deps import DB, CurrentUser, create_token
from ..models import Employee
from ..schemas import DevLoginIn, EmployeeOut, TokenOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _ensure_dev_login() -> None:
    if not settings.enable_dev_login:
        raise HTTPException(404, "开发登录已关闭")


@router.get("/dev-users", response_model=list[EmployeeOut])
def dev_users(db: DB):
    """开发登录：列出可选员工。后续替换为钉钉免登。"""
    _ensure_dev_login()
    return db.scalars(select(Employee).where(Employee.active).order_by(Employee.role, Employee.id)).all()


@router.post("/dev-login", response_model=TokenOut)
def dev_login(body: DevLoginIn, db: DB):
    _ensure_dev_login()
    user = db.get(Employee, body.employee_id)
    if user is None or not user.active:
        raise HTTPException(404, "员工不存在")
    return TokenOut(access_token=create_token(user.id), user=EmployeeOut.model_validate(user))


@router.get("/me", response_model=EmployeeOut)
def me(user: CurrentUser):
    return user
