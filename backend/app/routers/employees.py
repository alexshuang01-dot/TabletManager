from fastapi import APIRouter
from sqlalchemy import select

from ..deps import DB, AdminUser
from ..models import Employee
from ..schemas import EmployeeCreate, EmployeeOut

router = APIRouter(prefix="/api/employees", tags=["employees"])


@router.get("", response_model=list[EmployeeOut])
def list_employees(db: DB, _: AdminUser, role: str | None = None):
    q = select(Employee).where(Employee.active).order_by(Employee.id)
    if role:
        q = q.where(Employee.role == role)
    return db.scalars(q).all()


@router.post("", response_model=EmployeeOut, status_code=201)
def create_employee(body: EmployeeCreate, db: DB, _: AdminUser):
    emp = Employee(**body.model_dump())
    db.add(emp)
    db.commit()
    return emp
