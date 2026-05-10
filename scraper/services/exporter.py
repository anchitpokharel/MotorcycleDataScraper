from __future__ import annotations

from pathlib import Path
from typing import Any

from .motorcycle_schema import (
    EXCEL_COLUMNS,
    PICK_LISTS,
    VALIDATION_BY_KEY,
    normalize_motorcycle_record,
    workbook_row,
)


def export_motorcycles_to_excel(records: list[dict[str, Any]], destination: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter, quote_sheetname
    from openpyxl.worksheet.datavalidation import DataValidation

    destination.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "Motorcycles_US"

    _write_headers(ws)
    rows = _prepared_rows(records)
    _write_data_rows(ws, rows)
    _merge_group_headers(ws)
    _merge_manufacturer_numbers(ws, rows, Alignment)
    _style_main_sheet(ws, FormulaRule, Alignment, Border, Font, PatternFill, Side, get_column_letter)

    pick_ws = wb.create_sheet("Pick Lists")
    validation_ranges = _write_pick_lists(pick_ws, quote_sheetname)
    _add_validations(ws, validation_ranges, DataValidation)

    wb.create_sheet("Sheet3")
    wb.save(destination)
    return destination


def _write_headers(ws) -> None:
    for index, column in enumerate(EXCEL_COLUMNS, start=1):
        ws.cell(row=1, column=index, value=column.group)
        ws.cell(row=2, column=index, value=column.label)
        ws.cell(row=3, column=index, value=column.note)


def _prepared_rows(records: list[dict[str, Any]]) -> list[dict[str, str]]:
    rows = [
        workbook_row(
            normalize_motorcycle_record(
                record,
                fallback_source=str(record.get("source") or record.get("model_url") or ""),
            )
        )
        for record in records
    ]
    rows.sort(
        key=lambda row: (
            row.get("manufacturer", "").lower(),
            row.get("model", "").lower(),
            row.get("year", ""),
        )
    )

    manufacturer_numbers: dict[str, int] = {}
    next_number = 1
    for row in rows:
        manufacturer = row.get("manufacturer", "").strip()
        if not manufacturer:
            row["row_number"] = ""
            continue
        key = manufacturer.lower()
        if key not in manufacturer_numbers:
            manufacturer_numbers[key] = next_number
            next_number += 1
            row["row_number"] = str(manufacturer_numbers[key])
        else:
            row["row_number"] = ""
    return rows


def _write_data_rows(ws, rows: list[dict[str, str]]) -> None:
    for row_index, record in enumerate(rows, start=4):
        for col_index, column in enumerate(EXCEL_COLUMNS, start=1):
            cell = ws.cell(row=row_index, column=col_index, value=record.get(column.key, ""))
            if column.key in {"manufacturer_url", "model_url", "picture_url"} and cell.value:
                cell.hyperlink = cell.value
                cell.style = "Hyperlink"


def _merge_group_headers(ws) -> None:
    starts = [
        (index, column.group)
        for index, column in enumerate(EXCEL_COLUMNS, start=1)
        if column.group
    ]
    for position, (start_col, group) in enumerate(starts):
        end_col = starts[position + 1][0] - 1 if position + 1 < len(starts) else len(EXCEL_COLUMNS)
        ws.cell(row=1, column=start_col, value=group)
        if end_col > start_col:
            ws.merge_cells(start_row=1, start_column=start_col, end_row=1, end_column=end_col)


def _merge_manufacturer_numbers(ws, rows: list[dict[str, str]], Alignment) -> None:
    if not rows:
        return

    start_row = 4
    current = rows[0].get("manufacturer", "").lower()
    for offset, row in enumerate(rows + [{"manufacturer": None}], start=4):
        manufacturer = (row.get("manufacturer") or "").lower() if row.get("manufacturer") is not None else None
        if manufacturer == current:
            continue
        end_row = offset - 1
        if current and end_row > start_row:
            ws.merge_cells(start_row=start_row, start_column=1, end_row=end_row, end_column=1)
            ws.cell(row=start_row, column=1).alignment = Alignment(horizontal="center", vertical="center")
        current = manufacturer
        start_row = offset


def _style_main_sheet(ws, FormulaRule, Alignment, Border, Font, PatternFill, Side, get_column_letter) -> None:
    max_col = len(EXCEL_COLUMNS)
    max_row = max(ws.max_row, 4)
    thin = Side(style="thin", color="D9D2C7")
    header_border = Border(left=thin, right=thin, top=thin, bottom=thin)
    group_fill = PatternFill("solid", fgColor="1F4E5F")
    header_fill = PatternFill("solid", fgColor="EDE7DA")
    note_fill = PatternFill("solid", fgColor="F7F2E8")

    for row in range(1, max_row + 1):
        for col in range(1, max_col + 1):
            cell = ws.cell(row=row, column=col)
            cell.border = header_border
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    for col in range(1, max_col + 1):
        group_cell = ws.cell(row=1, column=col)
        group_cell.font = Font(bold=True, color="FFFFFF")
        group_cell.fill = group_fill
        group_cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        header_cell = ws.cell(row=2, column=col)
        header_cell.font = Font(bold=True, color="1D231F")
        header_cell.fill = header_fill
        header_cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        note_cell = ws.cell(row=3, column=col)
        note_cell.font = Font(italic=True, color="5B625D", size=9)
        note_cell.fill = note_fill
        note_cell.alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)

    widths = {
        "A": 8,
        "B": 22,
        "C": 28,
        "D": 10,
        "E": 28,
        "F": 34,
        "G": 30,
        "H": 14,
        "I": 20,
    }
    for col in range(1, max_col + 1):
        letter = get_column_letter(col)
        ws.column_dimensions[letter].width = widths.get(letter, 16)

    ws.row_dimensions[1].height = 24
    ws.row_dimensions[2].height = 46
    ws.row_dimensions[3].height = 76
    ws.freeze_panes = "B4"
    ws.auto_filter.ref = f"A2:{get_column_letter(max_col)}{max_row}"

    for row in range(4, max_row + 1):
        ws.row_dimensions[row].height = 24

    empty_formula = "LEN(TRIM(B4&E4))=0"
    ws.conditional_formatting.add(
        f"A4:{get_column_letter(max_col)}{max_row}",
        FormulaRule(formula=[empty_formula], fill=PatternFill("solid", fgColor="FFF7E8")),
    )


