"""设备流转服务。

设备的 status / owner_id / holder_id 只能通过本模块修改，每次修改都会写入一条
device_transactions 流水（PRD 3.4：不允许直接修改设备归属而不产生历史记录）。
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from ..models import Device, DeviceStatus, DeviceTransaction, Employee, TxAction

S = DeviceStatus


@dataclass(frozen=True)
class Rule:
    from_status: frozenset[str]
    to_status: DeviceStatus


# 允许的状态迁移
RULES: dict[TxAction, Rule] = {
    TxAction.ASSIGN: Rule(frozenset({S.IN_STOCK}), S.PENDING_SIGN),
    TxAction.CANCEL_ASSIGN: Rule(frozenset({S.PENDING_SIGN}), S.IN_STOCK),
    TxAction.SIGN: Rule(frozenset({S.PENDING_SIGN}), S.ASSIGNED),
    TxAction.RETURN_REQUEST: Rule(frozenset({S.ASSIGNED}), S.RETURNING),
    TxAction.RECALL: Rule(frozenset({S.ASSIGNED}), S.RETURNING),
    TxAction.ACCEPT_RETURN: Rule(frozenset({S.RETURNING}), S.IN_STOCK),
    # 临时借用：在库或长期配备中的设备都可借出，owner 保持不变
    TxAction.LOAN_OUT: Rule(frozenset({S.IN_STOCK, S.ASSIGNED}), S.LOAN_PENDING),
    TxAction.LOAN_SIGN: Rule(frozenset({S.LOAN_PENDING}), S.LOANED),
    TxAction.LOAN_RETURN_REQUEST: Rule(frozenset({S.LOANED}), S.LOAN_RETURNING),
    # 下面两个的目标状态取决于是否有长期配备人，见 transition()
    TxAction.LOAN_CANCEL: Rule(frozenset({S.LOAN_PENDING}), S.IN_STOCK),
    TxAction.LOAN_ACCEPT: Rule(frozenset({S.LOANED, S.LOAN_RETURNING}), S.IN_STOCK),
    # 报废：只能对已回到库存的设备操作，不可逆
    TxAction.SCRAP: Rule(frozenset({S.IN_STOCK}), S.SCRAPPED),
}


class TransitionError(Exception):
    pass


def transition(
    db: Session,
    device: Device,
    action: TxAction,
    operator: Employee,
    *,
    new_holder_id: int | None = None,
    reason: str | None = None,
) -> DeviceTransaction:
    """执行一次状态迁移并记录流水。不 commit，由调用方控制事务。"""
    rule = RULES.get(action)
    if rule is None:
        raise TransitionError(f"不支持的操作 {action}")
    current = device.status
    if current not in rule.from_status:
        raise TransitionError(f"设备 {device.code} 当前状态为 {current}，不能执行 {action}")

    old_holder = device.holder_id
    to_status = rule.to_status

    match action:
        case TxAction.CANCEL_ASSIGN | TxAction.ACCEPT_RETURN:
            device.owner_id = None
            device.holder_id = None
        case TxAction.ASSIGN:
            if new_holder_id is None:
                raise TransitionError("分配必须指定领用人")
            device.holder_id = new_holder_id
        case TxAction.SIGN:
            device.owner_id = device.holder_id
        case TxAction.RETURN_REQUEST | TxAction.RECALL:
            pass  # 设备仍在销售手中，直到管理员验收
        case TxAction.LOAN_OUT:
            if new_holder_id is None:
                raise TransitionError("借出必须指定借用人")
            if new_holder_id == device.owner_id:
                raise TransitionError("不能借给设备的长期配备人本人")
            device.holder_id = new_holder_id
        case TxAction.LOAN_CANCEL | TxAction.LOAN_ACCEPT:
            # 借用结束：回到长期配备人手里，没有则回库存
            device.holder_id = device.owner_id
            to_status = S.ASSIGNED if device.owner_id else S.IN_STOCK
        case TxAction.LOAN_SIGN | TxAction.LOAN_RETURN_REQUEST | TxAction.SCRAP:
            pass

    device.status = to_status
    # 只改了外键，让 owner/holder 关系在下次访问时按新外键重新加载
    db.expire(device, ["owner", "holder"])
    tx = DeviceTransaction(
        device_id=device.id,
        action=action,
        from_status=current,
        to_status=to_status,
        from_holder_id=old_holder,
        to_holder_id=device.holder_id,
        operator_id=operator.id,
        reason=reason,
    )
    db.add(tx)
    return tx


def stock_in(db: Session, device: Device, operator: Employee, reason: str | None = None) -> DeviceTransaction:
    """新设备采购入库。"""
    device.status = S.IN_STOCK
    device.owner_id = None
    device.holder_id = None
    db.add(device)
    db.flush()  # 拿到 device.id
    tx = DeviceTransaction(
        device_id=device.id,
        action=TxAction.STOCK_IN,
        from_status=None,
        to_status=S.IN_STOCK,
        operator_id=operator.id,
        reason=reason or "采购入库",
    )
    db.add(tx)
    return tx
