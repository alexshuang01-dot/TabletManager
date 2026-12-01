"""人员管理（管理员）。"""

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from ..deps import DB, AdminUser
from ..models import Device, Employee
from ..schemas import (
    DeactivateIn,
    EmployeeAdminOut,
    EmployeeCreate,
    EmployeeOut,
    EmployeeUpdate,
    FollowUpItem,
    HoldingsOut,
    OffboardOut,
)
from ..services import people

router = APIRouter(prefix="/api/employees", tags=["employees"])


def _get(db, emp_id: int, *, lock: bool = False) -> Employee:
    q = select(Employee).where(Employee.id == emp_id)
    if lock:
        q = q.with_for_update()
    emp = db.scalar(q)
    if emp is None:
        raise HTTPException(404, "员工不存在")
    return emp


def _with_counts(db, emps: list[Employee]) -> list[EmployeeAdminOut]:
    ids = [e.id for e in emps]
    owned = dict(db.execute(
        select(Device.owner_id, func.count()).where(Device.owner_id.in_(ids)).group_by(Device.owner_id)).all())
    held = dict(db.execute(
        select(Device.holder_id, func.count()).where(Device.holder_id.in_(ids)).group_by(Device.holder_id)).all())
    return [
        EmployeeAdminOut.model_validate(e).model_copy(update={"owned_count": owned.get(e.id, 0), "held_count": held.get(e.id, 0)})
        for e in emps
    ]


def _commit(db) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "钉钉 UserID 已被其他员工使用") from None


@router.get("", response_model=list[EmployeeOut])
def list_active(db: DB, _: AdminUser, role: str | None = None):
    """在职员工下拉选项（分配设备等场景）。"""
    q = select(Employee).where(Employee.active).order_by(Employee.id)
    if role:
        q = q.where(Employee.role == role)
    return db.scalars(q).all()


@router.get("/manage", response_model=list[EmployeeAdminOut])
def list_for_manage(db: DB, _: AdminUser, q: str | None = None, role: str | None = None, include_inactive: bool = False):
    stmt = select(Employee).order_by(Employee.active.desc(), Employee.id)
    if not include_inactive:
        stmt = stmt.where(Employee.active)
    if role:
        stmt = stmt.where(Employee.role == role)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Employee.name.ilike(like), Employee.department.ilike(like), Employee.mobile.ilike(like)))
    return _with_counts(db, list(db.scalars(stmt).all()))


@router.post("", response_model=EmployeeAdminOut, status_code=201)
def create_employee(body: EmployeeCreate, db: DB, _: AdminUser):
    emp = Employee(**{k: (v.strip() or None) if isinstance(v, str) and k != "role" else v
                      for k, v in body.model_dump().items()})
    db.add(emp)
    _commit(db)
    return _with_counts(db, [emp])[0]


@router.patch("/{emp_id}", response_model=EmployeeAdminOut)
def update_employee(emp_id: int, body: EmployeeUpdate, db: DB, admin: AdminUser):
    emp = _get(db, emp_id, lock=True)
    data = body.model_dump(exclude_unset=True)
    if "role" in data and data["role"] is not None:
        people.check_role_change(db, emp, data["role"], admin)
    for k, v in data.items():
        if k in ("name", "role") and v is None:
            continue
        setattr(emp, k, v.strip() or None if isinstance(v, str) and k not in ("name", "role") else v)
    _commit(db)
    return _with_counts(db, [emp])[0]


@router.get("/{emp_id}/holdings", response_model=HoldingsOut)
def get_holdings(emp_id: int, db: DB, _: AdminUser):
    h = people.holdings(db, _get(db, emp_id))
    return HoldingsOut(devices=h.devices, pending_applications=h.pending_applications,
                       pending_loan_requests=h.pending_loan_requests)


@router.post("/{emp_id}/deactivate", response_model=OffboardOut)
def deactivate(emp_id: int, body: DeactivateIn, db: DB, admin: AdminUser):
    emp = _get(db, emp_id, lock=True)
    res = people.deactivate(db, emp, admin, recall_owned=body.recall_owned, reason=body.reason)
    db.commit()
    return OffboardOut(
        recalled=res.recalled, cancelled_assign=res.cancelled_assign, cancelled_loans=res.cancelled_loans,
        cancelled_requests=res.cancelled_requests,
        follow_up=[FollowUpItem(code=c, note=n) for c, n in res.follow_up],
    )


@router.post("/{emp_id}/activate", response_model=EmployeeAdminOut)
def activate(emp_id: int, db: DB, _: AdminUser):
    emp = _get(db, emp_id, lock=True)
    people.reactivate(emp)
    db.commit()
    return _with_counts(db, [emp])[0]
