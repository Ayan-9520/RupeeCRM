"""Minimal PDF writer for partner statements. No paid library is required."""

from __future__ import annotations


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf(title: str, lines: list[str]) -> bytes:
    content_lines = [title, ""] + lines
    commands = ["BT", "/F1 12 Tf", "40 760 Td"]
    for index, line in enumerate(content_lines[:42]):
        safe = _escape(str(line)[:110])
        if index:
            commands.append("0 -16 Td")
        commands.append(f"({safe}) Tj")
    commands.append("ET")
    stream = "\n".join(commands)
    objects = [
        "1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n",
        "2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n",
        "3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources<< /Font<< /F1 5 0 R >> >> >>endobj\n",
        f"4 0 obj<< /Length {len(stream.encode('latin-1', errors='ignore'))} >>stream\n{stream}\nendstream\nendobj\n",
        "5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n",
    ]
    body = "%PDF-1.1\n"
    offsets = [0]
    for obj in objects:
        offsets.append(len(body.encode("latin-1", errors="ignore")))
        body += obj
    xref_at = len(body.encode("latin-1", errors="ignore"))
    xref = ["xref", f"0 {len(objects) + 1}", "0000000000 65535 f "]
    for offset in offsets[1:]:
        xref.append(f"{offset:010d} 00000 n ")
    trailer = f"trailer<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n"
    return (body + "\n".join(xref) + "\n" + trailer).encode("latin-1", errors="ignore")
