"""
Timetable Export Service (P5): CSV, Excel (.xlsx via openpyxl), and PDF (pure-Python PDF 1.4).
"""
from __future__ import annotations

import csv
import io
from typing import List

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from backend.schemas import TimetableViewResponse

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _format_cell_row(c) -> List[str]:
    day_label = DAY_NAMES[c.day] if 0 <= c.day < len(DAY_NAMES) else f"Day {c.day}"
    periods_str = ",".join(str(p) for p in c.periods)
    fac_str = c.faculty_name or (" / ".join(c.faculty_names) if c.faculty_names else "No Faculty")
    return [
        day_label,
        periods_str,
        c.section_name,
        c.batch_id or "Whole Section",
        f"{c.subject_code} - {c.subject_name}",
        c.subject_type,
        fac_str,
        c.classroom_name,
        c.laboratory_name or "-",
    ]


class ExportService:
    @staticmethod
    def to_csv(view: TimetableViewResponse) -> bytes:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([f"Timetable: {view.entity_name} ({view.view_type})", f"Term: {view.academic_term}"])
        writer.writerow(["Day", "Periods", "Section", "Batch", "Subject", "Type", "Faculty", "Classroom", "Laboratory"])
        for c in sorted(view.cells, key=lambda x: (x.day, x.start_period, x.section_name)):
            writer.writerow(_format_cell_row(c))
        return buf.getvalue().encode("utf-8")

    @staticmethod
    def to_xlsx(view: TimetableViewResponse) -> bytes:
        wb = Workbook()
        ws = wb.active
        ws.title = "Timetable"
        ws.append([f"Timetable: {view.entity_name} ({view.view_type})", f"Term: {view.academic_term}"])
        headers = ["Day", "Periods", "Section", "Batch", "Subject", "Type", "Faculty", "Classroom", "Laboratory"]
        ws.append(headers)

        header_fill = PatternFill(start_color="312E81", end_color="312E81", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        for cell in ws[2]:
            cell.fill = header_fill
            cell.font = header_font

        for c in sorted(view.cells, key=lambda x: (x.day, x.start_period, x.section_name)):
            ws.append(_format_cell_row(c))

        for col in ws.columns:
            max_len = max((len(str(cell.value or "")) for cell in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

        out = io.BytesIO()
        wb.save(out)
        return out.getvalue()

    @staticmethod
    def to_pdf(view: TimetableViewResponse) -> bytes:
        """Generates a clean, valid PDF 1.4 document with timetable rows."""
        lines = [
            f"Timetable: {view.entity_name} ({view.view_type}) | Term: {view.academic_term}",
            "-" * 88,
            "Day | Per | Section | Batch | Subject | Faculty | Room",
            "-" * 88,
        ]
        for c in sorted(view.cells, key=lambda x: (x.day, x.start_period, x.section_name)):
            row = _format_cell_row(c)
            lines.append(f"{row[0]} | {row[1]} | {row[2]} | {row[3]} | {row[4][:24]} | {row[6][:20]} | {row[7]}")

        # Build minimal PDF 1.4 stream
        def _esc(s: str) -> str:
            return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

        text_ops = ["BT", "/F1 9 Tf", "40 760 Td", "13 TL"]
        for i, ln in enumerate(lines[:52]):
            if i == 0:
                text_ops.append(f"({_esc(ln)}) Tj")
            else:
                text_ops.append(f"T* ({_esc(ln)}) Tj")
        text_ops.append("ET")
        stream_data = "\n".join(text_ops).encode("latin-1", errors="replace")

        objects = [
            b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
            b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
            f"4 0 obj << /Length {len(stream_data)} >> stream\n".encode("ascii") + stream_data + b"\nendstream endobj\n",
            b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Courier >> endobj\n",
        ]
        pdf = bytearray(b"%PDF-1.4\n")
        offsets = []
        for obj in objects:
            offsets.append(len(pdf))
            pdf.extend(obj)
        xref_pos = len(pdf)
        pdf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
        for off in offsets:
            pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        pdf.extend(f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
        return bytes(pdf)
