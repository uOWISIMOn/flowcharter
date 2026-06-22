"""CSV loading utilities for Flowcharter."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path


OPTIONAL_HEADERS = {
    "structs": ["struct", "role", "member_type", "member_name", "member_role"],
}


@dataclass(frozen=True)
class CsvTable:
    """A loaded CSV file with its original headers and row dictionaries."""

    path: Path
    headers: list[str]
    rows: list[dict[str, str]]


def _decode_cell(value: str | None) -> str:
    """Convert literal ``\n`` sequences from CSV into actual newlines."""

    return (value or "").replace("\\n", "\n")


def read_csv(path: Path) -> CsvTable:
    """Read one CSV file as UTF-8 with BOM tolerance."""

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = list(reader.fieldnames or [])
        rows: list[dict[str, str]] = []
        for source_row, row in enumerate(reader, start=2):
            clean = {key: _decode_cell(value) for key, value in row.items() if key is not None}
            clean["__source_row__"] = str(source_row)
            rows.append(clean)
    return CsvTable(path=path, headers=headers, rows=rows)


def load_inputs(input_dir: Path) -> dict[str, CsvTable]:
    """Load project CSV files from an input directory."""

    tables = {
        "macros": read_csv(input_dir / "macros.csv"),
        "functions": read_csv(input_dir / "functions.csv"),
        "flows": read_csv(input_dir / "flows.csv"),
    }
    for name, headers in OPTIONAL_HEADERS.items():
        path = input_dir / f"{name}.csv"
        tables[name] = read_csv(path) if path.exists() else CsvTable(path=path, headers=headers, rows=[])
    return tables
