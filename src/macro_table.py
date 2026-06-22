"""Generate the macro definition table."""

from __future__ import annotations

from typing import Any

import drawio_writer


def generate(
    document: dict[str, Any],
    macros: list[dict[str, str]],
    config: dict[str, Any],
    debug_rows: list[dict[str, str]],
) -> None:
    table = config["macro_table"]
    base = config["style_base"]
    columns = ["name", "value", "meaning"]
    headers = {"name": "名称", "value": "値", "meaning": "意味"}
    widths = {column: float(table["col_widths"][column]) for column in columns}
    total_width = sum(widths.values())
    header_height = float(table["header_height"])
    row_height = float(table["row_height"])
    total_height = header_height * 2 + row_height * len(macros)
    x0 = float(table["x"])
    y0 = float(table["y"])
    font_size = int(base["table_font_size"])

    table_style = (
        "shape=table;startSize=0;container=1;collapsible=0;"
        f"childLayout=tableLayout;fontSize={font_size};align=left;spacingLeft=2;"
    )
    row_style = (
        "shape=tableRow;horizontal=0;startSize=0;swimlaneHead=0;swimlaneBody=0;"
        f"strokeColor=inherit;top=0;left=0;bottom=0;right=0;collapsible=0;dropTarget=0;"
        f"fillColor=none;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;"
        f"fontSize={font_size};align=left;spacingLeft=2;"
    )

    drawio_writer.add_vertex(
        document,
        "macro_table",
        "",
        table_style,
        x0,
        y0,
        total_width,
        total_height,
    )
    debug_rows.append(
        _debug_row("macro_table", "table", x0, y0, total_width, total_height, "macros", "", "")
    )

    _add_row(
        document,
        debug_rows,
        row_id="macro_title_row",
        table_id="macro_table",
        row_style=row_style,
        y=0,
        width=total_width,
        height=header_height,
    )
    title_style = _cell_style(font_size, "left") + "rowspan=1;colspan=3;"
    _add_cell(
        document,
        debug_rows,
        cell_id="macro_title",
        row_id="macro_title_row",
        style=title_style,
        value=str(table.get("title", "オブジェクト形式マクロ定義")),
        x=0,
        y=y0,
        width=total_width,
        height=header_height,
        debug_type="table_title",
        module="macros",
        alternate_bounds=(widths["name"], header_height),
    )
    _add_hidden_span_cells(
        document,
        debug_rows,
        row_id="macro_title_row",
        prefix="macro_title_hidden",
        widths=[widths["value"], widths["meaning"]],
        offsets=[widths["name"], widths["name"] + widths["value"]],
        y=y0,
        height=header_height,
        font_size=font_size,
    )

    header_y = header_height
    _add_row(
        document,
        debug_rows,
        row_id="macro_header_row",
        table_id="macro_table",
        row_style=row_style,
        y=header_y,
        width=total_width,
        height=header_height,
    )
    x = 0.0
    for column in columns:
        align = "right" if column == "value" else "left"
        _add_cell(
            document,
            debug_rows,
            cell_id=f"macro_header_{column}",
            row_id="macro_header_row",
            style=_cell_style(font_size, align),
            value=f"<b>{headers[column]}</b>",
            x=x,
            y=y0 + header_y,
            width=widths[column],
            height=header_height,
            debug_type="table_header",
            module="macros",
        )
        x += widths[column]

    for row_index, row in enumerate(macros, start=1):
        row_y = header_height * 2 + row_height * (row_index - 1)
        row_id = f"macro_row_{row_index}"
        _add_row(
            document,
            debug_rows,
            row_id=row_id,
            table_id="macro_table",
            row_style=row_style,
            y=row_y,
            width=total_width,
            height=row_height,
        )
        x = 0.0
        for column in columns:
            align = "right" if column == "value" else "left"
            _add_cell(
                document,
                debug_rows,
                cell_id=f"macro_{row_index}_{column}",
                row_id=row_id,
                style=_cell_style(font_size, align),
                value=row.get(column, ""),
                x=x,
                y=y0 + row_y,
                width=widths[column],
                height=row_height,
                debug_type="table_cell",
                module="macros",
                source_row=row.get("__source_row__", ""),
            )
            x += widths[column]


def _cell_style(font_size: int, align: str) -> str:
    spacing = "spacingLeft=0;spacingRight=4;" if align == "right" else "spacingLeft=2;"
    return (
        "shape=partialRectangle;html=1;whiteSpace=wrap;connectable=0;"
        "strokeColor=inherit;overflow=hidden;fillColor=none;top=0;left=0;bottom=0;right=0;"
        f"pointerEvents=1;fontSize={font_size};align={align};{spacing}"
    )


def _add_row(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    *,
    row_id: str,
    table_id: str,
    row_style: str,
    y: float,
    width: float,
    height: float,
) -> None:
    drawio_writer.add_vertex(document, row_id, "", row_style, 0, y, width, height, parent=table_id)
    debug_rows.append(_debug_row(row_id, "table_row", 0, y, width, height, "macros", "", ""))


def _add_cell(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    *,
    cell_id: str,
    row_id: str,
    style: str,
    value: str,
    x: float,
    y: float,
    width: float,
    height: float,
    debug_type: str,
    module: str,
    source_row: str = "",
    visible: bool | None = None,
    alternate_bounds: tuple[float, float] | None = None,
) -> None:
    drawio_writer.add_vertex(
        document,
        cell_id,
        value,
        style,
        x,
        0,
        width,
        height,
        parent=row_id,
        visible=visible,
        alternate_bounds=alternate_bounds if alternate_bounds is not None else (width, height),
    )
    debug_rows.append(_debug_row(cell_id, debug_type, x, y, width, height, module, source_row, value))


def _add_hidden_span_cells(
    document: dict[str, Any],
    debug_rows: list[dict[str, str]],
    *,
    row_id: str,
    prefix: str,
    widths: list[float],
    offsets: list[float],
    y: float,
    height: float,
    font_size: int,
) -> None:
    for index, (width, offset) in enumerate(zip(widths, offsets, strict=True), start=1):
        _add_cell(
            document,
            debug_rows,
            cell_id=f"{prefix}_{index}",
            row_id=row_id,
            style=_cell_style(font_size, "left"),
            value="",
            x=offset,
            y=y,
            width=width,
            height=height,
            debug_type="table_cell_hidden",
            module="macros",
            visible=False,
        )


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
