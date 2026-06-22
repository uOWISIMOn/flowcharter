"""Load and validate layout configuration."""

from __future__ import annotations

import ast
from copy import deepcopy
from pathlib import Path
from typing import Any


DEFAULT_CONFIG: dict[str, Any] = {
    "pages": {
        "overview": False,
    },
    "page": {
        "width": 27800,
        "height": 3800,
        "background": "#ffffff",
        "grid": True,
        "grid_size": 10,
    },
    "macro_table": {
        "x": 240,
        "y": -60,
        "title": "オブジェクト形式マクロ定義",
        "header_height": 25,
        "row_height": 25,
        "col_widths": {
            "name": 310,
            "value": 80,
            "meaning": 620,
        },
    },
    "structure_table": {
        "x": 1500,
        "y": -60,
        "horizontal_gap": 35,
        "header_height": 30,
        "row_height": 25,
        "col_widths": {
            "label": 100,
            "type": 70,
            "name": 150,
            "role": 280,
        },
    },
    "function_box": {
        "render_details": False,
        "detail_style": "table",
        "default_x": 240,
        "default_y": 1250,
        "width": 1110,
        "height": 1900,
        "header_height": 30,
        "row_height": 30,
        "vertical_gap": 28,
        "field_label_width": 90,
        "auto_place": True,
        "horizontal_gap": 180,
        "flow_top_gap": 40,
        "info_line_height": 20,
        "info_top_padding": 54,
        "detail_summary_height": 60,
        "detail_col_widths": {
            "label": 110,
            "type": 180,
            "name": 220,
            "description": 600,
        },
        "limit_column_height_to_main": True,
    },
    "flowchart": {
        "center_x": 493,
        "start_y": 1381,
        "vertical_gap": 28,
        "title_gap": 35,
        "return_offset_x": 170,
        "return_back_gap": 30,
        "return_action_gap": 16,
        "side_branch_y_offset": 28,
        "function_gap_x": 4300,
        "function_gap_y": 900,
        "auto_columns": True,
        "min_columns": 5,
        "max_columns": 6,
        "target_nodes_per_column": 14,
        "column_gap": 420,
        "connector_gap": 18,
    },
    "nodes": {
        "title": {"width": 330, "height": 80},
        "start": {"width": 100, "height": 60},
        "process": {"width": 150, "height": 70},
        "if_check": {"width": 140, "height": 80},
        "if_return": {"width": 140, "height": 80},
        "for_start": {"width": 210, "height": 60},
        "for_end": {"width": 210, "height": 60},
        "connector": {"width": 50, "height": 50},
        "return": {"width": 120, "height": 60},
        "end": {"width": 100, "height": 60},
    },
    "style_base": {
        "font_family": "Arial",
        "font_size": 12,
        "title_font_size": 16,
        "table_font_size": 16,
        "stroke_width": 2,
        "thin_stroke_width": 1,
        "stroke_color": "#000000",
        "fill_color": "#ffffff",
        "header_fill_color": "#E6E6E6",
        "edge_color": "#000000",
    },
    "drawio_styles": {
        "title": "text;html=1;whiteSpace=wrap;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;rounded=0;labelBackgroundColor=#E6E6E6;spacingLeft=2;",
        "table_cell": "shape=partialRectangle;html=1;whiteSpace=wrap;connectable=0;overflow=hidden;fillColor=none;align=left;verticalAlign=middle;spacingLeft=4;",
        "function_box": "rounded=0;whiteSpace=wrap;html=1;align=left;labelBackgroundColor=#E6E6E6;fontColor=default;labelBorderColor=default;textShadow=0;spacingTop=0;spacing=0;spacingLeft=5;spacingBottom=0;horizontal=1;verticalAlign=top;",
        "process": "shape=process;whiteSpace=wrap;html=1;backgroundOutline=1;",
        "rect": "rounded=0;whiteSpace=wrap;html=1;",
        "decision": "rhombus;whiteSpace=wrap;html=1;",
        "loop_limit": "html=1;shape=mxgraph.flowchart.loop_limit;whiteSpace=wrap;",
        "connector": "ellipse;whiteSpace=wrap;html=1;align=center;spacingRight=0;spacingLeft=3;",
        "start_end": "html=1;shape=mxgraph.flowchart.terminator;whiteSpace=wrap;",
        "text_label": "text;html=1;whiteSpace=wrap;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;rounded=0;",
        "edge": "edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;",
        "edge_dashed": "edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;dashed=1;",
    },
    "debug": {
        "enabled": True,
        "output_csv": "output/debug_layout.csv",
        "include_edges": True,
        "include_source_rows": True,
    },
}


REQUIRED_PATHS = [
    "pages.overview",
    "page.width",
    "page.height",
    "macro_table.x",
    "macro_table.y",
    "function_box.render_details",
    "function_box.width",
    "flowchart.center_x",
    "flowchart.start_y",
    "nodes.process.width",
    "nodes.if_return.width",
    "nodes.return.width",
    "style_base.font_size",
    "style_base.stroke_width",
    "drawio_styles.edge",
    "drawio_styles.edge_dashed",
    "debug.enabled",
]


def _parse_scalar(value: str) -> Any:
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered in {"null", "none"}:
        return None
    if value.startswith("[") and value.endswith("]"):
        return ast.literal_eval(value)
    if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
        return ast.literal_eval(value)
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value


def _simple_yaml_load(text: str) -> dict[str, Any]:
    """Parse the limited YAML subset used by config/layout.yaml."""

    root: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(-1, root)]

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        stripped = raw_line.strip()
        if ":" not in stripped:
            raise ValueError(f"Invalid YAML at line {line_no}: expected 'key: value'")

        key, raw_value = stripped.split(":", 1)
        key = key.strip()
        raw_value = raw_value.strip()
        if not key:
            raise ValueError(f"Invalid YAML at line {line_no}: empty key")

        while stack and indent <= stack[-1][0]:
            stack.pop()
        if not stack:
            raise ValueError(f"Invalid YAML indentation at line {line_no}")

        parent = stack[-1][1]
        if not raw_value:
            child: dict[str, Any] = {}
            parent[key] = child
            stack.append((indent, child))
        else:
            parent[key] = _parse_scalar(raw_value)

    return root


def _load_yaml(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8-sig")
    try:
        import yaml  # type: ignore
    except ImportError:
        data = _simple_yaml_load(text)
    else:
        loaded = yaml.safe_load(text)
        data = loaded or {}

    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a YAML mapping at the top level")
    return data


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def get_required(config: dict[str, Any], dotted_path: str) -> Any:
    value: Any = config
    for part in dotted_path.split("."):
        if not isinstance(value, dict) or part not in value:
            raise ValueError(f"Missing required config value: {dotted_path}")
        value = value[part]
    return value


def load_config(path: Path) -> dict[str, Any]:
    """Load layout.yaml and merge it over built-in defaults."""

    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    loaded = _load_yaml(path)
    config = _deep_merge(DEFAULT_CONFIG, loaded)
    for required_path in REQUIRED_PATHS:
        get_required(config, required_path)
    return config
