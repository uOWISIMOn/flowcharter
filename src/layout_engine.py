"""Coordinate calculation for Flowcharter."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any


BRANCH_NODE_TYPES = {
    "if_yes_process",
    "if_no_process",
    "if_no_check",
    "if_no_yes_process",
    "if_no_no_process",
    "if_yes_predefined_process",
    "if_no_predefined_process",
    "if_no_yes_predefined_process",
    "if_no_no_predefined_process",
}
NESTED_NO_BRANCH_TYPES = {
    "if_no_yes_process",
    "if_no_no_process",
    "if_no_yes_predefined_process",
    "if_no_no_predefined_process",
}
IF_NODE_TYPES = {"if_check", "if_no_check", "if_return"}
LOOP_START_TYPES = {"for_start", "while_start"}
LOOP_END_TYPES = {"for_end", "while_end"}
STRUCTURAL_SECTION_TITLES = {"宣言", "初期化", "主要操作", "終了操作"}


@dataclass(frozen=True)
class BoxLayout:
    id: str
    type: str
    x: float
    y: float
    width: float
    height: float
    text: str = ""
    module: str = ""
    function: str = ""
    source_row: str = ""


@dataclass(frozen=True)
class EdgeLayout:
    id: str
    type: str
    source: str | None = None
    target: str | None = None
    value: str = ""
    dashed: bool = False
    points: list[tuple[float, float]] | None = None
    source_point: tuple[float, float] | None = None
    target_point: tuple[float, float] | None = None


def _number(value: str, fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def _is_structural_section_marker(row: dict[str, str]) -> bool:
    return (
        row.get("type", "").strip() == "title"
        and row.get("text", "").strip() in STRUCTURAL_SECTION_TITLES
    )


def macro_table(macros: list[dict[str, str]], config: dict[str, Any]) -> list[BoxLayout]:
    table = config["macro_table"]
    widths = table["col_widths"]
    columns = ["name", "value", "meaning"]
    headers = {
        "name": "名称",
        "value": "値",
        "meaning": "意味",
    }
    x0 = float(table["x"])
    y = float(table["y"])
    layouts: list[BoxLayout] = []
    total_width = sum(float(widths[column]) for column in columns)

    layouts.append(
        BoxLayout(
            id="macro_title",
            type="table_title",
            x=x0,
            y=y,
            width=total_width,
            height=float(table["header_height"]),
            text=str(table.get("title", "オブジェクト形式マクロ定義")),
            module="macros",
        )
    )
    y += float(table["header_height"])

    x = x0
    for column in columns:
        width = float(widths[column])
        layouts.append(
            BoxLayout(
                id=f"macro_header_{column}",
                type="table_header",
                x=x,
                y=y,
                width=width,
                height=float(table["header_height"]),
                text=f"<b>{headers[column]}</b>",
                module="macros",
            )
        )
        x += width

    y += float(table["header_height"])
    for row_index, row in enumerate(macros, start=1):
        x = x0
        for column in columns:
            width = float(widths[column])
            layouts.append(
                BoxLayout(
                    id=f"macro_{row_index}_{column}",
                    type="table_cell",
                    x=x,
                    y=y,
                    width=width,
                    height=float(table["row_height"]),
                    text=row.get(column, ""),
                    module="macros",
                    source_row=row.get("__source_row__", ""),
                )
            )
            x += width
        y += float(table["row_height"])

    return layouts


def function_boxes(
    functions: list[dict[str, str]],
    config: dict[str, Any],
    flows: list[dict[str, str]] | None = None,
) -> list[BoxLayout]:
    box = config["function_box"]
    layouts: list[BoxLayout] = []
    fallback_x = float(box["default_x"])
    fallback_y = float(box["default_y"])
    default_height = float(box.get("min_height", box["header_height"] + box["row_height"] * 4))
    function_layouts = _function_layouts(functions, flows or [], config)

    for row in functions:
        function = row.get("function", "").strip()
        layout = function_layouts.get(function, {})
        x = float(layout.get("box_x", fallback_x))
        y = float(layout.get("box_y", fallback_y))
        width = float(layout.get("width", float(box.get("min_width", box["width"]))))
        height = max(default_height, float(layout.get("height", default_height)))
        text = (
            f"{row.get('title', function)}\n"
            f"概要: {row.get('brief', '')}\n"
            f"引数: {row.get('param', '')}\n"
            f"戻り値: {row.get('retval', '')}"
        )
        layouts.append(
            BoxLayout(
                id=f"function_{function}",
                type="function_box",
                x=x,
                y=y,
                width=width,
                height=height,
                text=text,
                module="functions",
                function=function,
                source_row=row.get("__source_row__", ""),
            )
        )

    return layouts


def _function_layouts(
    functions: list[dict[str, str]],
    flows: list[dict[str, str]],
    config: dict[str, Any],
) -> dict[str, dict[str, float]]:
    box = config["function_box"]
    flow_config = config["flowchart"]
    default_x = float(box["default_x"])
    default_y = float(box["default_y"])
    fallback_width = float(box["width"])
    default_width = float(box.get("min_width", fallback_width))
    fallback_height = float(box.get("height", box["header_height"] + box["row_height"] * 4))
    default_height = float(box.get("min_height", box["header_height"] + box["row_height"] * 4))
    horizontal_gap = float(box.get("horizontal_gap", flow_config.get("function_horizontal_gap", 180)))
    center_offset = float(flow_config["center_x"]) - default_x
    auto_place = bool(box.get("auto_place", True))
    cursor_x = default_x
    layouts: dict[str, dict[str, float]] = {}
    main_height = main_reference_height(functions, flows, config)

    for index, row in enumerate(functions):
        function = row.get("function", "").strip()
        if not function:
            continue
        box_x = cursor_x if auto_place else _number(row.get("x", ""), default_x)
        box_y = _number(row.get("y", ""), default_y + index * (fallback_height + float(box["vertical_gap"])))
        flow_center_x = box_x + center_offset
        flow_start_y = _flow_start_y_for_function(row, config, box_y)
        function_rows = [flow for flow in flows if flow.get("function", "").strip() == function]
        column_height_limit = None
        if function != "main" and main_height is not None:
            column_height_limit = max(
                0.0,
                main_height
                - (flow_start_y - box_y)
                - float(box.get("flow_bottom_padding", 120)),
            )
        width = max(
            default_width,
            _flow_width_for_function(
                function,
                function_rows,
                config,
                box_x,
                flow_center_x,
                flow_start_y,
                column_height_limit,
            ),
        )
        height = max(
            default_height,
            _function_info_height(row, config) + float(box.get("flow_top_gap", 40)),
            _flow_height_for_function(
                function,
                function_rows,
                config,
                flow_center_x,
                flow_start_y,
                box_y,
                column_height_limit,
            ),
        )
        layouts[function] = {
            "box_x": box_x,
            "box_y": box_y,
            "width": width,
            "height": height,
            "flow_center_x": flow_center_x,
            "flow_start_y": flow_start_y,
            "column_height_limit": column_height_limit or 0.0,
        }
        if auto_place:
            cursor_x = box_x + width + horizontal_gap

    return layouts


def main_reference_height(
    functions: list[dict[str, str]],
    flows: list[dict[str, str]],
    config: dict[str, Any],
) -> float | None:
    """Calculate the main box height before limiting other functions."""

    box = config["function_box"]
    if not bool(box.get("limit_column_height_to_main", True)):
        return None
    resolved_height = float(box.get("resolved_main_height", 0) or 0)
    if resolved_height > 0:
        return resolved_height
    main_index = next(
        (index for index, row in enumerate(functions) if row.get("function", "").strip() == "main"),
        None,
    )
    if main_index is None:
        return None

    row = functions[main_index]
    default_x = float(box["default_x"])
    default_y = float(box["default_y"])
    fallback_height = float(box.get("height", box["header_height"] + box["row_height"] * 4))
    default_height = float(box.get("min_height", box["header_height"] + box["row_height"] * 4))
    box_y = _number(
        row.get("y", ""),
        default_y + main_index * (fallback_height + float(box["vertical_gap"])),
    )
    flow_center_x = float(config["flowchart"]["center_x"])
    flow_start_y = _flow_start_y_for_function(row, config, box_y)
    main_rows = [flow for flow in flows if flow.get("function", "").strip() == "main"]
    return max(
        default_height,
        _function_info_height(row, config) + float(box.get("flow_top_gap", 40)),
        _flow_height_for_function(
            "main",
            main_rows,
            config,
            flow_center_x,
            flow_start_y,
            box_y,
        ),
    )


def _flow_start_y_for_function(row: dict[str, str], config: dict[str, Any], box_y: float) -> float:
    box = config["function_box"]
    minimum_offset = float(config["flowchart"]["start_y"]) - float(box["default_y"])
    info_height = _function_info_height(row, config)
    return box_y + max(minimum_offset, info_height + float(box.get("flow_top_gap", 40)))


def _function_info_height(row: dict[str, str], config: dict[str, Any]) -> float:
    box = config["function_box"]
    if not bool(box.get("render_details", False)):
        return 0.0
    if str(box.get("detail_style", "table")).strip().lower() == "table":
        header_height = float(box["header_height"])
        summary_height = float(box.get("detail_summary_height", header_height))
        row_height = float(box["row_height"])
        param_rows = _field_line_count(row.get("param", ""))
        retval_rows = _field_line_count(row.get("retval", ""))
        return header_height + summary_height + row_height * (2 + param_rows + retval_rows)

    line_height = float(box.get("info_line_height", 20))
    base = float(box.get("info_top_padding", 54))
    brief_lines = _wrapped_line_count(row.get("brief", ""), 90)
    param_lines = _field_line_count(row.get("param", ""))
    retval_lines = _field_line_count(row.get("retval", ""))
    return base + (brief_lines + param_lines + retval_lines) * line_height


def _field_line_count(text: str) -> int:
    lines = [line for line in (text or "").splitlines() if line.strip()]
    return max(1, len(lines))


def _wrapped_line_count(text: str, max_display_len: float) -> int:
    if not (text or "").strip():
        return 1
    total = _display_len(text)
    return max(1, int((total + max_display_len - 1) // max_display_len))


def _flow_height_for_function(
    function: str,
    rows: list[dict[str, str]],
    config: dict[str, Any],
    flow_center_x: float,
    flow_start_y: float,
    box_y: float,
    column_height_limit: float | None = None,
) -> float:
    if not rows:
        return 0
    _, _, _, bottom = _flow_bounds_for_function(
        function,
        rows,
        config,
        flow_center_x,
        flow_start_y,
        column_height_limit,
    )
    return bottom - box_y + float(config["function_box"].get("flow_bottom_padding", 120))


def _flow_width_for_function(
    function: str,
    rows: list[dict[str, str]],
    config: dict[str, Any],
    box_x: float,
    flow_center_x: float,
    flow_start_y: float,
    column_height_limit: float | None = None,
) -> float:
    if not rows:
        return 0
    _, _, right, _ = _flow_bounds_for_function(
        function,
        rows,
        config,
        flow_center_x,
        flow_start_y,
        column_height_limit,
    )
    right += float(config["function_box"].get("flow_right_padding", 120))
    return max(0, right - box_x)


def _flow_bounds_for_function(
    function: str,
    rows: list[dict[str, str]],
    config: dict[str, Any],
    center_x: float,
    start_y: float,
    column_height_limit: float | None = None,
) -> tuple[float, float, float, float]:
    flow_config = config["flowchart"]
    boxes: list[BoxLayout] = []
    box_by_id: dict[str, BoxLayout] = {}
    segments = _column_segments(rows, config, column_height_limit)
    column_offsets = _column_offsets(segments)
    connector_width, connector_height = _node_size("connector", config)
    connector_gap = float(flow_config.get("connector_gap", flow_config["vertical_gap"]))
    column_gap = float(flow_config.get("column_gap", 0))

    for column_index, segment in enumerate(segments):
        column_center_x = center_x + column_offsets[column_index] * column_gap
        y = start_y

        if column_index > 0:
            connector_box = BoxLayout(
                id=f"{function}_connector_{column_index}_in",
                type="connector",
                x=column_center_x - connector_width / 2,
                y=y,
                width=connector_width,
                height=connector_height,
                text=str(column_index),
                module="flowchart",
                function=function,
            )
            boxes.append(connector_box)
            box_by_id[connector_box.id] = connector_box
            y += connector_height + connector_gap

        row_index = 0
        while row_index < len(segment):
            row = segment[row_index]
            node_type = row.get("type", "").strip()
            if node_type in BRANCH_NODE_TYPES:
                row_index += 1
                continue

            width, height = _node_size_for_row(row, config)
            node_id = row.get("id", "").strip()
            box = BoxLayout(
                id=node_id,
                type=node_type,
                x=column_center_x - width / 2,
                y=y,
                width=width,
                height=height,
                text=_flow_node_text(row),
                module="flowchart",
                function=function,
                source_row=row.get("__source_row__", ""),
            )
            boxes.append(box)
            box_by_id[node_id] = box

            if node_type == "if_return":
                return_boxes, stack_bottom = _return_stack_layout(node_id, row, column_center_x, y, height, config)
                for return_box in return_boxes:
                    boxes.append(return_box)
                    box_by_id[return_box.id] = return_box
                y = max(y + height, stack_bottom) + float(flow_config["vertical_gap"]) + float(flow_config.get("return_back_gap", 0))
            elif node_type == "if_check":
                yes_rows, no_rows, next_index = _collect_branch_rows(segment, row_index)
                branch_y = y + height + float(flow_config["vertical_gap"])
                nested_check, nested_yes_rows, nested_no_rows = _split_nested_no_rows(no_rows)
                max_no_width = max((_node_size_for_row(branch, config)[0] for branch in no_rows), default=0)
                no_center_x = column_center_x + float(flow_config["return_offset_x"]) + max_no_width / 2
                yes_bottom = _add_stacked_branch_boxes(
                    boxes,
                    box_by_id,
                    yes_rows,
                    center_x=column_center_x,
                    y=branch_y,
                    function=function,
                    config=config,
                )
                if nested_check:
                    nested_width, nested_height = _node_size_for_row(nested_check, config)
                    nested_id = nested_check.get("id", "").strip()
                    nested_box = BoxLayout(
                        id=nested_id,
                        type=nested_check.get("type", "").strip(),
                        x=no_center_x - nested_width / 2,
                        y=branch_y,
                        width=nested_width,
                        height=nested_height,
                        text=_flow_node_text(nested_check),
                        module="flowchart",
                        function=function,
                        source_row=nested_check.get("__source_row__", ""),
                    )
                    boxes.append(nested_box)
                    box_by_id[nested_id] = nested_box
                    nested_branch_y = branch_y + nested_height + float(flow_config["vertical_gap"])
                    nested_yes_bottom = _add_stacked_branch_boxes(
                        boxes,
                        box_by_id,
                        nested_yes_rows,
                        center_x=no_center_x,
                        y=nested_branch_y,
                        function=function,
                        config=config,
                    )
                    nested_max_no_width = max((_node_size_for_row(branch, config)[0] for branch in nested_no_rows), default=0)
                    nested_no_center_x = no_center_x + float(flow_config["return_offset_x"]) + nested_max_no_width / 2
                    nested_no_bottom = _add_stacked_branch_boxes(
                        boxes,
                        box_by_id,
                        nested_no_rows,
                        center_x=nested_no_center_x,
                        y=nested_branch_y,
                        function=function,
                        config=config,
                    )
                    no_bottom = max(
                        nested_yes_bottom if nested_yes_rows else nested_branch_y,
                        nested_no_bottom if nested_no_rows else nested_branch_y,
                    )
                else:
                    no_bottom = _add_stacked_branch_boxes(
                        boxes,
                        box_by_id,
                        no_rows,
                        center_x=no_center_x,
                        y=branch_y,
                        function=function,
                        config=config,
                    )
                y = max(yes_bottom if yes_rows else branch_y, no_bottom if no_rows else branch_y) + float(
                    flow_config.get("if_after_gap", flow_config["vertical_gap"])
                )
                row_index = next_index
                continue
            elif node_type == "title":
                if not _is_structural_section_marker(row):
                    y += height + float(flow_config["title_gap"])
            else:
                y += height + float(flow_config["vertical_gap"])
            row_index += 1

        if column_index < len(segments) - 1:
            connector_box = BoxLayout(
                id=f"{function}_connector_{column_index + 1}_out",
                type="connector",
                x=column_center_x - connector_width / 2,
                y=y,
                width=connector_width,
                height=connector_height,
                text=str(column_index + 1),
                module="flowchart",
                function=function,
            )
            boxes.append(connector_box)
            box_by_id[connector_box.id] = connector_box

    if not boxes:
        return center_x, start_y, center_x, start_y

    left = min(box.x for box in boxes)
    top = min(box.y for box in boxes)
    right = max(box.x + box.width for box in boxes)
    bottom = max(box.y + box.height for box in boxes)
    return left, top, right, bottom


def _flow_node_text(row: dict[str, str]) -> str:
    if row.get("type") in {"if_check", "if_no_check", "if_return"}:
        return row.get("condition", "")
    return row.get("text", "")


def _node_size(node_type: str, config: dict[str, Any]) -> tuple[float, float]:
    node_config = config["nodes"][_node_config_type(node_type)]
    return float(node_config["width"]), float(node_config["height"])


def _node_config_type(node_type: str) -> str:
    if node_type in LOOP_START_TYPES:
        return "for_start"
    if node_type in LOOP_END_TYPES:
        return "for_end"
    if node_type == "if_no_check":
        return "if_check"
    return "process" if node_type in BRANCH_NODE_TYPES or node_type == "predefined_process" else node_type


def _node_size_for_row(row: dict[str, str], config: dict[str, Any]) -> tuple[float, float]:
    if _is_structural_section_marker(row):
        return 0.0, 0.0
    return _fit_text_size(row.get("type", "").strip(), _flow_node_text(row), config)


def _return_actions(return_text: str) -> list[str]:
    lines = [line.strip() for line in (return_text or "").splitlines() if line.strip()]
    actions: list[str] = []
    current: list[str] = []

    def flush() -> None:
        nonlocal current
        if current:
            actions.append("\n".join(current))
            current = []

    for line in lines:
        if line.startswith("return"):
            if current:
                current.append(line)
                flush()
            elif actions and ("返す" in actions[-1] or "霑斐☆" in actions[-1]):
                actions[-1] = f"{actions[-1]}\n{line}"
            else:
                actions.append(line)
        elif "返す" in line or "霑斐☆" in line:
            flush()
            current.append(line)
        elif _starts_predefined_action(line):
            flush()
            current.append(line)
        else:
            current.append(line)
    flush()
    return actions or [return_text]


def _starts_predefined_action(line: str) -> bool:
    return _looks_like_predefined_process(line) and (
        "を実行" in line or line.startswith("printf") or line.startswith("sprintf")
    )


def _return_action_type(action: str) -> str:
    if _looks_like_predefined_process(action):
        return "predefined_process"
    return "return" if "return" in action or "返す" in action or "霑斐☆" in action else "process"


def _looks_like_predefined_process(text: str) -> bool:
    return any(
        name in text
        for name in (
            "pigpio_start",
            "pigpio_stop",
            "i2c_open",
            "i2c_close",
            "i2c_read_byte_data",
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
    )


def _return_box_ids(node_id: str, return_text: str) -> list[str]:
    actions = _return_actions(return_text)
    if len(actions) == 1:
        return [f"{node_id}_return"]
    return [f"{node_id}_return_{index}" for index in range(1, len(actions) + 1)]


def _return_stack_layout(
    node_id: str,
    row: dict[str, str],
    column_center_x: float,
    decision_y: float,
    decision_height: float,
    config: dict[str, Any],
) -> tuple[list[BoxLayout], float]:
    flow_config = config["flowchart"]
    actions = _return_actions(row.get("return_text", ""))
    ids = _return_box_ids(node_id, row.get("return_text", ""))
    gap = float(flow_config.get("return_action_gap", 16))
    sizes = [_fit_text_size(_return_action_type(action), action, config) for action in actions]
    first_height = sizes[0][1] if sizes else 0
    max_width = max((width for width, _ in sizes), default=0)
    branch_center_x = column_center_x + float(flow_config["return_offset_x"]) + max_width / 2
    y = max(
        decision_y + decision_height + float(flow_config.get("side_branch_y_offset", flow_config["vertical_gap"])),
        decision_y + decision_height / 2 - first_height / 2,
    )
    boxes: list[BoxLayout] = []

    for action, return_id, (width, height) in zip(actions, ids, sizes, strict=True):
        box = BoxLayout(
            id=return_id,
            type=_return_action_type(action),
            x=branch_center_x - width / 2,
            y=y,
            width=width,
            height=height,
            text=action,
            module="flowchart",
            function=row.get("function", "").strip(),
            source_row=row.get("__source_row__", ""),
        )
        boxes.append(box)
        y += height + gap

    stack_bottom = boxes[-1].y + boxes[-1].height if boxes else decision_y + decision_height
    return boxes, stack_bottom


def _if_return_occupied_height(row: dict[str, str], decision_height: float, config: dict[str, Any]) -> float:
    flow_config = config["flowchart"]
    actions = _return_actions(row.get("return_text", ""))
    gap = float(flow_config.get("return_action_gap", 16))
    sizes = [_fit_text_size(_return_action_type(action), action, config) for action in actions]
    if not sizes:
        return decision_height
    first_height = sizes[0][1]
    stack_height = sum(height for _, height in sizes) + gap * max(0, len(sizes) - 1)
    top_offset = max(
        decision_height + float(flow_config.get("side_branch_y_offset", flow_config["vertical_gap"])),
        decision_height / 2 - first_height / 2,
    )
    stack_bottom = top_offset + stack_height
    return max(decision_height, stack_bottom)


def _collect_branch_rows(
    rows: list[dict[str, str]],
    start_index: int,
) -> tuple[list[dict[str, str]], list[dict[str, str]], int]:
    yes_rows: list[dict[str, str]] = []
    no_rows: list[dict[str, str]] = []
    index = start_index + 1

    while index < len(rows) and rows[index].get("type", "").strip() in {"if_yes_process", "if_yes_predefined_process"}:
        yes_rows.append(rows[index])
        index += 1
    no_branch_types = {
        "if_no_process",
        "if_no_predefined_process",
        "if_no_check",
        "if_no_yes_process",
        "if_no_yes_predefined_process",
        "if_no_no_process",
        "if_no_no_predefined_process",
    }
    while index < len(rows) and rows[index].get("type", "").strip() in no_branch_types:
        no_rows.append(rows[index])
        index += 1

    return yes_rows, no_rows, index


def _stack_height(rows: list[dict[str, str]], config: dict[str, Any]) -> float:
    if not rows:
        return 0
    vertical_gap = float(config["flowchart"].get("if_merge_gap", config["flowchart"]["vertical_gap"]))
    total = 0.0
    for index, row in enumerate(rows):
        _, height = _node_size_for_row(row, config)
        total += height
        if index < len(rows) - 1:
            total += vertical_gap
    return total


def _split_nested_no_rows(
    rows: list[dict[str, str]],
) -> tuple[dict[str, str] | None, list[dict[str, str]], list[dict[str, str]]]:
    if not rows or rows[0].get("type", "").strip() != "if_no_check":
        return None, [], []
    nested_check = rows[0]
    nested_yes = [
        row
        for row in rows[1:]
        if row.get("type", "").strip() in {"if_no_yes_process", "if_no_yes_predefined_process"}
    ]
    nested_no = [
        row
        for row in rows[1:]
        if row.get("type", "").strip() in {"if_no_no_process", "if_no_no_predefined_process"}
    ]
    return nested_check, nested_yes, nested_no


def _if_check_occupied_height(
    yes_rows: list[dict[str, str]],
    no_rows: list[dict[str, str]],
    decision_height: float,
    config: dict[str, Any],
) -> float:
    if not yes_rows and not no_rows:
        return decision_height
    flow_config = config["flowchart"]
    branch_top_offset = decision_height + float(flow_config["vertical_gap"])
    branch_height = max(_stack_height(yes_rows, config), _stack_height(no_rows, config))
    return max(decision_height, branch_top_offset + branch_height)


def _add_stacked_branch_boxes(
    boxes: list[BoxLayout],
    box_by_id: dict[str, BoxLayout],
    rows: list[dict[str, str]],
    *,
    y: float,
    function: str,
    config: dict[str, Any],
    x: float = 0.0,
    center_x: float | None = None,
) -> float:
    current_y = y
    vertical_gap = float(config["flowchart"]["vertical_gap"])
    for row in rows:
        node_id = row.get("id", "").strip()
        width, height = _node_size_for_row(row, config)
        box_x = center_x - width / 2 if center_x is not None else x
        box = BoxLayout(
            id=node_id,
            type=row.get("type", "").strip(),
            x=box_x,
            y=current_y,
            width=width,
            height=height,
            text=_flow_node_text(row),
            module="flowchart",
            function=function,
            source_row=row.get("__source_row__", ""),
        )
        boxes.append(box)
        box_by_id[node_id] = box
        current_y += height + vertical_gap
    return current_y - vertical_gap if rows else y


def _merge_points(
    source_box: BoxLayout,
    target_box: BoxLayout,
    config: dict[str, Any],
) -> list[tuple[float, float]]:
    vertical_gap = float(config["flowchart"]["vertical_gap"])
    source_x = source_box.x + source_box.width / 2
    target_x = target_box.x + target_box.width / 2
    join_y = max(source_box.y + source_box.height + vertical_gap / 2, target_box.y - vertical_gap / 2)
    return [(source_x, join_y), (target_x, join_y)]


def _empty_no_branch_route(
    decision: BoxLayout,
    last_yes_box: BoxLayout,
    merge_target: BoxLayout,
    config: dict[str, Any],
) -> tuple[tuple[float, float], tuple[float, float], list[tuple[float, float]]]:
    """Route a DO NOTHING branch into the middle of the YES continuation."""

    flow_config = config["flowchart"]
    source = (decision.x + decision.width, decision.y + decision.height / 2)
    yes_center_x = last_yes_box.x + last_yes_box.width / 2
    yes_bottom = last_yes_box.y + last_yes_box.height
    merge_y = yes_bottom + max(0.0, merge_target.y - yes_bottom) / 2
    lane_x = source[0] + float(flow_config["vertical_gap"])
    target = (yes_center_x, merge_y)
    return source, target, [(lane_x, source[1]), (lane_x, merge_y)]


def _right_to_top_points(source_box: BoxLayout, target_box: BoxLayout) -> list[tuple[float, float]]:
    return [(target_box.x + target_box.width / 2, source_box.y + source_box.height / 2)]


def _fit_text_size(node_type: str, text: str, config: dict[str, Any]) -> tuple[float, float]:
    base_width, base_height = _node_size(node_type, config)
    lines = [line for line in (text or "").splitlines() if line.strip()] or [""]
    max_len = max(_display_len(line) for line in lines)

    if "初期化内容" in text and ("構造体配列" in text or "配列" in text):
        max_width = float(config["flowchart"].get("initializer_box_max_width", 560))
        char_px = 6.2
        vertical_padding = 28
    elif node_type in {"if_check", "if_no_check", "if_return"}:
        max_width = 360
        char_px = 6.8
        vertical_padding = 44
    elif node_type in LOOP_START_TYPES or node_type in LOOP_END_TYPES:
        max_width = 300
        char_px = 6.8
        vertical_padding = 24
    elif node_type == "return":
        max_width = 260
        char_px = 7.0
        vertical_padding = 24
    elif node_type in {"process", "predefined_process"} or node_type in BRANCH_NODE_TYPES:
        max_width = 360
        char_px = 7.0
        vertical_padding = 24
    else:
        max_width = max(base_width, 300)
        char_px = 7.0
        vertical_padding = 20

    width = min(max_width, max(base_width, max_len * char_px + 28))
    line_count = _estimated_wrapped_line_count(lines, width, char_px)
    height = max(base_height, line_count * 20 + vertical_padding)
    return width, height


def _estimated_wrapped_line_count(lines: list[str], width: float, char_px: float) -> int:
    usable_width = max(20.0, width - 28)
    chars_per_line = max(1.0, usable_width / char_px)
    count = 0
    for line in lines:
        count += max(1, int((_display_len(line) + chars_per_line - 1) // chars_per_line))
    return count


def _display_len(text: str) -> float:
    total = 0.0
    for char in text:
        total += 1.8 if ord(char) > 127 else 1.0
    return total


def _column_segments(
    rows: list[dict[str, str]],
    config: dict[str, Any],
    column_height_limit: float | None = None,
) -> list[list[dict[str, str]]]:
    flow_config = config["flowchart"]
    if not flow_config.get("auto_columns", True):
        return [rows]

    section_segments = _section_column_segments(rows, config)
    if section_segments:
        return _split_tall_columns(section_segments, config, column_height_limit)

    count = len(rows)
    target = max(1, int(flow_config.get("target_nodes_per_column", 14)))
    if count <= target * 2:
        return _split_tall_columns([rows], config, column_height_limit)

    min_columns = int(flow_config.get("min_columns", 5))
    max_columns = int(flow_config.get("max_columns", 6))
    column_count = min(max_columns, max(min_columns, (count + target - 1) // target))
    column_count = max(1, min(column_count, count))

    split_points: list[int] = []
    first_declaration_end = _initial_declaration_end(rows)
    for column in range(1, column_count):
        raw = round(count * column / column_count)
        point = _adjust_split_point(rows, raw)
        if column == 1 and first_declaration_end < count:
            point = max(point, first_declaration_end)
        split_points.append(point)

    split_points = sorted(set(point for point in split_points if 0 < point < count))
    points = [0] + split_points + [count]
    segments = [rows[points[index] : points[index + 1]] for index in range(len(points) - 1)]
    return _split_tall_columns(segments, config, column_height_limit)


def _split_tall_columns(
    segments: list[list[dict[str, str]]],
    config: dict[str, Any],
    column_height_limit: float | None,
) -> list[list[dict[str, str]]]:
    """Split over-height columns at safe boundaries until they fit."""

    if column_height_limit is None or column_height_limit <= 0:
        return segments
    max_columns = max(1, int(config["flowchart"].get("max_columns", 6)))
    result = list(segments)

    while len(result) < max_columns:
        choices: list[tuple[float, int, int]] = []
        for index, rows in enumerate(result):
            has_in = index > 0
            has_out = index < len(result) - 1
            height = _segment_height(
                rows,
                config,
                has_in_connector=has_in,
                has_out_connector=has_out,
            )
            if height <= column_height_limit:
                continue
            split_point = _best_safe_height_split(rows, config, has_in=has_in, has_out=has_out)
            if split_point is not None:
                choices.append((height, index, split_point))

        if not choices:
            break
        _, index, split_point = max(choices, key=lambda item: item[0])
        rows = result[index]
        result[index : index + 1] = [rows[:split_point], rows[split_point:]]

    return result


def _best_safe_height_split(
    rows: list[dict[str, str]],
    config: dict[str, Any],
    *,
    has_in: bool = False,
    has_out: bool = False,
) -> int | None:
    candidates = _safe_split_points(rows)
    if not candidates:
        return None

    def score(point: int) -> tuple[float, float, int]:
        left_height = _segment_height(
            rows[:point],
            config,
            has_in_connector=has_in,
            has_out_connector=True,
        )
        right_height = _segment_height(
            rows[point:],
            config,
            has_in_connector=True,
            has_out_connector=has_out,
        )
        return (
            max(left_height, right_height),
            abs(left_height - right_height),
            abs(len(rows) - point * 2),
        )

    return min(candidates, key=score)


def _safe_split_points(rows: list[dict[str, str]]) -> list[int]:
    """Return boundaries that keep loops and if/else groups intact."""

    points: list[int] = []
    loop_depth = 0
    for point in range(1, len(rows)):
        previous_type = rows[point - 1].get("type", "").strip()
        current_type = rows[point].get("type", "").strip()
        if previous_type in LOOP_START_TYPES:
            loop_depth += 1
        elif previous_type in LOOP_END_TYPES:
            loop_depth = max(0, loop_depth - 1)

        if loop_depth > 0:
            continue
        if previous_type == "if_check" or current_type in BRANCH_NODE_TYPES:
            continue
        if current_type == "title":
            continue
        points.append(point)
    return points


def _segment_height(
    rows: list[dict[str, str]],
    config: dict[str, Any],
    *,
    has_in_connector: bool = False,
    has_out_connector: bool = False,
) -> float:
    """Estimate the rendered vertical span of one intact flow column."""

    flow_config = config["flowchart"]
    _, connector_height = _node_size("connector", config)
    connector_gap = float(flow_config.get("connector_gap", flow_config["vertical_gap"]))
    vertical_gap = float(flow_config["vertical_gap"])
    y = connector_height + connector_gap if has_in_connector else 0.0
    bottom = connector_height if has_in_connector else 0.0
    row_index = 0

    while row_index < len(rows):
        row = rows[row_index]
        node_type = row.get("type", "").strip()
        if node_type in BRANCH_NODE_TYPES:
            row_index += 1
            continue

        _, height = _node_size_for_row(row, config)
        if node_type == "if_return":
            occupied = _if_return_occupied_height(row, height, config)
            bottom = max(bottom, y + occupied)
            y += occupied + vertical_gap + float(flow_config.get("return_back_gap", 0))
        elif node_type == "if_check":
            yes_rows, no_rows, next_index = _collect_branch_rows(rows, row_index)
            occupied = _if_check_occupied_height(yes_rows, no_rows, height, config)
            bottom = max(bottom, y + occupied)
            y += occupied + float(flow_config.get("if_after_gap", vertical_gap))
            row_index = next_index
            continue
        else:
            bottom = max(bottom, y + height)
            if _is_structural_section_marker(row):
                gap = 0.0
            else:
                gap = float(flow_config["title_gap"]) if node_type == "title" else vertical_gap
            y += height + gap
        row_index += 1

    if has_out_connector:
        bottom = max(bottom, y + connector_height)
    return bottom


def _section_column_segments(rows: list[dict[str, str]], config: dict[str, Any]) -> list[list[dict[str, str]]]:
    title_indexes = [index for index, row in enumerate(rows) if row.get("type", "").strip() == "title"]
    if not title_indexes:
        return []

    flow_config = config["flowchart"]
    target = max(1, int(flow_config.get("target_nodes_per_column", 14)))
    max_columns = int(flow_config.get("max_columns", 6))
    groups: list[list[dict[str, str]]] = []
    for index, title_index in enumerate(title_indexes):
        group_start = 0 if index == 0 else title_index
        group_end = title_indexes[index + 1] if index + 1 < len(title_indexes) else len(rows)
        groups.append(rows[group_start:group_end])

    segments: list[list[dict[str, str]]] = []
    for group_index, group in enumerate(groups):
        if not group:
            continue
        title = next((row.get("text", "") for row in group if row.get("type", "").strip() == "title"), "")
        remaining_slots = max(1, max_columns - len(segments))
        segments.extend(_split_section_group(group, target, remaining_slots, title, config))
        if len(segments) >= max_columns:
            if group_index < len(groups) - 1:
                tail: list[dict[str, str]] = []
                for rest in groups[group_index + 1 :]:
                    tail.extend(rest)
                if tail:
                    segments[-1].extend(tail)
            break

    return segments


def _split_section_group(
    group: list[dict[str, str]],
    target: int,
    remaining_slots: int,
    title: str,
    config: dict[str, Any],
) -> list[list[dict[str, str]]]:
    if len(group) <= target or remaining_slots <= 1 or title == "宣言":
        return [group]

    flow_config = config["flowchart"]
    hard_target = max(1, int(flow_config.get("section_target_nodes_per_column", target)))
    column_count = min(remaining_slots, max(1, (len(group) + hard_target - 1) // hard_target))
    if column_count <= 1:
        return [group]

    segments: list[list[dict[str, str]]] = []
    start = 0
    for column in range(1, column_count):
        raw = round(len(group) * column / column_count)
        point = _adjust_split_point(group, raw)
        if point <= start:
            point = min(len(group) - 1, start + hard_target)
        segments.append(group[start:point])
        start = point
    segments.append(group[start:])
    return [segment for segment in segments if segment]


def _initial_declaration_end(rows: list[dict[str, str]]) -> int:
    index = 0
    if rows and rows[0].get("type", "").strip() == "start":
        index = 1
    while index < len(rows) and _is_initial_declaration_row(rows[index]):
        index += 1
    return index


def _is_initial_declaration_row(row: dict[str, str]) -> bool:
    if row.get("type", "").strip() != "process":
        return False
    text = row.get("text", "")
    if any(marker in text for marker in ("定義する", "型の変数", "型の配列", "構造体配列")):
        return True
    first_line = text.splitlines()[0] if text else ""
    return bool(re.match(r"^(?:char|int|float|double|long|short|S\d|U\d|DL)\b", first_line))


def _segment_has_if(segment: list[dict[str, str]]) -> bool:
    return any(row.get("type", "").strip() in IF_NODE_TYPES for row in segment)


def _column_offsets(segments: list[list[dict[str, str]]]) -> list[int]:
    offsets: list[int] = []
    extra_columns = 0
    for segment_index, segment in enumerate(segments):
        offsets.append(segment_index + extra_columns)
        if _segment_has_if(segment):
            extra_columns += 1
    return offsets


def _rightmost_reserved_column_offset(segments: list[list[dict[str, str]]]) -> int:
    if not segments:
        return 0
    return len(segments) - 1 + sum(1 for segment in segments if _segment_has_if(segment))


def _adjust_split_point(rows: list[dict[str, str]], split_point: int) -> int:
    point = max(1, min(split_point, len(rows) - 1))
    # Keep the NO continuation of if_return in the same column where possible.
    if rows[point - 1].get("type", "").strip() == "if_return" and point + 1 < len(rows):
        point += 1
    # Keep ordinary if/else branch rows with their decision node.
    if rows[point].get("type", "").strip() in BRANCH_NODE_TYPES:
        while point < len(rows) - 1 and rows[point].get("type", "").strip() in BRANCH_NODE_TYPES:
            point += 1
    if rows[point - 1].get("type", "").strip() == "if_check":
        while point < len(rows) - 1 and rows[point].get("type", "").strip() in BRANCH_NODE_TYPES:
            point += 1
    # Avoid starting a column with a closing loop cap.
    if rows[point].get("type", "").strip() in LOOP_END_TYPES and point + 1 < len(rows):
        point += 1
    # Avoid ending a column with an opening loop cap if there is room.
    if rows[point - 1].get("type", "").strip() in LOOP_START_TYPES and point - 1 > 0:
        point -= 1
    return point


def flowchart(
    flows: list[dict[str, str]],
    functions: list[dict[str, str]],
    config: dict[str, Any],
) -> tuple[list[BoxLayout], list[EdgeLayout]]:
    flow_config = config["flowchart"]
    boxes: list[BoxLayout] = []
    edges: list[EdgeLayout] = []
    box_by_id: dict[str, BoxLayout] = {}
    function_order = [row.get("function", "").strip() for row in functions if row.get("function", "").strip()]
    function_layouts = _function_layouts(functions, flows, config)

    for function in function_order:
        rows = [row for row in flows if row.get("function", "").strip() == function]
        if not rows:
            continue

        layout = function_layouts.get(function, {})
        center_x = float(layout.get("flow_center_x", flow_config["center_x"]))
        start_y = float(layout.get("flow_start_y", flow_config["start_y"]))
        column_height_limit = float(layout.get("column_height_limit", 0)) or None
        segments = _column_segments(rows, config, column_height_limit)
        column_offsets = _column_offsets(segments)
        row_column: dict[str, int] = {}
        split_connectors: dict[int, tuple[str, str]] = {}

        connector_width, connector_height = _node_size("connector", config)
        connector_gap = float(flow_config.get("connector_gap", flow_config["vertical_gap"]))
        column_gap = float(flow_config.get("column_gap", 0))

        for column_index, segment in enumerate(segments):
            column_center_x = center_x + column_offsets[column_index] * column_gap
            y = start_y

            if column_index > 0:
                split_number = column_index
                in_id = f"{function}_connector_{split_number}_in"
                out_id = f"{function}_connector_{split_number}_out"
                split_connectors[split_number] = (out_id, in_id)
                connector_box = BoxLayout(
                    id=in_id,
                    type="connector",
                    x=column_center_x - connector_width / 2,
                    y=y,
                    width=connector_width,
                    height=connector_height,
                    text=str(split_number),
                    module="flowchart",
                    function=function,
                )
                boxes.append(connector_box)
                box_by_id[in_id] = connector_box
                y += connector_height + connector_gap

            row_index = 0
            while row_index < len(segment):
                row = segment[row_index]
                node_type = row.get("type", "").strip()
                if node_type in BRANCH_NODE_TYPES:
                    row_index += 1
                    continue

                width, height = _node_size_for_row(row, config)
                x = column_center_x - width / 2
                node_id = row.get("id", "").strip()
                row_column[node_id] = column_index
                box = BoxLayout(
                    id=node_id,
                    type=node_type,
                    x=x,
                    y=y,
                    width=width,
                    height=height,
                    text=_flow_node_text(row),
                    module="flowchart",
                    function=function,
                    source_row=row.get("__source_row__", ""),
                )
                boxes.append(box)
                box_by_id[node_id] = box

                if node_type == "if_return":
                    return_boxes, stack_bottom = _return_stack_layout(
                        node_id,
                        row,
                        column_center_x,
                        y,
                        height,
                        config,
                    )
                    for return_box in return_boxes:
                        boxes.append(return_box)
                        box_by_id[return_box.id] = return_box
                    y = (
                        max(y + height, stack_bottom)
                        + float(flow_config["vertical_gap"])
                        + float(flow_config.get("return_back_gap", 0))
                    )
                elif node_type == "if_check":
                    yes_rows, no_rows, next_index = _collect_branch_rows(segment, row_index)
                    branch_y = y + height + float(flow_config["vertical_gap"])
                    nested_check, nested_yes_rows, nested_no_rows = _split_nested_no_rows(no_rows)
                    max_no_width = max((_node_size_for_row(branch, config)[0] for branch in no_rows), default=0)
                    no_center_x = column_center_x + float(flow_config["return_offset_x"]) + max_no_width / 2

                    for branch_row in yes_rows + no_rows:
                        row_column[branch_row.get("id", "").strip()] = column_index

                    yes_bottom = _add_stacked_branch_boxes(
                        boxes,
                        box_by_id,
                        yes_rows,
                        center_x=column_center_x,
                        y=branch_y,
                        function=function,
                        config=config,
                    )
                    if nested_check:
                        nested_width, nested_height = _node_size_for_row(nested_check, config)
                        nested_id = nested_check.get("id", "").strip()
                        nested_box = BoxLayout(
                            id=nested_id,
                            type=nested_check.get("type", "").strip(),
                            x=no_center_x - nested_width / 2,
                            y=branch_y,
                            width=nested_width,
                            height=nested_height,
                            text=_flow_node_text(nested_check),
                            module="flowchart",
                            function=function,
                            source_row=nested_check.get("__source_row__", ""),
                        )
                        boxes.append(nested_box)
                        box_by_id[nested_id] = nested_box
                        nested_branch_y = branch_y + nested_height + float(flow_config["vertical_gap"])
                        nested_yes_bottom = _add_stacked_branch_boxes(
                            boxes,
                            box_by_id,
                            nested_yes_rows,
                            center_x=no_center_x,
                            y=nested_branch_y,
                            function=function,
                            config=config,
                        )
                        nested_max_no_width = max((_node_size_for_row(branch, config)[0] for branch in nested_no_rows), default=0)
                        nested_no_center_x = no_center_x + float(flow_config["return_offset_x"]) + nested_max_no_width / 2
                        nested_no_bottom = _add_stacked_branch_boxes(
                            boxes,
                            box_by_id,
                            nested_no_rows,
                            center_x=nested_no_center_x,
                            y=nested_branch_y,
                            function=function,
                            config=config,
                        )
                        no_bottom = max(
                            nested_yes_bottom if nested_yes_rows else nested_branch_y,
                            nested_no_bottom if nested_no_rows else nested_branch_y,
                        )
                    else:
                        no_bottom = _add_stacked_branch_boxes(
                            boxes,
                            box_by_id,
                            no_rows,
                            center_x=no_center_x,
                            y=branch_y,
                            function=function,
                            config=config,
                        )
                    branch_bottom = max(yes_bottom if yes_rows else branch_y, no_bottom if no_rows else branch_y)
                    y = branch_bottom + float(flow_config.get("if_after_gap", flow_config["vertical_gap"]))
                    row_index = next_index
                    continue
                elif node_type == "title":
                    if not _is_structural_section_marker(row):
                        y += height + float(flow_config["title_gap"])
                else:
                    y += height + float(flow_config["vertical_gap"])
                row_index += 1

            if column_index < len(segments) - 1:
                split_number = column_index + 1
                out_id = f"{function}_connector_{split_number}_out"
                in_id = f"{function}_connector_{split_number}_in"
                split_connectors[split_number] = (out_id, in_id)
                connector_box = BoxLayout(
                    id=out_id,
                    type="connector",
                    x=column_center_x - connector_width / 2,
                    y=y,
                    width=connector_width,
                    height=connector_height,
                    text=str(split_number),
                    module="flowchart",
                    function=function,
                )
                boxes.append(connector_box)
                box_by_id[out_id] = connector_box

        visible_rows = [row for row in rows if row.get("type", "").strip() != "title"]
        index = 0
        while index < len(visible_rows) - 1:
            row = visible_rows[index]
            current_id = row.get("id", "").strip()
            node_type = row.get("type", "").strip()
            if node_type in BRANCH_NODE_TYPES:
                index += 1
                continue
            next_id = visible_rows[index + 1].get("id", "").strip()
            current_column = row_column.get(current_id, 0)
            next_column = row_column.get(next_id, current_column)
            crosses_column = next_column != current_column

            if node_type == "if_return":
                decision = box_by_id[current_id]
                return_ids = _return_box_ids(current_id, row.get("return_text", ""))
                first_return_id = return_ids[0]
                first_return_box = box_by_id[first_return_id]
                last_return_box = box_by_id[return_ids[-1]]
                next_box = box_by_id[next_id]

                edges.append(
                    EdgeLayout(
                        id=f"edge_{function}_{current_id}_yes",
                        type="if_yes",
                        source=current_id,
                        target=first_return_id,
                        value="",
                        points=_right_to_top_points(decision, first_return_box),
                    )
                )
                for return_index, (source_id, target_id) in enumerate(
                    zip(return_ids, return_ids[1:], strict=False),
                    start=1,
                ):
                    edges.append(
                        EdgeLayout(
                            id=f"edge_{function}_{current_id}_return_step_{return_index}",
                            type="return_chain",
                            source=source_id,
                            target=target_id,
                        )
                    )
                boxes.append(
                    BoxLayout(
                        id=f"{current_id}_yes_label",
                        type="edge_label",
                        x=decision.x + decision.width - 20,
                        y=decision.y + decision.height / 2 - 15 + 7,
                        width=60,
                        height=30,
                        text=row.get("yes_label", "") or "YES",
                        module="flowchart",
                        function=function,
                        source_row=row.get("__source_row__", ""),
                    )
                )

                edges.append(
                    EdgeLayout(
                        id=f"edge_{function}_{current_id}_no",
                        type="if_no",
                        source=current_id,
                        target=split_connectors[current_column + 1][0] if crosses_column else next_id,
                        value="",
                        points=[(decision.x + decision.width / 2, decision.y + decision.height + 18)],
                    )
                )
                if crosses_column:
                    edges.append(
                        EdgeLayout(
                            id=f"edge_{function}_connector_{current_column + 1}_in_{next_id}",
                            type="main",
                            source=split_connectors[current_column + 1][1],
                            target=next_id,
                        )
                    )
                boxes.append(
                    BoxLayout(
                        id=f"{current_id}_no_label",
                        type="edge_label",
                        x=decision.x + decision.width / 2 - 30 + 10,
                        y=decision.y + decision.height - 2 - 4,
                        width=60,
                        height=30,
                        text=row.get("no_label", "") or "NO",
                        module="flowchart",
                        function=function,
                        source_row=row.get("__source_row__", ""),
                    )
                )

                dashed_y = max(
                    last_return_box.y + last_return_box.height + float(flow_config["return_back_gap"]),
                    next_box.y - 24,
                )
                edges.append(
                    EdgeLayout(
                        id=f"edge_{function}_{current_id}_return_back",
                        type="return_back",
                        dashed=True,
                        source_point=(
                            last_return_box.x + last_return_box.width / 2,
                            last_return_box.y + last_return_box.height,
                        ),
                        target_point=(decision.x + decision.width / 2, dashed_y),
                        points=[(last_return_box.x + last_return_box.width / 2, dashed_y)],
                    )
                )
            elif node_type == "if_check":
                yes_rows, no_rows, next_index = _collect_branch_rows(visible_rows, index)
                if not yes_rows and not no_rows:
                    edges.append(
                        EdgeLayout(
                            id=f"edge_{function}_{current_id}_{next_id}",
                            type="main",
                            source=current_id,
                            target=next_id,
                        )
                    )
                    index += 1
                    continue

                decision = box_by_id[current_id]
                next_after = visible_rows[next_index] if next_index < len(visible_rows) else None
                merge_target_id = ""
                if next_after:
                    next_after_id = next_after.get("id", "").strip()
                    next_after_column = row_column.get(next_after_id, current_column)
                    if next_after_column != current_column:
                        merge_target_id = split_connectors[current_column + 1][0]
                        edges.append(
                            EdgeLayout(
                                id=f"edge_{function}_connector_{current_column + 1}_in_{next_after_id}",
                                type="main",
                                source=split_connectors[current_column + 1][1],
                                target=next_after_id,
                            )
                        )
                    else:
                        merge_target_id = next_after_id

                yes_ids = [branch.get("id", "").strip() for branch in yes_rows]
                no_ids = [branch.get("id", "").strip() for branch in no_rows]
                nested_check, nested_yes_rows, nested_no_rows = _split_nested_no_rows(no_rows)
                if yes_ids:
                    edges.append(
                        EdgeLayout(
                            id=f"edge_{function}_{current_id}_yes",
                            type="if_yes",
                            source=current_id,
                            target=yes_ids[0],
                            points=[(decision.x + decision.width / 2, decision.y + decision.height + 18)],
                        )
                    )
                    for branch_index, (source_id, target_id) in enumerate(zip(yes_ids, yes_ids[1:], strict=False), start=1):
                        edges.append(
                            EdgeLayout(
                                id=f"edge_{function}_{current_id}_yes_step_{branch_index}",
                                type="branch_chain",
                                source=source_id,
                                target=target_id,
                            )
                        )
                    if merge_target_id:
                        edges.append(
                            EdgeLayout(
                                id=f"edge_{function}_{yes_ids[-1]}_{merge_target_id}",
                                type="branch_merge",
                                source=yes_ids[-1],
                                target=merge_target_id,
                                points=_merge_points(box_by_id[yes_ids[-1]], box_by_id[merge_target_id], config),
                            )
                        )
                elif merge_target_id:
                    edges.append(
                        EdgeLayout(
                            id=f"edge_{function}_{current_id}_yes",
                            type="if_yes",
                            source=current_id,
                            target=merge_target_id,
                            points=[(decision.x + decision.width / 2, decision.y + decision.height + 18)],
                        )
                    )

                if nested_check:
                    nested_id = nested_check.get("id", "").strip()
                    edges.append(
                        EdgeLayout(
                            id=f"edge_{function}_{current_id}_no",
                            type="if_no",
                            source=current_id,
                            target=nested_id,
                            points=_right_to_top_points(decision, box_by_id[nested_id]),
                        )
                    )
                    nested_yes_ids = [branch.get("id", "").strip() for branch in nested_yes_rows]
                    nested_no_ids = [branch.get("id", "").strip() for branch in nested_no_rows]
                    nested_box = box_by_id[nested_id]
                    if nested_yes_ids:
                        edges.append(
                            EdgeLayout(
                                id=f"edge_{function}_{nested_id}_yes",
                                type="if_yes",
                                source=nested_id,
                                target=nested_yes_ids[0],
                                points=[(nested_box.x + nested_box.width / 2, nested_box.y + nested_box.height + 18)],
                            )
                        )
                        for branch_index, (source_id, target_id) in enumerate(zip(nested_yes_ids, nested_yes_ids[1:], strict=False), start=1):
                            edges.append(
                                EdgeLayout(
                                    id=f"edge_{function}_{nested_id}_yes_step_{branch_index}",
                                    type="branch_chain",
                                    source=source_id,
                                    target=target_id,
                                )
                            )
                        if merge_target_id:
                            edges.append(
                                EdgeLayout(
                                    id=f"edge_{function}_{nested_yes_ids[-1]}_{merge_target_id}",
                                    type="branch_merge",
                                    source=nested_yes_ids[-1],
                                    target=merge_target_id,
                                    points=_merge_points(box_by_id[nested_yes_ids[-1]], box_by_id[merge_target_id], config),
                                )
                            )
                    if nested_no_ids:
                        edges.append(
                            EdgeLayout(
                                id=f"edge_{function}_{nested_id}_no",
                                type="if_no",
                                source=nested_id,
                                target=nested_no_ids[0],
                                points=_right_to_top_points(nested_box, box_by_id[nested_no_ids[0]]),
                            )
                        )
                        for branch_index, (source_id, target_id) in enumerate(zip(nested_no_ids, nested_no_ids[1:], strict=False), start=1):
                            edges.append(
                                EdgeLayout(
                                    id=f"edge_{function}_{nested_id}_no_step_{branch_index}",
                                    type="branch_chain",
                                    source=source_id,
                                    target=target_id,
                                )
                            )
                        if merge_target_id:
                            edges.append(
                                EdgeLayout(
                                    id=f"edge_{function}_{nested_no_ids[-1]}_{merge_target_id}",
                                    type="branch_merge",
                                    source=nested_no_ids[-1],
                                    target=merge_target_id,
                                    points=_merge_points(box_by_id[nested_no_ids[-1]], box_by_id[merge_target_id], config),
                                )
                            )
                    boxes.append(
                        BoxLayout(
                            id=f"{nested_id}_yes_label",
                            type="edge_label",
                            x=nested_box.x + nested_box.width / 2 - 30 + 10,
                            y=nested_box.y + nested_box.height - 2 - 4,
                            width=60,
                            height=30,
                            text=nested_check.get("yes_label", "") or "YES",
                            module="flowchart",
                            function=function,
                            source_row=nested_check.get("__source_row__", ""),
                        )
                    )
                    boxes.append(
                        BoxLayout(
                            id=f"{nested_id}_no_label",
                            type="edge_label",
                            x=nested_box.x + nested_box.width - 20,
                            y=nested_box.y + nested_box.height / 2 - 15 + 7,
                            width=60,
                            height=30,
                            text=nested_check.get("no_label", "") or "NO",
                            module="flowchart",
                            function=function,
                            source_row=nested_check.get("__source_row__", ""),
                        )
                    )
                elif no_ids:
                    edges.append(
                        EdgeLayout(
                            id=f"edge_{function}_{current_id}_no",
                            type="if_no",
                            source=current_id,
                            target=no_ids[0],
                            points=_right_to_top_points(decision, box_by_id[no_ids[0]]),
                        )
                    )
                    for branch_index, (source_id, target_id) in enumerate(zip(no_ids, no_ids[1:], strict=False), start=1):
                        edges.append(
                            EdgeLayout(
                                id=f"edge_{function}_{current_id}_no_step_{branch_index}",
                                type="branch_chain",
                                source=source_id,
                                target=target_id,
                            )
                        )
                    if merge_target_id:
                        edges.append(
                            EdgeLayout(
                                id=f"edge_{function}_{no_ids[-1]}_{merge_target_id}",
                                type="branch_merge",
                                source=no_ids[-1],
                                target=merge_target_id,
                            )
                        )
                elif merge_target_id:
                    if yes_ids:
                        source_point, target_point, route_points = _empty_no_branch_route(
                            decision,
                            box_by_id[yes_ids[-1]],
                            box_by_id[merge_target_id],
                            config,
                        )
                        edges.append(
                            EdgeLayout(
                                id=f"edge_{function}_{current_id}_no",
                                type="if_no_empty",
                                source_point=source_point,
                                target_point=target_point,
                                points=route_points,
                            )
                        )
                    else:
                        edges.append(
                            EdgeLayout(
                                id=f"edge_{function}_{current_id}_no",
                                type="if_no",
                                source=current_id,
                                target=merge_target_id,
                                points=[(decision.x + decision.width / 2, decision.y + decision.height + 18)],
                            )
                        )

                boxes.append(
                    BoxLayout(
                        id=f"{current_id}_yes_label",
                        type="edge_label",
                        x=decision.x + decision.width / 2 - 30 + 10,
                        y=decision.y + decision.height - 2 - 4,
                        width=60,
                        height=30,
                        text=row.get("yes_label", "") or "YES",
                        module="flowchart",
                        function=function,
                        source_row=row.get("__source_row__", ""),
                    )
                )
                boxes.append(
                    BoxLayout(
                        id=f"{current_id}_no_label",
                        type="edge_label",
                        x=decision.x + decision.width - 20,
                        y=decision.y + decision.height / 2 - 15 + 7,
                        width=60,
                        height=30,
                        text=row.get("no_label", "") or "NO",
                        module="flowchart",
                        function=function,
                        source_row=row.get("__source_row__", ""),
                    )
                )
                index = next_index
                continue
            else:
                if crosses_column:
                    split_number = current_column + 1
                    out_id, in_id = split_connectors[split_number]
                    edges.append(
                        EdgeLayout(
                            id=f"edge_{function}_{current_id}_{out_id}",
                            type="main",
                            source=current_id,
                            target=out_id,
                        )
                    )
                    edges.append(
                        EdgeLayout(
                            id=f"edge_{function}_{in_id}_{next_id}",
                            type="main",
                            source=in_id,
                            target=next_id,
                        )
                    )
                    index += 1
                    continue
                edges.append(
                    EdgeLayout(
                        id=f"edge_{function}_{current_id}_{next_id}",
                        type="main",
                        source=current_id,
                        target=next_id,
                    )
                )
            index += 1

    return boxes, edges