def _write_pick_lists(ws, quote_sheetname) -> dict[str, str]:
    ws.title = "Pick Lists"
    validation_ranges: dict[str, str] = {}
    for col_index, (name, values) in enumerate(PICK_LISTS.items(), start=1):
        ws.cell(row=1, column=col_index, value=name)
        for row_index, value in enumerate(values, start=2):
            ws.cell(row=row_index, column=col_index, value=value)
        letter = ws.cell(row=1, column=col_index).column_letter
        ws.column_dimensions[letter].width = max(14, min(34, max(len(str(v)) for v in [name, *values]) + 2))
        validation_ranges[name] = f"{quote_sheetname(ws.title)}!${letter}$2:${letter}${len(values) + 1}"
    return validation_ranges


def _add_validations(ws, validation_ranges: dict[str, str], DataValidation) -> None:
    max_data_row = max(ws.max_row + 250, 1000)
    for col_index, column in enumerate(EXCEL_COLUMNS, start=1):
        list_name = VALIDATION_BY_KEY.get(column.key)
        if not list_name:
            continue
        formula_range = validation_ranges.get(list_name)
        if not formula_range:
            continue
        validation = DataValidation(type="list", formula1=formula_range, allow_blank=True)
        validation.error = "Choose a value from the Pick Lists sheet."
        validation.errorTitle = "Invalid Entry"
        validation.prompt = "Select a standardized value, or leave blank if unknown."
        validation.promptTitle = column.label.replace("\n", " ")
        ws.add_data_validation(validation)
        validation.add(f"{ws.cell(row=4, column=col_index).coordinate}:{ws.cell(row=max_data_row, column=col_index).coordinate}")
