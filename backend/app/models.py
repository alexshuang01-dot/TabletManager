from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text, func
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
    # 以下状态后续迭代使用
    LOANED = "loaned"              # 临时借出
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


class ApplicationStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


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
    role: Mapped[str] = mapped_column(String(16), default=Role.SALES)
    active: Mapped[bool] = mapped_column(default=True)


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

    from_holder: Mapped[Employee | None] = relationship(foreign_keys=[from_holder_id])
    to_holder: Mapped[Employee | None] = relationship(foreign_keys=[to_holder_id])
    operator: Mapped[Employee] = relationship(foreign_keys=[operator_id])
