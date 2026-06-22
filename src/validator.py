"""Input validation for Flowcharter."""

from __future__ import annotations

from pathlib import Path

from csv_loader import CsvTable, load_inputs


EXPECTED_HEADERS = {
    "macros": ["section", "name", "value", "meaning"],
    "functions": ["function", "title", "brief", "param", "retval", "x", "y"],
    "flows": ["id", "function", "type", "text", "condition", "return_text", "yes_label", "no_label"],
    "structs": ["struct", "role", "member_type", "member_name", "member_role"],
}

SUPPORTED_NODE_TYPES = {
    "title",
    "start",
    "process",
    "predefined_process",
    "if_check",
    "if_no_check",
    "if_yes_process",
    "if_no_process",
    "if_no_yes_process",
    "if_no_no_process",
    "if_yes_predefined_process",
    "if_no_predefined_process",
    "if_no_yes_predefined_process",
    "if_no_no_predefined_process",
    "if_return",
    "for_start",
    "for_end",
    "while_start",
    "while_end",
    "return",
    "end",
}


def _is_blank(value: str | None) -> bool:
    return not (value or "").strip()


def validate(input_dir: Path, tables: dict[str, CsvTable] | None = None) -> list[str]:
    """Return a list of validation errors. An empty list means the input is valid."""

    errors: list[str] = []
    expected_files = {
        "macros": input_dir / "macros.csv",
        "functions": input_dir / "functions.csv",
        "flows": input_dir / "flows.csv",
    }

    for name, path in expected_files.items():
        if not path.exists():
            errors.append(f"Missing CSV file: {path}")

    if errors:
        return errors

    try:
        tables = tables or load_inputs(input_dir)
    except Exception as exc:
        return [f"Failed to read CSV files: {exc}"]

    for name, expected_headers in EXPECTED_HEADERS.items():
        if name == "structs" and not tables[name].path.exists():
            continue
        actual = tables[name].headers
        if actual != expected_headers:
            errors.append(
                f"{tables[name].path} header mismatch: expected {expected_headers}, got {actual}"
            )

    function_names = {row.get("function", "").strip() for row in tables["functions"].rows}
    function_names.discard("")

    seen_flow_ids: set[str] = set()
    for row in tables["flows"].rows:
        row_no = row.get("__source_row__", "?")
        node_id = row.get("id", "").strip()
        function = row.get("function", "").strip()
        node_type = row.get("type", "").strip()

        if _is_blank(node_id):
            errors.append(f"flows.csv row {row_no}: id is required")
        elif node_id in seen_flow_ids:
            errors.append(f"flows.csv row {row_no}: duplicate id '{node_id}'")
        else:
            seen_flow_ids.add(node_id)

        if _is_blank(function):
            errors.append(f"flows.csv row {row_no}: function is required")
        elif function not in function_names:
            errors.append(f"flows.csv row {row_no}: function '{function}' does not exist in functions.csv")

        if node_type not in SUPPORTED_NODE_TYPES:
            errors.append(f"flows.csv row {row_no}: unknown type '{node_type}'")
            continue

        if node_type == "if_return":
            if _is_blank(row.get("condition")):
                errors.append(f"flows.csv row {row_no}: if_return requires condition")
            if _is_blank(row.get("return_text")):
                errors.append(f"flows.csv row {row_no}: if_return requires return_text")
        elif node_type in {"if_check", "if_no_check"}:
            if _is_blank(row.get("condition")):
                errors.append(f"flows.csv row {row_no}: {node_type} requires condition")
        elif node_type not in {"for_end", "while_end"} and _is_blank(row.get("text")):
            errors.append(f"flows.csv row {row_no}: {node_type} requires text")

    for row in tables["structs"].rows:
        row_no = row.get("__source_row__", "?")
        if _is_blank(row.get("struct")):
            errors.append(f"structs.csv row {row_no}: struct is required")
        if _is_blank(row.get("member_type")):
            errors.append(f"structs.csv row {row_no}: member_type is required")
        if _is_blank(row.get("member_name")):
            errors.append(f"structs.csv row {row_no}: member_name is required")

    return errors
