"""Excel 批量入库：先整体校验，全部通过才导入（要么全成功，要么一条都不导入）。"""

import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Device

MAX_ROWS = 1000

# (表头, 字段名, 是否必填, 示例)
COLUMNS = [
    ("品牌", "brand", True, "Apple"),
    ("型号", "model", True, "iPad Air 11"),
    ("SN序列号", "sn", True, "EXAMPLE-SN-0001"),
    ("IMEI", "imei", False, ""),
    ("颜色", "color", False, "深空灰"),
    ("存储容量", "storage", False, "128GB"),
    ("采购日期", "purchase_date", False, "2026-11-01"),
    ("采购价格", "purchase_price", False, "3999"),
    ("配件清单", "accessories", False, "充电器, 数据线, 保护套"),
    ("备注", "remark", False, ""),
]
MAX_LEN = {"brand": 64, "model": 64, "sn": 64, "imei": 32, "color": 32, "storage": 32}


@dataclass
class RowError:
    row: int
    field: str
    message: str


@dataclass
class ParseResult:
    rows: list[dict] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)


def template() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "设备入库"
    bold, required_fill = Font(bold=True), PatternFill("solid", fgColor="FDE2E2")
    for i, (title, _, required, example) in enumerate(COLUMNS, start=1):
        c = ws.cell(row=1, column=i, value=title + ("*" if required else ""))
        c.font = bold
        if required:
            c.fill = required_fill
        ws.cell(row=2, column=i, value=example or None)
        ws.column_dimensions[c.column_letter].width = 18
    notes = wb.create_sheet("填写说明")
    for line in [
        "1. 带 * 的列必填；第 2 行是示例，导入前请删除或覆盖。",
        "2. SN、IMEI 不能与已有设备或表内其他行重复；WiFi 版没有 IMEI 可留空。",
        "3. 采购日期格式：2026-11-01；采购价格填数字。",
        f"4. 单次最多导入 {MAX_ROWS} 行。设备编号由系统自动生成。",
        "5. 任意一行有错误时整份文件都不会导入，请按提示修改后重新上传。",
    ]:
        notes.append([line])
    notes.column_dimensions["A"].width = 80
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _text(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():  # Excel 把纯数字 SN 存成浮点
        v = int(v)
    s = str(v).strip()
    return s or None


def _date(v) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = _text(v) or ""
    m = re.fullmatch(r"(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?", s)
    if not m:
        raise ValueError("日期格式应为 2026-11-01")
    return date(int(m[1]), int(m[2]), int(m[3]))


def _price(v) -> Decimal:
    try:
        p = Decimal(str(v).replace(",", "").replace("¥", "").strip())
    except InvalidOperation:
        raise ValueError("价格必须是数字") from None
    if p < 0:
        raise ValueError("价格不能为负数")
    return p.quantize(Decimal("0.01"))


def parse(db: Session, data: bytes) -> ParseResult:
    res = ParseResult()
    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:
        res.errors.append(RowError(0, "文件", "无法读取，请上传 .xlsx 格式的 Excel 文件"))
        return res
    ws = wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = next(rows, None) or ()
    titles = [(_text(h) or "").rstrip("*") for h in header]
    col_index: dict[str, int] = {}
    for title, key, required, _ in COLUMNS:
        if title in titles:
            col_index[key] = titles.index(title)
        elif required:
            res.errors.append(RowError(1, title, "表头缺少必填列，请使用下载的模板"))
    if res.errors:
        return res

    seen_sn: dict[str, int] = {}
    seen_imei: dict[str, int] = {}
    for excel_row, values in enumerate(rows, start=2):
        if values is None or all(_text(v) is None for v in values):
            continue
        if len(res.rows) >= MAX_ROWS:
            res.errors.append(RowError(excel_row, "文件", f"超过 {MAX_ROWS} 行上限"))
            break
        item: dict = {"_row": excel_row}
        for title, key, required, _ in COLUMNS:
            raw = values[col_index[key]] if key in col_index and col_index[key] < len(values) else None
            if _text(raw) is None:
                if required:
                    res.errors.append(RowError(excel_row, title, "必填"))
                item[key] = None
                continue
            try:
                if key == "purchase_date":
                    item[key] = _date(raw)
                elif key == "purchase_price":
                    item[key] = _price(raw)
                else:
                    val = _text(raw)
                    if key in MAX_LEN and len(val) > MAX_LEN[key]:
                        raise ValueError(f"不能超过 {MAX_LEN[key]} 个字符")
                    item[key] = val
            except ValueError as e:
                res.errors.append(RowError(excel_row, title, str(e)))
        for key, seen, title in (("sn", seen_sn, "SN序列号"), ("imei", seen_imei, "IMEI")):
            v = item.get(key)
            if v:
                if v in seen:
                    res.errors.append(RowError(excel_row, title, f"与第 {seen[v]} 行重复"))
                else:
                    seen[v] = excel_row
        res.rows.append(item)

    # 与数据库中已有设备比对
    if seen_sn:
        for sn in db.scalars(select(Device.sn).where(Device.sn.in_(seen_sn))):
            res.errors.append(RowError(seen_sn[sn], "SN序列号", f"{sn} 已存在于设备档案"))
    if seen_imei:
        for imei in db.scalars(select(Device.imei).where(Device.imei.in_(seen_imei))):
            res.errors.append(RowError(seen_imei[imei], "IMEI", f"{imei} 已存在于设备档案"))
    if not res.rows and not res.errors:
        res.errors.append(RowError(0, "文件", "没有可导入的数据"))
    res.errors.sort(key=lambda e: e.row)
    return res
