"""Generate function information boxes."""

from __future__ import annotations

import re
from typing import Any
import html

import drawio_writer
import html_format
import layout_engine
import structure_table


def generate(
    document: dict[str, Any],
    functions: list[dict[str, str]],
    flows: list[dict[str, str]],
    config: dict[str, Any],
    debug_rows: list[dict[str, str]],
) -> None:
    if not bool(config["function_box"].get("render_details", False)):
        return

    detail_style = str(config["function_box"].get("detail_style", "table")).strip().lower()
    if detail_style not in {"table", "legacy"}:
        raise ValueError(f"Unsupported function_box.detail_style: {detail_style}")

    boxes = layout_engine.function_boxes(functions, config, flows)
    if detail_style == "table":
        for row, box in zip(functions, boxes, strict=True):
            _generate_table(document, row, box, config, debug_rows)
        return

    base = config["style_base"]
    legacy_style = drawio_writer.make_style(
        config,
        "function_box",
        fill_color=base["fill_color"],
        font_size=base["table_font_size"],
        stroke_width=base["thin_stroke_width"],
    )
    for row, box in zip(functions, boxes, strict=True):
        drawio_writer.add_vertex(document, box.id, _function_html(row), legacy_style, box.x, box.y, box.width, box.height)
        debug_rows.append(_debug_row(box))


def _generate_table(
    document: dict[str, Any],
    row: dict[str, str],
    box: layout_engine.BoxLayout,
    config: dict[str, Any],
    debug_rows: list[dict[str, str]],
) -> None:
    table_config = config["function_box"]
    font_size = int(config["style_base"]["table_font_size"])
    header_height = float(table_config["header_height"])
    summary_height = float(table_config.get("detail_summary_height", header_height))
    row_height = float(table_config["row_height"])
    widths = _detail_widths(table_config, box.width)
    function_name = row.get("function", "").strip()
    title = row.get("title", function_name).strip() or function_name
    names = html_format.function_name_set({title, function_name})

    drawio_writer.add_vertex(
        document,
        box.id,
        "",
        structure_table.table_style(font_size),
        box.x,
        box.y,
        box.width,
        box.height,
    )
    debug_rows.append(_debug_row(box))

    current_y = 0.0
    _add_summary_row(
        document,
        debug_rows,
        box,
        widths,
        font_size,
        current_y,
        header_height,
        "<b>関数名</b>",
        "<b>概要</b>",
        "header",
    )
    current_y += header_height
    _add_summary_row(
        document,
        debug_rows,
        box,
        widths,
        font_size,
        current_y,
        summary_height,
        f"<b>{html.escape(title)}</b>",
        html_format.format_plain_text(row.get("brief", ""), names),
        "value",
    )
    current_y += summary_height

    parameters = _detail_records(_param_rows(row.get("param", "")), default_type="void")
    current_y = _add_detail_section(
        document,
        debug_rows,
        box,
        widths,
        font_size,
        current_y,
        row_height,
        "引数",
        "param",
        parameters,
        names,
    )
    returns = _detail_records(_retval_rows(row.get("retval", "")), default_type="void")
    _add_detail_section(
        document,
        debug_rows,
        box,
        widths,
        font_size,
        current_y,
        row_height,
        "戻り値",
        "return",
        returns,
        names,
    )


def _detail_widths(table_config: dict[str, Any], total_width: float) -> dict[str, float]:
    configured = table_config.get("detail_col_widths", {})
    defaults = {"label": 110.0, "type": 180.0, "name": 220.0, "description": 600.0}
    widths = {key: float(configured.get(key, value)) for key, value in defaults.items()}
    configured_total = sum(widths.values())
    if configured_total <= 0:
        raise ValueError("function_box.detail_col_widths must have a positive total width")
    scale = total_width / configured_total
    return {key: value * scale for key, value in widths.items()}


