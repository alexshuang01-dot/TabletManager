from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Role(StrEnum):
    ADMIN = "admin"
    SALES = "sales"


class DeviceStatus(StrEnum):
    IN_STOCK = "in_stock"          # 在库，可分配
    PENDING_SIGN = "pending_sign"  # 已分配，待销售签收
    ASSIGNED = "assigned"          # 长期配备中
    RETURNING = "returning"        # 归还/回收中，待管理员验收
    LOAN_PENDING = "loan_pending"  # 临时借出，待借用人签收
    LOANED = "loaned"              # 临时借出中
    LOAN_RETURNING = "loan_returning"  # 借用归还中，待验收
    # 以下状态后续迭代使用
    REPAIRING = "repairing"        # 维修中
    SCRAPPED = "scrapped"          # 报废


class TxAction(StrEnum):
    STOCK_IN = "stock_in"            # 采购入库
    ASSIGN = "assign"                # 管理员分配
    CANCEL_ASSIGN = "cancel_assign"  # 管理员撤销未签收的分配
    SIGN = "sign"                    # 销售签收
    RETURN_REQUEST = "return_request"  # 销售提交归还
    RECALL = "recall"                # 管理员发起回收
    ACCEPT_RETURN = "accept_return"  # 管理员验收入库
    LOAN_OUT = "loan_out"            # 临时借出
    LOAN_CANCEL = "loan_cancel"      # 撤销未签收的借出
    LOAN_SIGN = "loan_sign"          # 借用人签收
    LOAN_RETURN_REQUEST = "loan_return_request"  # 借用人提交归还
    LOAN_ACCEPT = "loan_accept"      # 管理员验收借用归还
    SCRAP = "scrap"                  # 报废


class ApplicationStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class LoanRequestStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"      # 已分配设备，借用进行中
    COMPLETED = "completed"    # 所有设备已归还验收
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class LoanStatus(StrEnum):
    PENDING_SIGN = "pending_sign"
    ACTIVE = "active"
    RETURNING = "returning"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class UsageStatus(StrEnum):
    IN_USE = "in_use"


class IdleReportStatus(StrEnum):
    PENDING = "pending"      # 待管理员处理
    RECALLED = "recalled"    # 管理员决定回收
    KEPT = "kept"            # 管理员决定继续配备
    WITHDRAWN = "withdrawn"  # 销售撤回（重新确认在用）
    RETURNED = "returned"    # 销售已主动归还设备


class AssignmentStatus(StrEnum):
    PENDING_SIGN = "pending_sign"
    ACTIVE = "active"
    RETURNING = "returning"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Employee(TimestampMixin, Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    dingtalk_userid: Mapped[str | None] = mapped_column(String(64), unique=True)
    department: Mapped[str | None] = mapped_column(String(128))
    mobile: Mapped[str | None] = mapped_column(String(32))
    role: Mapped[str] = mapped_column(String(16), default=Role.SALES)
    active: Mapped[bool] = mapped_column(default=True)
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Device(TimestampMixin, Base):
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    brand: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(64))
    color: Mapped[str | None] = mapped_column(String(32))
    sn: Mapped[str] = mapped_column(String(64), unique=True)
    imei: Mapped[str | None] = mapped_column(String(32), unique=True)
    storage: Mapped[str | None] = mapped_column(String(32))
    purchase_date: Mapped[date | None] = mapped_column(Date)
    purchase_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    accessories: Mapped[str | None] = mapped_column(Text)
    remark: Mapped[str | None] = mapped_column(Text)

    # 以下三个字段只允许通过 services.transfer 修改，保证每次变更都有流转记录
    status: Mapped[str] = mapped_column(String(16), default=DeviceStatus.IN_STOCK, index=True)
    # 长期配备归属人（签收后才设置）
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), index=True)
    # 当前实际持有人（待签收/临时借用时可能与 owner 不同）
    holder_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), index=True)

    owner: Mapped[Employee | None] = relationship(foreign_keys=[owner_id])
    holder: Mapped[Employee | None] = relationship(foreign_keys=[holder_id])


