"""Generate the flowchart body."""

from __future__ import annotations

import html
from typing import Any

import drawio_writer
import html_format
import layout_engine


CALL_HINTS = (
    "pigpio_start",
    "pigpio_stop",
    "i2c_open",
    "i2c_close",
    "i2c_read",
    "i2c_read_byte_data",
    "i2c_write",
    "i2c_write_byte_data",
    "time_sleep",
    "printf",
    "select_pressure_value",
    "callback_ex",
    "set_mode",
    "set_pull_up_down",
    "gpio_write",
    "sprintf",
    "strlen",
    "fabs",
    "pow",
)

def _style_for_box(config: dict[str, Any], box: layout_engine.BoxLayout) -> str:
    base = config["style_base"]
    box_type = box.type
    if box_type == "title":
        return drawio_writer.make_style(
            config,
            "title",
            font_size=base["title_font_size"],
        )
    if box_type in {
        "process",
        "predefined_process",
        "if_yes_process",
        "if_no_process",
        "if_no_yes_process",
        "if_no_no_process",
        "if_yes_predefined_process",
        "if_no_predefined_process",
        "if_no_yes_predefined_process",
        "if_no_no_predefined_process",
    }:
        style_name = "process" if _is_predefined_box(box) else "rect"
        return drawio_writer.make_style(
            config,
            style_name,
            fill_color=base["fill_color"],
            extra=_process_text_style(box.text),
        )
    if box_type in {"if_check", "if_no_check", "if_return"}:
        return drawio_writer.make_style(config, "decision", fill_color=base["fill_color"])
    if box_type in LOOP_START_TYPES:
        return drawio_writer.make_style(config, "loop_limit", fill_color=base["fill_color"])
    if box_type in LOOP_END_TYPES:
        return drawio_writer.make_style(config, "loop_limit", fill_color=base["fill_color"], extra="rotation=-180;")
    if box_type == "connector":
        return drawio_writer.make_style(config, "connector", fill_color=base["fill_color"])
    if box_type == "return":
        return drawio_writer.make_style(
            config,
            "rect",
            fill_color=base["fill_color"],
            extra="align=center;",
        )
    if box_type in {"start", "end"}:
        return drawio_writer.make_style(config, "start_end", fill_color=base["fill_color"])
    if box_type == "edge_label":
        return drawio_writer.make_style(config, "text_label", stroke_width=base["thin_stroke_width"])
    return drawio_writer.make_style(config, "rect", fill_color=base["fill_color"])


def generate(
    document: dict[str, Any],
    flows: list[dict[str, str]],
    functions: list[dict[str, str]],
    config: dict[str, Any],
    debug_rows: list[dict[str, str]],
) -> None:
    boxes, edges = layout_engine.flowchart(flows, functions, config)
    box_type_by_id = {box.id: box.type for box in boxes}
    function_names = html_format.function_name_set(
        {row.get("function", "").strip() for row in functions}
    )

    for box in boxes:
        debug_rows.append(_debug_row(box))
        if _is_hidden_section_title(box):
            continue
        drawio_writer.add_vertex(
            document,
            box.id,
            _box_value(box, function_names),
            _style_for_box(config, box),
            box.x,
            box.y,
            box.width,
            box.height,
        )

    edge_style = drawio_writer.make_style(config, "edge")
    dashed_style = drawio_writer.make_style(
        config,
        "edge_dashed",
        stroke_width=config["style_base"]["thin_stroke_width"],
    )
    for edge in edges:
        is_free_edge = (
            not edge.source
            and not edge.target
            and edge.source_point is not None
            and edge.target_point is not None
        )
        if edge.dashed or is_free_edge:
            drawio_writer.add_free_edge(
                document,
                edge.id,
                source_point=edge.source_point or (0, 0),
                target_point=edge.target_point or (0, 0),
                value=edge.value,
                style=dashed_style if edge.dashed else edge_style,
                points=edge.points,
            )
        else:
            style = edge_style
            style += _edge_port_style(edge, box_type_by_id)
            drawio_writer.add_edge(
                document,
                edge.id,
                source=edge.source or "",
                target=edge.target or "",
                value=edge.value,
                style=style,
                points=edge.points,
            )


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


def _is_hidden_section_title(box: layout_engine.BoxLayout) -> bool:
    return box.type == "title" and box.text.strip() in layout_engine.STRUCTURAL_SECTION_TITLES


def _box_value(box: layout_engine.BoxLayout, function_names: set[str]) -> str:
    if box.type in {
        "process",
        "predefined_process",
        "if_yes_process",
        "if_no_process",
        "if_no_yes_process",
        "if_no_no_process",
        "if_yes_predefined_process",
        "if_no_predefined_process",
        "if_no_yes_predefined_process",
        "if_no_no_predefined_process",
        "return",
        "for_start",
        "for_end",
        "while_start",
        "while_end",
        "if_check",
        "if_no_check",
        "if_return",
    } and "\n" in box.text:
        return "".join(f"<div>{html_format.format_plain_text(line, function_names)}</div>" for line in box.text.splitlines())
    if box.type == "edge_label":
        return html.escape(box.text)
    return html_format.format_plain_text(box.text, function_names)


def _edge_port_style(edge: layout_engine.EdgeLayout, box_type_by_id: dict[str, str]) -> str:
    source_type = box_type_by_id.get(edge.source or "", "")
    target_type = box_type_by_id.get(edge.target or "", "")

    if edge.type == "if_yes" and source_type == "if_return":
        exit_x, exit_y = "1", "0.5"
    elif edge.type == "if_no" and source_type in {"if_check", "if_no_check"}:
        exit_x, exit_y = "1", "0.5"
    elif source_type in LOOP_END_TYPES:
        exit_x, exit_y = "0.5", "0"
    else:
        exit_x, exit_y = "0.5", "1"

    entry_x = "0.5"
    entry_y = "1" if target_type in LOOP_END_TYPES else "0"
    return (
        f"exitX={exit_x};exitY={exit_y};exitDx=0;exitDy=0;"
        f"entryX={entry_x};entryY={entry_y};entryDx=0;entryDy=0;"
    )


def _is_call_process(text: str) -> bool:
    if _is_variable_definition(text):
        return False
    return any(hint in text for hint in CALL_HINTS) and any(
        phrase in text
        for phrase in (
            "を実行",
            "で出力",
            "で文字列",
            "で改行",
            "を送信",
            "秒待機",
            "接続を終了",
            "読み込",
        )
    )


def _is_predefined_box(box: layout_engine.BoxLayout) -> bool:
    return box.type in {
        "predefined_process",
        "if_yes_predefined_process",
        "if_no_predefined_process",
        "if_no_yes_predefined_process",
        "if_no_no_predefined_process",
    } or _is_call_process(box.text)


def _is_variable_definition(text: str) -> bool:
    return "定義する" in text or "型の変数" in text or "型の配列" in text or "を格納する変数" in text


def _process_text_style(text: str) -> str:
    if _is_call_process(text) or _is_long_process(text):
        return "align=left;spacingLeft=2;"
    return ""


def _is_long_process(text: str) -> bool:
    lines = (text or "").splitlines() or [text or ""]
    return len(lines) >= 2 or any(_display_len(line) > 24 for line in lines)


def _display_len(text: str) -> float:
    return sum(1.8 if ord(char) > 127 else 1.0 for char in text)
LOOP_START_TYPES = {"for_start", "while_start"}
LOOP_END_TYPES = {"for_end", "while_end"}