def _add_summary_row(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    box: layout_engine.BoxLayout,
    widths: dict[str, float],
    font_size: int,
    row_y: float,
    height: float,
    left_value: str,
    right_value: str,
    suffix: str,
) -> None:
    row_id = f"{box.id}_detail_{suffix}"
    _add_native_row(document, debug_rows, box, row_id, font_size, row_y, height)
    left_width = widths["label"] + widths["type"]
    right_x = left_width
    right_width = widths["name"] + widths["description"]
    _add_native_cell(
        document,
        debug_rows,
        box,
        f"{row_id}_left",
        row_id,
        left_value,
        0,
        row_y,
        left_width,
        height,
        font_size,
        "table_header" if suffix == "header" else "table_cell",
        colspan=2,
        alternate_bounds=(widths["label"], height),
    )
    _add_native_cell(
        document,
        debug_rows,
        box,
        f"{row_id}_left_hidden",
        row_id,
        "",
        widths["label"],
        row_y,
        widths["type"],
        height,
        font_size,
        "table_cell_hidden",
        visible=False,
    )
    _add_native_cell(
        document,
        debug_rows,
        box,
        f"{row_id}_right",
        row_id,
        right_value,
        right_x,
        row_y,
        right_width,
        height,
        font_size,
        "table_header" if suffix == "header" else "table_cell",
        colspan=2,
        alternate_bounds=(widths["name"], height),
    )
    _add_native_cell(
        document,
        debug_rows,
        box,
        f"{row_id}_right_hidden",
        row_id,
        "",
        right_x + widths["name"],
        row_y,
        widths["description"],
        height,
        font_size,
        "table_cell_hidden",
        visible=False,
    )


def _add_detail_section(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    box: layout_engine.BoxLayout,
    widths: dict[str, float],
    font_size: int,
    current_y: float,
    row_height: float,
    label: str,
    section_id: str,
    records: list[tuple[str, str, str]],
    function_names: set[str],
) -> float:
    header_id = f"{box.id}_detail_{section_id}_header"
    _add_native_row(document, debug_rows, box, header_id, font_size, current_y, row_height)
    row_span = len(records) + 1
    _add_native_cell(
        document,
        debug_rows,
        box,
        f"{header_id}_label",
        header_id,
        f"<b>{label}</b>",
        0,
        current_y,
        widths["label"],
        row_height * row_span,
        font_size,
        "table_header",
        rowspan=row_span,
        alternate_bounds=(widths["label"], row_height),
    )
    x = widths["label"]
    for value, key in (("<b>型</b>", "type"), ("<b>名称</b>", "name"), ("<b>説明</b>", "description")):
        _add_native_cell(
            document,
            debug_rows,
            box,
            f"{header_id}_{key}",
            header_id,
            value,
            x,
            current_y,
            widths[key],
            row_height,
            font_size,
            "table_header",
        )
        x += widths[key]
    current_y += row_height

    for index, (type_name, name, description) in enumerate(records, start=1):
        row_id = f"{box.id}_detail_{section_id}_{index}"
        _add_native_row(document, debug_rows, box, row_id, font_size, current_y, row_height)
        values = (
            ("", "label"),
            (html.escape(type_name), "type"),
            (html.escape(name), "name"),
            (html_format.format_plain_text(description, function_names), "description"),
        )
        x = 0.0
        for value, key in values:
            _add_native_cell(
                document,
                debug_rows,
                box,
                f"{row_id}_{key}",
                row_id,
                value,
                x,
                current_y,
                widths[key],
                row_height,
                font_size,
                "table_cell_hidden" if key == "label" else "table_cell",
                visible=False if key == "label" else None,
                source_row=box.source_row,
            )
            x += widths[key]
        current_y += row_height
    return current_y


def _add_native_row(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    box: layout_engine.BoxLayout,
    row_id: str,
    font_size: int,
    y: float,
    height: float,
) -> None:
    drawio_writer.add_vertex(
        document,
        row_id,
        "",
        structure_table.row_style(font_size),
        0,
        y,
        box.width,
        height,
        parent=box.id,
    )
    debug_rows.append(_table_debug_row(row_id, "table_row", 0, box.y + y, box.width, height, box, ""))


def _add_native_cell(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    box: layout_engine.BoxLayout,
    cell_id: str,
    row_id: str,
    value: str,
    x: float,
    y: float,
    width: float,
    height: float,
    font_size: int,
    debug_type: str,
    *,
    colspan: int = 1,
    rowspan: int = 1,
    visible: bool | None = None,
    source_row: str = "",
    alternate_bounds: tuple[float, float] | None = None,
) -> None:
    drawio_writer.add_vertex(
        document,
        cell_id,
        value,
        structure_table.cell_style(font_size, colspan=colspan, rowspan=rowspan),
        x,
        0,
        width,
        height,
        parent=row_id,
        visible=visible,
        alternate_bounds=alternate_bounds if alternate_bounds is not None else (width, height),
    )
    debug_rows.append(
        _table_debug_row(cell_id, debug_type, x, box.y + y, width, height, box, value, source_row)
    )


