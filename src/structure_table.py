"""Generate structure definition tables."""

from __future__ import annotations

from collections import OrderedDict
from typing import Any

import drawio_writer


def generate(
    document: dict[str, Any],
    structs: list[dict[str, str]],
    config: dict[str, Any],
    debug_rows: list[dict[str, str]],
) -> None:
    if not structs:
        return

    table_config = config["structure_table"]
    base = config["style_base"]
    font_size = int(base["table_font_size"])
    widths = {key: float(value) for key, value in table_config["col_widths"].items()}
    total_width = sum(widths.values())
    header_height = float(table_config["header_height"])
    row_height = float(table_config["row_height"])
    x0 = float(table_config["x"])
    y0 = float(table_config["y"])
    vertical_gap = float(table_config.get("vertical_gap", table_config.get("horizontal_gap", 35)))

    groups: OrderedDict[str, list[dict[str, str]]] = OrderedDict()
    for row in structs:
        struct_name = row.get("struct", "").strip()
        if struct_name:
            groups.setdefault(struct_name, []).append(row)

    current_table_y = y0
    for struct_index, (struct_name, rows) in enumerate(groups.items(), start=1):
        x = x0
        table_id = f"structure_table_{struct_index}"
        total_height = header_height * 2 + row_height * (len(rows) + 1)

        drawio_writer.add_vertex(
            document,
            table_id,
            "",
            _table_style(font_size),
            x,
            current_table_y,
            total_width,
            total_height,
        )
        debug_rows.append(_debug_row(table_id, "table", x, current_table_y, total_width, total_height, "structures", "", ""))

        current_y = 0.0
        _add_struct_header(document, debug_rows, table_id, font_size, widths, total_width, x, current_table_y + current_y, header_height)
        current_y += header_height

        role = rows[0].get("role", "").strip()
        _add_struct_row(
            document,
            debug_rows,
            table_id,
            struct_index,
            struct_name,
            role,
            font_size,
            widths,
            total_width,
            x,
            current_table_y + current_y,
            header_height,
        )
        current_y += header_height

        _add_member_header(
            document,
            debug_rows,
            table_id,
            struct_index,
            len(rows),
            font_size,
            widths,
            total_width,
            x,
            current_y,
            current_table_y + current_y,
            row_height,
        )
        current_y += row_height

        for member_index, row in enumerate(rows, start=1):
            _add_member_row(
                document,
                debug_rows,
                table_id,
                struct_index,
                member_index,
                row,
                font_size,
                widths,
                total_width,
                x,
                current_y,
                current_table_y + current_y,
                row_height,
            )
            current_y += row_height

        current_table_y += total_height + vertical_gap


def _table_style(font_size: int) -> str:
    return (
        "shape=table;startSize=0;container=1;collapsible=0;"
        f"childLayout=tableLayout;fontSize={font_size};align=left;spacingLeft=2;"
    )


def _row_style(font_size: int) -> str:
    return (
        "shape=tableRow;horizontal=0;startSize=0;swimlaneHead=0;swimlaneBody=0;"
        "strokeColor=inherit;top=0;left=0;bottom=0;right=0;collapsible=0;dropTarget=0;"
        "fillColor=none;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;"
        f"fontSize={font_size};align=left;spacingLeft=2;"
    )


def _cell_style(
    font_size: int,
    align: str = "left",
    *,
    bold_border: bool = False,
    colspan: int = 1,
    rowspan: int = 1,
) -> str:
    extra = "strokeWidth=2;" if bold_border else ""
    span = ""
    if colspan > 1:
        span += f"colspan={colspan};"
    if rowspan > 1:
        span += f"rowspan={rowspan};"
    return (
        "shape=partialRectangle;html=1;whiteSpace=wrap;connectable=0;"
        "strokeColor=inherit;overflow=hidden;fillColor=none;top=0;left=0;bottom=0;right=0;"
        f"pointerEvents=1;fontSize={font_size};align={align};spacingLeft=2;{span}{extra}"
    )


def table_style(font_size: int) -> str:
    """Return the shared native draw.io table container style."""

    return _table_style(font_size)


def row_style(font_size: int) -> str:
    """Return the shared native draw.io table row style."""

    return _row_style(font_size)


def cell_style(
    font_size: int,
    align: str = "left",
    *,
    bold_border: bool = False,
    colspan: int = 1,
    rowspan: int = 1,
) -> str:
    """Return the shared native draw.io table cell style."""

    return _cell_style(
        font_size,
        align,
        bold_border=bold_border,
        colspan=colspan,
        rowspan=rowspan,
    )


def _add_struct_header(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    table_id: str,
    font_size: int,
    widths: dict[str, float],
    total_width: float,
    table_x: float,
    y: float,
    height: float,
) -> None:
    row_id = f"{table_id}_struct_header"
    _add_row(document, debug_rows, row_id, table_id, font_size, 0, total_width, height)
    first_width = widths["label"] + widths["type"]
    second_x = first_width
    second_width = widths["name"] + widths["role"]
    _add_cell(
        document,
        debug_rows,
        f"{row_id}_name",
        row_id,
        "<b>構造体名</b>",
        0,
        y,
        first_width,
        height,
        font_size,
        "table_header",
        colspan=2,
        alternate_bounds=(widths["label"], height),
    )
    _add_cell(document, debug_rows, f"{row_id}_name_hidden", row_id, "", widths["label"], y, widths["type"], height, font_size, "table_cell_hidden", visible=False)
    _add_cell(
        document,
        debug_rows,
        f"{row_id}_role",
        row_id,
        "<b>役割</b>",
        second_x,
        y,
        second_width,
        height,
        font_size,
        "table_header",
        colspan=2,
        alternate_bounds=(widths["name"], height),
    )
    _add_cell(document, debug_rows, f"{row_id}_role_hidden", row_id, "", second_x + widths["name"], y, widths["role"], height, font_size, "table_cell_hidden", visible=False)


