"""开发用初始数据：仅在 employees 表为空时写入。"""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Device, Employee, Role
from .routers.devices import next_device_code
from .services.transfer import stock_in


def seed_if_empty(db: Session) -> None:
    if db.scalar(select(func.count()).select_from(Employee)):
        return
    admin = Employee(name="张管理", department="行政部", role=Role.ADMIN, dingtalk_userid="dev_admin")
    db.add_all([
        admin,
        Employee(name="李销售", department="销售一部", role=Role.SALES, dingtalk_userid="dev_sales_li"),
        Employee(name="王销售", department="销售二部", role=Role.SALES, dingtalk_userid="dev_sales_wang"),
    ])
    db.flush()
    samples = [
        ("Apple", "iPad Air 11", "深空灰", "DMPXK1A2B3C4", None, "128GB"),
        ("Apple", "iPad 10", "银色", "DMPXK5D6E7F8", "356789012345671", "64GB"),
        ("Huawei", "MatePad 11.5", "曜石黑", "HWMP0011223344", None, "256GB"),
    ]
    for brand, model, color, sn, imei, storage in samples:
        d = Device(
            code=next_device_code(db), brand=brand, model=model, color=color, sn=sn, imei=imei,
            storage=storage, purchase_date=date(2026, 11, 1), purchase_price=Decimal("3999.00"),
            accessories="充电器, 数据线, 保护套",
        )
        stock_in(db, d, admin, "初始化数据")
    db.commit()
