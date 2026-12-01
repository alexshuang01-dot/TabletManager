from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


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
    department: str | None = Field(default=None, max_length=128)
    mobile: str | None = Field(default=None, max_length=32)
    role: str = Field(default="sales", pattern="^(admin|sales)$")
    dingtalk_userid: str | None = Field(default=None, max_length=64)


class EmployeeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    department: str | None = Field(default=None, max_length=128)
    mobile: str | None = Field(default=None, max_length=32)
    role: str | None = Field(default=None, pattern="^(admin|sales)$")
    dingtalk_userid: str | None = Field(default=None, max_length=64)


class EmployeeAdminOut(ORM):
    id: int
    name: str
    department: str | None
    mobile: str | None
    role: str
    active: bool
    dingtalk_userid: str | None
    deactivated_at: datetime | None
    created_at: datetime
    owned_count: int = 0  # 长期配备中（含已调出借给别人的）
    held_count: int = 0   # 当前实际持有（含借用）


class DeactivateIn(BaseModel):
    recall_owned: bool = True
    reason: str | None = Field(default=None, max_length=200)


class FollowUpItem(BaseModel):
    code: str
    note: str


class OffboardOut(BaseModel):
    recalled: list[str]
    cancelled_assign: list[str]
    cancelled_loans: list[str]
    cancelled_requests: int
    follow_up: list[FollowUpItem]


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

    brand: str | None = Field(default=None, min_length=1, max_length=64)
    model: str | None = Field(default=None, min_length=1, max_length=64)
    sn: str | None = Field(default=None, min_length=1, max_length=64)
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


class PhotoOut(ORM):
    id: int
    original_name: str | None
    content_type: str
    size: int
    created_at: datetime


class ImportErrorOut(BaseModel):
    row: int
    field: str
    message: str


class ImportResultOut(BaseModel):
    total: int
    errors: list[ImportErrorOut]
    created: list[str]  # 导入成功的设备编号（dry_run 时为空）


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


# ---------- 临时借用 ----------
class ActivityOut(ORM):
    id: int
    name: str
    activity_date: date
    location: str | None


class ActivitySummary(ActivityOut):
    request_count: int
    device_count: int
    active_count: int


class LoanRequestCreate(BaseModel):
    activity_name: str = Field(min_length=1, max_length=128)
    activity_date: date
    location: str | None = Field(default=None, max_length=255)
    start_date: date
    due_date: date
    quantity: int = Field(ge=1, le=50)
    users: str | None = Field(default=None, max_length=255)
    remark: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def check_dates(self):
        if self.due_date < self.start_date:
            raise ValueError("预计归还日期不能早于借用开始日期")
        return self


class LoanApproveIn(BaseModel):
    device_ids: list[int] = Field(min_length=1)
    comment: str | None = None


class LoanOut(ORM):
    id: int
    request_id: int
    device: DeviceOut
    borrower: EmployeeBrief
    original_owner: EmployeeBrief | None
    due_date: date
    status: str
    signed_at: datetime | None
    closed_at: datetime | None
    overdue: bool = False

    @model_validator(mode="after")
    def compute_overdue(self):
        self.overdue = self.status in ("pending_sign", "active", "returning") and self.due_date < date.today()
        return self


class LoanRequestOut(ORM):
    id: int
    applicant: EmployeeBrief
    activity: ActivityOut
    start_date: date
    due_date: date
    quantity: int
    users: str | None
    remark: str | None
    status: str
    approver: EmployeeBrief | None
    approved_at: datetime | None
    approve_comment: str | None
    loans: list[LoanOut]
    created_at: datetime


# ---------- 闲置管理 ----------
class IdleReportOut(ORM):
    id: int
    device: DeviceOut
    employee: EmployeeBrief
    reason: str
    status: str
    reviewer: EmployeeBrief | None
    reviewed_at: datetime | None
    review_comment: str | None
    created_at: datetime


class IdleReportBrief(ORM):
    id: int
    reason: str
    status: str
    created_at: datetime


class IdleDeviceOut(ORM):
    device: DeviceOut
    owner: EmployeeBrief
    last_used_at: datetime
    last_used_source: str
    idle_days: int
    level: int  # 0 正常 1 关注 2 提醒 3 重点预警 4 建议回收
    level_label: str
    pending_report: IdleReportBrief | None


class UsageIn(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class IdleReportIn(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class IdleReviewIn(BaseModel):
    decision: str = Field(pattern="^(recall|keep)$")
    comment: str | None = Field(default=None, max_length=500)


class ThresholdsIO(BaseModel):
    days: list[int] = Field(min_length=4, max_length=4)
    labels: list[str] = []


class HoldingsOut(BaseModel):
    devices: list[DeviceOut]
    pending_applications: int
    pending_loan_requests: int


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
    pending_loan_requests: int
    overdue_loans: int
    idle_warning: int  # 闲置等级 >= 1（关注及以上）
    idle_suggest_recall: int  # 达到“建议回收”
    pending_idle_reports: int
    utilization: float  # (长期配备 + 临时借出) / (总数 - 报废)
    holders: list[HolderCount]


# ---------- 数据统计 ----------
class DeptCount(BaseModel):
    department: str
    count: int


class ModelCount(BaseModel):
    model: str
    total: int
    in_use: int


class HolderStat(BaseModel):
    employee_id: int
    name: str
    department: str | None
    owned: int
    borrowing: int
    max_idle_days: int | None


class OverviewOut(BaseModel):
    total: int
    by_status: dict[str, int]
    utilization: float
    idle_levels: list[int]
    idle_level_labels: list[str]
    loans_this_month: int
    by_department: list[DeptCount]
    by_model: list[ModelCount]
    holders: list[HolderStat]


class TrendPoint(BaseModel):
    month: str
    stock_in: int
    assigned: int
    loaned: int
    returned: int
    utilization: float | None  # 月末（当月为当前）使用率；当时没有设备则为空
    total: int


class DeviceBrief(ORM):
    id: int
    code: str
    brand: str
    model: str


class TxRecordOut(TransactionOut):
    device: DeviceBrief


class TxPageOut(BaseModel):
    total: int
    items: list[TxRecordOut]
