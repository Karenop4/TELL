"""Formula-injection-safe CSV export helpers."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Sequence

_FORMULA_PREFIXES: tuple[str, ...] = ("=", "+", "-", "@", "\t", "\r")


def neutralize_csv_cell(value: object) -> str:
    """Neutralize spreadsheet formula-injection triggers on string cells."""
    text = str(value)
    if text and text[0] in _FORMULA_PREFIXES:
        return f"'{text}"
    return text


def render_safe_csv(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    """Render a RFC-4180 CSV string with every cell neutralized against formula injection."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([neutralize_csv_cell(h) for h in headers])
    for row in rows:
        writer.writerow([neutralize_csv_cell(cell) for cell in row])
    return buf.getvalue()