def _detail_records(rows: list[tuple[str, str]], default_type: str) -> list[tuple[str, str, str]]:
    source_rows = rows or [(default_type, "")]
    result: list[tuple[str, str, str]] = []
    for declaration, description in source_rows:
        type_name, name = _split_type_name(declaration)
        result.append((type_name, name, description))
    return result


def _split_type_name(declaration: str) -> tuple[str, str]:
    text = (declaration or "").strip()
    if not text:
        return "", ""
    parts = text.rsplit(maxsplit=1)
    if len(parts) == 1:
        return parts[0], ""
    type_name, name = parts
    pointer = ""
    while name.startswith("*"):
        pointer += "*"
        name = name[1:]
    if pointer:
        type_name = f"{type_name} {pointer}"
    return type_name, name


def _table_debug_row(
    cell_id: str,
    row_type: str,
    x: float,
    y: float,
    width: float,
    height: float,
    box: layout_engine.BoxLayout,
    text: str,
    source_row: str = "",
) -> dict[str, str]:
    return {
        "id": cell_id,
        "type": row_type,
        "x": str(x),
        "y": str(y),
        "width": str(width),
        "height": str(height),
        "module": "functions",
        "function": box.function,
        "source_row": source_row,
        "text": text,
    }


def _function_html(row: dict[str, str]) -> str:
    title_text = row.get("title", row.get("function", ""))
    names = html_format.function_name_set({title_text, row.get("function", "")})
    title = f"<b>{html.escape(title_text)}</b>"
    brief = html_format.format_plain_text(row.get("brief", ""), names)
    param_rows = _param_rows(row.get("param", ""))
    retval_rows = _retval_rows(row.get("retval", ""))
    return (
        f"<div>&nbsp;<span style=\"line-height: 24px;\">{title}&nbsp;&nbsp;</span></div>"
        f"<div style=\"line-height: 12px;\"><font style=\"font-size: 10px; line-height: 12px;\">&nbsp; &nbsp;{brief}</font></div>"
        "<div style=\"line-height: 10px;\"><table style=\"border-collapse: collapse; line-height: 10px;\"><tbody>"
        f"{_table_rows('引数', param_rows, names)}"
        f"{_table_rows('戻り値&nbsp;&nbsp;', retval_rows, names)}"
        "</tbody></table></div>"
    )


def _table_rows(label: str, rows: list[tuple[str, str]], function_names: set[str]) -> str:
    rows = rows or [("", "")]
    result = []
    for index, (left, right) in enumerate(rows):
        label_cell = (
            f"<td rowspan=\"{len(rows)}\" style=\"padding: 0; line-height: 10px;\"><font style=\"font-size: 10px; line-height: 10px;\"><b>{label}</b></font></td>"
            if index == 0
            else ""
        )
        result.append(
            "<tr style=\"height: 10px; line-height: 10px;\">"
            f"{label_cell}"
            f"<td style=\"padding: 0; height: 10px; line-height: 10px;\"><span style=\"font-size: 10px; line-height: 10px; font-weight: 400;\">{html.escape(left)}</span></td>"
            f"<td style=\"padding: 0; height: 10px; line-height: 10px;\"><span style=\"font-size: 10px; line-height: 10px; font-weight: 400;\">{html_format.format_plain_text(right, function_names)}</span></td>"
            "</tr>"
        )
    return "".join(result)


def _param_rows(param: str) -> list[tuple[str, str]]:
    text = (param or "").strip()
    if not text:
        return []
    if text == "void":
        return [("void", "")]

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) == 1 and "\t" not in lines[0] and "," in lines[0]:
        lines = [part.strip() for part in lines[0].split(",") if part.strip()]

    rows: list[tuple[str, str]] = []
    for line in lines:
        if "\t" in line:
            left, right = line.split("\t", 1)
        else:
            left, right = line, ""
        rows.append((left.strip(), right.strip()))
    return rows


def _retval_rows(retval: str) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for line in (retval or "").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(maxsplit=2)
        if len(parts) >= 3 and re.match(r"^[A-Za-z_]\w*$", parts[0]):
            rows.append((f"{parts[0]} {parts[1]}", parts[2]))
        else:
            rows.append((line, ""))
    return rows


def _debug_row(box: layout_engine.BoxLayout) -> dict[str, str]:
    return {
        "id": box.id,
        "type": box.type,
        "x": str(box.x),
        "y": str(box.y),
        "width": str(box.width),
        "height": str(box.height),
        "module": box.module,
        "function": box.function,
        "source_row": box.source_row,
        "text": box.text,
    }