class DeviceApplication(TimestampMixin, Base):
    """销售的长期配备申请 + 审批结果。"""

    __tablename__ = "device_applications"

    id: Mapped[int] = mapped_column(primary_key=True)
    applicant_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=ApplicationStatus.PENDING, index=True)
    approver_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approve_comment: Mapped[str | None] = mapped_column(Text)
    device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id"))

    applicant: Mapped[Employee] = relationship(foreign_keys=[applicant_id])
    approver: Mapped[Employee | None] = relationship(foreign_keys=[approver_id])
    device: Mapped[Device | None] = relationship()


class DeviceAssignment(TimestampMixin, Base):
    """一次长期配备的完整生命周期：分配 → 签收 → 归还/回收 → 验收关闭。"""

    __tablename__ = "device_assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    application_id: Mapped[int | None] = mapped_column(ForeignKey("device_applications.id"))
    status: Mapped[str] = mapped_column(String(16), default=AssignmentStatus.PENDING_SIGN, index=True)
    assigned_by_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    return_reason: Mapped[str | None] = mapped_column(Text)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    device: Mapped[Device] = relationship()
    employee: Mapped[Employee] = relationship(foreign_keys=[employee_id])


class Activity(TimestampMixin, Base):
    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    activity_date: Mapped[date] = mapped_column(Date)
    location: Mapped[str | None] = mapped_column(String(255))
    created_by_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))


class LoanRequest(TimestampMixin, Base):
    """活动临时借用申请。"""

    __tablename__ = "loan_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    applicant_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"), index=True)
    start_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)  # 预计归还日期
    quantity: Mapped[int]
    users: Mapped[str | None] = mapped_column(String(255))  # 使用人员
    remark: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=LoanRequestStatus.PENDING, index=True)
    approver_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approve_comment: Mapped[str | None] = mapped_column(Text)

    applicant: Mapped[Employee] = relationship(foreign_keys=[applicant_id])
    approver: Mapped[Employee | None] = relationship(foreign_keys=[approver_id])
    activity: Mapped[Activity] = relationship()
    loans: Mapped[list["DeviceLoan"]] = relationship(back_populates="request", order_by="DeviceLoan.id")


class DeviceLoan(TimestampMixin, Base):
    """一台设备的一次临时借用。original_owner_id 记录借出时的长期配备人，归还后设备回到此人。"""

    __tablename__ = "device_loans"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("loan_requests.id"), index=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    borrower_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    original_owner_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))
    due_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), default=LoanStatus.PENDING_SIGN, index=True)
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    request: Mapped[LoanRequest] = relationship(back_populates="loans")
    device: Mapped[Device] = relationship()
    borrower: Mapped[Employee] = relationship(foreign_keys=[borrower_id])
    original_owner: Mapped[Employee | None] = relationship(foreign_keys=[original_owner_id])


class DeviceTransaction(Base):
    """设备流转流水，只追加不修改。"""

    __tablename__ = "device_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    action: Mapped[str] = mapped_column(String(32))
    from_status: Mapped[str | None] = mapped_column(String(16))
    to_status: Mapped[str] = mapped_column(String(16))
    from_holder_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))
    to_holder_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))
    operator_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    device: Mapped[Device] = relationship()
    from_holder: Mapped[Employee | None] = relationship(foreign_keys=[from_holder_id])
    to_holder: Mapped[Employee | None] = relationship(foreign_keys=[to_holder_id])
    operator: Mapped[Employee] = relationship(foreign_keys=[operator_id])


class DeviceUsageReport(Base):
    """销售的使用情况反馈（确认“仍在使用”）。用于计算最后使用日期。"""

    __tablename__ = "device_usage_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), default=UsageStatus.IN_USE)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class IdleReport(TimestampMixin, Base):
    """销售主动申报闲置，由管理员审核决定是否回收。"""

    __tablename__ = "idle_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=IdleReportStatus.PENDING, index=True)
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_comment: Mapped[str | None] = mapped_column(Text)

    device: Mapped[Device] = relationship()
    employee: Mapped[Employee] = relationship(foreign_keys=[employee_id])
    reviewer: Mapped[Employee | None] = relationship(foreign_keys=[reviewer_id])


class SystemSetting(Base):
    """键值配置，如闲置预警阈值。"""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict | list] = mapped_column(JSON)
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class DevicePhoto(Base):
    __tablename__ = "device_photos"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    stored_name: Mapped[str] = mapped_column(String(64), unique=True)  # 磁盘上的文件名（随机）
    original_name: Mapped[str | None] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(32))
    size: Mapped[int]
    uploaded_by_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