def _add_struct_row(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    table_id: str,
    struct_index: int,
    struct_name: str,
    role: str,
    font_size: int,
    widths: dict[str, float],
    total_width: float,
    table_x: float,
    y: float,
    height: float,
) -> None:
    row_id = f"{table_id}_struct_{struct_index}"
    _add_row(document, debug_rows, row_id, table_id, font_size, height, total_width, height)
    first_width = widths["label"] + widths["type"]
    second_x = first_width
    second_width = widths["name"] + widths["role"]
    _add_cell(
        document,
        debug_rows,
        f"{row_id}_name",
        row_id,
        struct_name,
        0,
        y,
        first_width,
        height,
        font_size,
        "table_cell",
        colspan=2,
        alternate_bounds=(widths["label"], height),
    )
    _add_cell(document, debug_rows, f"{row_id}_name_hidden", row_id, "", widths["label"], y, widths["type"], height, font_size, "table_cell_hidden", visible=False)
    _add_cell(
        document,
        debug_rows,
        f"{row_id}_role",
        row_id,
        role,
        second_x,
        y,
        second_width,
        height,
        font_size,
        "table_cell",
        colspan=2,
        alternate_bounds=(widths["name"], height),
    )
    _add_cell(document, debug_rows, f"{row_id}_role_hidden", row_id, "", second_x + widths["name"], y, widths["role"], height, font_size, "table_cell_hidden", visible=False)


def _add_member_header(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    table_id: str,
    struct_index: int,
    member_count: int,
    font_size: int,
    widths: dict[str, float],
    total_width: float,
    table_x: float,
    row_y: float,
    y: float,
    height: float,
) -> None:
    row_id = f"{table_id}_member_header_{struct_index}"
    _add_row(document, debug_rows, row_id, table_id, font_size, row_y, total_width, height)
    row_span = member_count + 1
    merged_height = height * row_span
    _add_cell(
        document,
        debug_rows,
        f"{row_id}_label",
        row_id,
        "<b>メンバ変数</b>",
        0,
        y,
        widths["label"],
        merged_height,
        font_size,
        "table_header",
        rowspan=row_span,
        alternate_bounds=(widths["label"], height),
    )
    x = widths["label"]
    for value, key in [("<b>型</b>", "type"), ("<b>名称</b>", "name"), ("<b>役割</b>", "role")]:
        _add_cell(document, debug_rows, f"{row_id}_{key}", row_id, value, x, y, widths[key], height, font_size, "table_header")
        x += widths[key]


def _add_member_row(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    table_id: str,
    struct_index: int,
    member_index: int,
    row: dict[str, str],
    font_size: int,
    widths: dict[str, float],
    total_width: float,
    table_x: float,
    row_y: float,
    y: float,
    height: float,
) -> None:
    row_id = f"{table_id}_member_{struct_index}_{member_index}"
    _add_row(document, debug_rows, row_id, table_id, font_size, row_y, total_width, height)
    values = [
        ("", "label"),
        (row.get("member_type", ""), "type"),
        (row.get("member_name", ""), "name"),
        (row.get("member_role", ""), "role"),
    ]
    x = 0.0
    for value, key in values:
        _add_cell(
            document,
            debug_rows,
            f"{row_id}_{key}",
            row_id,
            value,
            x,
            y,
            widths[key],
            height,
            font_size,
            "table_cell",
            visible=False if key == "label" else None,
            source_row=row.get("__source_row__", ""),
        )
        x += widths[key]


def _add_row(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    row_id: str,
    table_id: str,
    font_size: int,
    y: float,
    width: float,
    height: float,
) -> None:
    drawio_writer.add_vertex(document, row_id, "", _row_style(font_size), 0, y, width, height, parent=table_id)
    debug_rows.append(_debug_row(row_id, "table_row", 0, y, width, height, "structures", "", ""))


def _add_cell(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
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
    visible: bool | None = None,
    source_row: str = "",
    rowspan: int = 1,
    alternate_bounds: tuple[float, float] | None = None,
) -> None:
    drawio_writer.add_vertex(
        document,
        cell_id,
        value,
        _cell_style(font_size, colspan=colspan, rowspan=rowspan),
        x,
        0,
        width,
        height,
        parent=row_id,
        visible=visible,
        alternate_bounds=alternate_bounds if alternate_bounds is not None else (width, height),
    )
    debug_rows.append(_debug_row(cell_id, debug_type, x, y, width, height, "structures", source_row, value))


def _debug_row(
    cell_id: str,
    row_type: str,
    x: float,
    y: float,
    width: float,
    height: float,
    module: str,
    source_row: str,
    text: str,
) -> dict[str, str]:
    return {
        "id": cell_id,
        "type": row_type,
        "x": str(x),
        "y": str(y),
        "width": str(width),
        "height": str(height),
        "module": module,
        "function": "",
        "source_row": source_row,
        "text": text,
    }
