"""Google Sheet daily block layout mirrored from the existing December template.

Only the human-owned efficiency column E is writable by the human. This module
writes headers, formulas and formatting but never sets an E-row value.
"""
from __future__ import annotations

from typing import Any

HEADERS_SOURCE_ROW = 13
DATA_SOURCE_ROW = 14
NAVY = {"red": 7 / 255, "green": 55 / 255, "blue": 99 / 255}
YELLOW = {"red": 1, "green": 1, "blue": 0}
WHITE = {"red": 1, "green": 1, "blue": 1}
PALE_GREY = {"red": 243 / 255, "green": 243 / 255, "blue": 243 / 255}
PALE_RED = {"red": 234 / 255, "green": 153 / 255, "blue": 153 / 255}


def grid(sheet_id: int, first_row: int, last_row: int,
         first_col: int = 0, last_col: int = 8) -> dict[str, int]:
    """Convert inclusive 1-based spreadsheet rows to a Sheets GridRange."""
    return {"sheetId": sheet_id, "startRowIndex": first_row - 1,
            "endRowIndex": last_row, "startColumnIndex": first_col,
            "endColumnIndex": last_col}


def _copy_format(sheet_id: int, source_row: int, destination: dict,
                 paste_type: str) -> dict[str, Any]:
    return {"copyPaste": {
        "source": grid(sheet_id, source_row, source_row),
        "destination": destination, "pasteType": paste_type,
        "pasteOrientation": "NORMAL",
    }}


def _style(sheet_id: int, row: int, left: int, right: int,
           color: dict, *, font_color: dict | None = None) -> dict:
    fmt: dict[str, Any] = {
        "backgroundColor": color, "horizontalAlignment": "CENTER",
        "verticalAlignment": "MIDDLE", "textFormat": {"bold": True},
    }
    if font_color is not None:
        fmt["textFormat"]["foregroundColor"] = font_color
    return {"repeatCell": {
        "range": grid(sheet_id, row, row, left, right),
        "cell": {"userEnteredFormat": fmt},
        "fields": "userEnteredFormat(backgroundColor,horizontalAlignment,"
                  "verticalAlignment,textFormat.bold"
                  + (",textFormat.foregroundColor" if font_color else "") + ")",
    }}


def daily_formulas(first: int, count: int) -> list[dict[str, Any]]:
    rows = []
    for row in range(first, first + count):
        rows.append({"values": [
            {"userEnteredValue": {"formulaValue": f'=IF(E{row}="","",D{row}*E{row})'}},
            {"userEnteredValue": {"formulaValue": f'=IF(E{row}="","",D{row}-F{row})'}},
        ]})
    return rows


def summary_requests(sheet_id: int, header_row: int, count: int) -> list[dict]:
    first, last = header_row + 1, header_row + count
    total = last + 1
    expressions = [
        f'=IF(COUNT(E{first}:E{last})=0,"",SUM(F{first}:F{last}))',
        f'=IF(COUNT(E{first}:E{last})=0,"",SUM(G{first}:G{last}))',
    ]
    requests: list[dict] = [
        _style(sheet_id, total, 0, 5, YELLOW),
        _style(sheet_id, total, 5, 6, PALE_GREY, font_color={"blue": 1}),
        _style(sheet_id, total, 6, 7, PALE_RED),
        _style(sheet_id, total, 7, 9, NAVY, font_color=WHITE),
        {"mergeCells": {"range": grid(sheet_id, total, total, 0, 5),
                        "mergeType": "MERGE_ALL"}},
        {"mergeCells": {"range": grid(sheet_id, total, total, 7, 9),
                        "mergeType": "MERGE_ALL"}},
        {"updateCells": {"start": {"sheetId": sheet_id, "rowIndex": total - 1,
                                   "columnIndex": 0}, "rows": [
            {"values": [{"userEnteredValue": {"stringValue": "Tổng kết"}}]}],
            "fields": "userEnteredValue"}},
        {"updateCells": {"start": {"sheetId": sheet_id, "rowIndex": total - 1,
                                   "columnIndex": 5}, "rows": [
            {"values": [{"userEnteredValue": {"formulaValue": expr}}
                        for expr in expressions]}], "fields": "userEnteredValue"}},
        {"updateCells": {"start": {"sheetId": sheet_id, "rowIndex": total - 1,
                                   "columnIndex": 7}, "rows": [
            {"values": [{"userEnteredValue": {"stringValue": "Mục tiêu : > 200"}}]}],
            "fields": "userEnteredValue"}},
    ]
    return requests


def block_style_requests(sheet_id: int, header_row: int, count: int) -> list[dict]:
    first, last = header_row + 1, header_row + count
    requests = [
        _copy_format(sheet_id, HEADERS_SOURCE_ROW,
                     grid(sheet_id, header_row, header_row), "PASTE_NORMAL"),
        _copy_format(sheet_id, DATA_SOURCE_ROW,
                     grid(sheet_id, first, last), "PASTE_FORMAT"),
        {"repeatCell": {"range": grid(sheet_id, first, last, 7, 8),
                        "cell": {"userEnteredFormat": {"wrapStrategy": "CLIP"}},
                        "fields": "userEnteredFormat.wrapStrategy"}},
    ]
    return requests + summary_requests(sheet_id, header_row, count)


def legacy_repair_requests(sheet_id: int, first_old_row: int, count: int) -> list[dict]:
    """Shift only A:H by two blank rows: separator and navy header."""
    header_row = first_old_row + 1
    insertion = {"insertRange": {
        "range": grid(sheet_id, first_old_row, first_old_row + 1),
        "shiftDimension": "ROWS",
    }}
    formula_update = {"updateCells": {
        "start": {"sheetId": sheet_id, "rowIndex": header_row,
                  "columnIndex": 5},
        "rows": daily_formulas(header_row + 1, count),
        "fields": "userEnteredValue",
    }}
    return [insertion] + block_style_requests(sheet_id, header_row, count) + [formula_update]
