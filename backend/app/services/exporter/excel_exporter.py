"""Styled Excel (.xlsx) exporter for test cases using openpyxl."""

import io
from collections import Counter
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

_HEADER_FILL = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
_HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="F8FAFC")
_BODY_FONT = Font(name="Calibri", size=10, color="0F172A")
_ZEBRA_FILL = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

_PRIORITY_FILLS = {
    "critical": PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid"),
    "high": PatternFill(start_color="FFEDD5", end_color="FFEDD5", fill_type="solid"),
    "medium": PatternFill(start_color="FEF9C3", end_color="FEF9C3", fill_type="solid"),
    "low": PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid"),
}

_STATUS_FILLS = {
    "passed": PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid"),
    "failed": PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid"),
    "blocked": PatternFill(start_color="FCE7F3", end_color="FCE7F3", fill_type="solid"),
    "ready": PatternFill(start_color="DBEAFE", end_color="DBEAFE", fill_type="solid"),
    "draft": PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid"),
    "deprecated": PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid"),
}

_THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def export_test_cases_to_excel(
    test_cases: list[dict[str, Any]],
    project_name: str = "TestPilot AI",
) -> bytes:
    """Generate a styled .xlsx workbook containing Test Cases and a Summary sheet."""
    wb = Workbook()

    # Sheet 1: Test Cases
    ws = wb.active
    ws.title = "Test Cases"
    ws.views.sheetView[0].showGridLines = True

    headers = [
        "Key / ID",
        "Title",
        "Type",
        "Priority",
        "Status",
        "Preconditions",
        "Steps",
        "Expected Result",
        "Tags",
    ]
    col_widths = [18, 36, 14, 12, 12, 28, 48, 38, 22]

    ws.append(headers)
    ws.row_dimensions[1].height = 26
    for col_idx, width in enumerate(col_widths, start=1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = _THIN_BORDER
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    for row_offset, tc in enumerate(test_cases, start=2):
        steps_raw = tc.get("steps") or []
        if isinstance(steps_raw, list):
            formatted_steps = []
            for i, step in enumerate(steps_raw, start=1):
                if isinstance(step, dict):
                    action = str(step.get("action") or "").strip()
                    details = [action] if action else []
                    data = str(step.get("data") or "").strip()
                    expected = str(step.get("expected") or "").strip()
                    if data:
                        details.append(f"Data: {data}")
                    if expected:
                        details.append(f"Expected: {expected}")
                    formatted_steps.append(f"{i}. " + "\n   ".join(details))
                else:
                    formatted_steps.append(f"{i}. {step}")
            steps_text = "\n".join(formatted_steps)
        else:
            steps_text = str(steps_raw)

        tags_raw = tc.get("tags") or []
        tags_text = ", ".join(str(t) for t in tags_raw) if isinstance(tags_raw, list) else str(tags_raw)

        priority = str(tc.get("priority") or "medium").lower()
        status = str(tc.get("status") or "draft").lower()

        row_values = [
            tc.get("case_key") or str(tc.get("id", ""))[:8],
            tc.get("title") or "",
            str(tc.get("test_type") or "functional"),
            priority,
            status,
            tc.get("preconditions") or "",
            steps_text,
            tc.get("expected_result") or "",
            tags_text,
        ]
        ws.append(row_values)

        is_even = row_offset % 2 == 0
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=row_offset, column=col_idx)
            cell.font = _BODY_FONT
            cell.border = _THIN_BORDER
            cell.alignment = Alignment(
                horizontal="center" if col_idx in {1, 3, 4, 5} else "left",
                vertical="top",
                wrap_text=True,
            )
            if col_idx == 4 and priority in _PRIORITY_FILLS:
                cell.fill = _PRIORITY_FILLS[priority]
            elif col_idx == 5 and status in _STATUS_FILLS:
                cell.fill = _STATUS_FILLS[status]
            elif is_even:
                cell.fill = _ZEBRA_FILL

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:I{max(1, len(test_cases) + 1)}"

    # Sheet 2: Summary
    summary_ws = wb.create_sheet(title="Summary")
    summary_ws.append(["Project", project_name])
    summary_ws.append(["Total Test Cases", len(test_cases)])
    summary_ws.append([])

    priority_counts = Counter(str(tc.get("priority") or "medium").lower() for tc in test_cases)
    status_counts = Counter(str(tc.get("status") or "draft").lower() for tc in test_cases)

    summary_ws.append(["Priority", "Count"])
    for p in ["critical", "high", "medium", "low"]:
        summary_ws.append([p.capitalize(), priority_counts.get(p, 0)])

    summary_ws.append([])
    summary_ws.append(["Status", "Count"])
    for s in ["draft", "ready", "passed", "failed", "blocked", "deprecated"]:
        summary_ws.append([s.capitalize(), status_counts.get(s, 0)])

    summary_ws.column_dimensions["A"].width = 24
    summary_ws.column_dimensions["B"].width = 28

    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()
