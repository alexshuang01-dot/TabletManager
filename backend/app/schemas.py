from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- 员工 ----------
class EmployeeOut(ORM):
    id: int
    name: str
    department: str | None
    role: str
    active: bool


class EmployeeBrief(ORM):
    id: int
    name: str


class EmployeeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    department: str | None = None
    role: str = Field(default="sales", pattern="^(admin|sales)$")
    dingtalk_userid: str | None = None


# ---------- 认证 ----------
class DevLoginIn(BaseModel):
    employee_id: int


class TokenOut(BaseModel):
    access_token: str
    user: EmployeeOut


# ---------- 设备 ----------
class DeviceCreate(BaseModel):
    brand: str = Field(min_length=1, max_length=64)
    model: str = Field(min_length=1, max_length=64)
    color: str | None = None
    sn: str = Field(min_length=1, max_length=64)
    imei: str | None = None
    storage: str | None = None
    purchase_date: date | None = None
    purchase_price: Decimal | None = Field(default=None, ge=0)
    accessories: str | None = None
    remark: str | None = None


class DeviceUpdate(BaseModel):
    """只允许修改档案信息，状态和归属不能通过这里改。"""

    brand: str | None = None
    model: str | None = None
    color: str | None = None
    imei: str | None = None
    storage: str | None = None
    purchase_date: date | None = None
    purchase_price: Decimal | None = Field(default=None, ge=0)
    accessories: str | None = None
    remark: str | None = None


class DeviceOut(ORM):
    id: int
    code: str
    brand: str
    model: str
    color: str | None
    sn: str
    imei: str | None
    storage: str | None
    purchase_date: date | None
    purchase_price: Decimal | None
    accessories: str | None
    remark: str | None
    status: str
    owner: EmployeeBrief | None
    holder: EmployeeBrief | None
    created_at: datetime


class TransactionOut(ORM):
    id: int
    action: str
    from_status: str | None
    to_status: str
    from_holder: EmployeeBrief | None
    to_holder: EmployeeBrief | None
    operator: EmployeeBrief
    reason: str | None
    created_at: datetime


class ReasonIn(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class RecallIn(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class AssignIn(BaseModel):
    employee_id: int
    reason: str | None = None


# ---------- 申请 ----------
class ApplicationCreate(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class ApproveIn(BaseModel):
    device_id: int
    comment: str | None = None


class RejectIn(BaseModel):
    comment: str = Field(min_length=1, max_length=500)


class ApplicationOut(ORM):
    id: int
    applicant: EmployeeBrief
    reason: str
    status: str
    approver: EmployeeBrief | None
    approved_at: datetime | None
    approve_comment: str | None
    device: DeviceOut | None
    created_at: datetime


# ---------- 统计 ----------
class HolderCount(BaseModel):
    employee_id: int
    name: str
    count: int


class DashboardOut(BaseModel):
    total: int
    by_status: dict[str, int]
    pending_applications: int
    pending_sign: int
    returning: int
    utilization: float  # 长期配备中 / (总数 - 报废)
    holders: list[HolderCount]
