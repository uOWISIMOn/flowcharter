"""Low-level draw.io XML writer."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET


def _style_base(config: dict[str, Any]) -> dict[str, Any]:
    return config["style_base"]


def make_style(
    config: dict[str, Any],
    style_name: str,
    *,
    fill_color: str | None = None,
    font_size: int | None = None,
    stroke_width: int | None = None,
    extra: str = "",
) -> str:
    """Compose a draw.io style string from config fragments."""

    base = _style_base(config)
    style = config["drawio_styles"][style_name]
    parts = [
        style,
        f"fontFamily={base['font_family']};",
        f"fontSize={font_size if font_size is not None else base['font_size']};",
        f"strokeWidth={stroke_width if stroke_width is not None else base['stroke_width']};",
    ]
    if style_name in {"text_label", "title"} and fill_color is None:
        pass
    elif fill_color is not None:
        parts.append(f"strokeColor={base['stroke_color']};")
        parts.append(f"fillColor={fill_color};")
    elif style_name in {"edge", "edge_dashed"}:
        parts.append(f"strokeColor={base['edge_color']};")
    elif style_name not in {"text_label", "title"}:
        parts.append(f"strokeColor={base['stroke_color']};")
        parts.append(f"fillColor={base['fill_color']};")
    if extra:
        parts.append(extra if extra.endswith(";") else extra + ";")
    return "".join(parts)


def create_document(config: dict[str, Any], page_name: str = "Page-1") -> dict[str, Any]:
    """Create the base mxfile/mxGraphModel document."""

    page = config["page"]
    mxfile = ET.Element(
        "mxfile",
        {
            "host": "app.diagrams.net",
            "modified": "2026-01-01T00:00:00Z",
            "agent": "flowcharter",
            "version": "24.7.17",
            "type": "device",
        },
    )
    page = _create_page(mxfile, config, page_name, 1)
    page["_page_count"] = 1
    return page


def add_page(document: dict[str, Any], page_name: str, config: dict[str, Any]) -> dict[str, Any]:
    """Add a new diagram page to the same mxfile and return its page document."""

    page_number = int(document.get("_page_count", 1)) + 1
    document["_page_count"] = page_number
    return _create_page(document["mxfile"], config, page_name, page_number)


def _create_page(mxfile: ET.Element, config: dict[str, Any], page_name: str, page_number: int) -> dict[str, Any]:
    page = config["page"]
    diagram = ET.SubElement(mxfile, "diagram", {"name": page_name, "id": f"page-{page_number}"})
    model = ET.SubElement(
        diagram,
        "mxGraphModel",
        {
            "dx": str(page["width"]),
            "dy": str(page["height"]),
            "grid": "1" if page.get("grid", True) else "0",
            "gridSize": str(page.get("grid_size", 10)),
            "guides": "1",
            "tooltips": "1",
            "connect": "1",
            "arrows": "1",
            "fold": "1",
            "page": "1",
            "pageScale": "1",
            "pageWidth": str(page["width"]),
            "pageHeight": str(page["height"]),
            "background": str(page.get("background", "#ffffff")),
            "math": "0",
            "shadow": "0",
        },
    )
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", {"id": "0"})
    ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})
    return {"mxfile": mxfile, "root": root}


def _mx_cell(
    root: ET.Element,
    cell_id: str,
    *,
    value: str = "",
    style: str = "",
    parent: str = "1",
    vertex: bool = False,
    edge: bool = False,
    source: str | None = None,
    target: str | None = None,
) -> ET.Element:
    attrib = {"id": str(cell_id), "value": value, "style": style, "parent": parent}
    if vertex:
        attrib["vertex"] = "1"
    if edge:
        attrib["edge"] = "1"
    if source is not None:
        attrib["source"] = str(source)
    if target is not None:
        attrib["target"] = str(target)
    return ET.SubElement(root, "mxCell", attrib)


def add_vertex(
    document: dict[str, Any],
    cell_id: str,
    value: str,
    style: str,
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    parent: str = "1",
    visible: bool | None = None,
    alternate_bounds: tuple[float, float] | None = None,
) -> ET.Element:
    """Add a vertex mxCell."""

    cell = _mx_cell(document["root"], cell_id, value=value, style=style, parent=parent, vertex=True)
    if visible is not None:
        cell.set("visible", "1" if visible else "0")
    ET.SubElement(
        cell,
        "mxGeometry",
        {
            "x": str(round(x, 2)),
            "y": str(round(y, 2)),
            "width": str(round(width, 2)),
            "height": str(round(height, 2)),
            "as": "geometry",
        },
    )
    if alternate_bounds:
        geometry = cell.find("mxGeometry")
        if geometry is not None:
            ET.SubElement(
                geometry,
                "mxRectangle",
                {
                    "width": str(round(alternate_bounds[0], 2)),
                    "height": str(round(alternate_bounds[1], 2)),
                    "as": "alternateBounds",
                },
            )
    return cell


def add_edge(
    document: dict[str, Any],
    edge_id: str,
    source: str,
    target: str,
    value: str = "",
    style: str = "",
    points: list[tuple[float, float]] | None = None,
) -> ET.Element:
    """Add an edge mxCell attached to source and target cells."""

    cell = _mx_cell(document["root"], edge_id, value=value, style=style, edge=True, source=source, target=target)
    geometry = ET.SubElement(cell, "mxGeometry", {"relative": "1", "as": "geometry"})
    if points:
        array = ET.SubElement(geometry, "Array", {"as": "points"})
        for x, y in points:
            ET.SubElement(array, "mxPoint", {"x": str(round(x, 2)), "y": str(round(y, 2))})
    return cell


def add_free_edge(
    document: dict[str, Any],
    edge_id: str,
    source_point: tuple[float, float],
    target_point: tuple[float, float],
    value: str = "",
    style: str = "",
    points: list[tuple[float, float]] | None = None,
) -> ET.Element:
    """Add a fixed-coordinate edge not attached to source/target cells."""

    cell = _mx_cell(document["root"], edge_id, value=value, style=style, edge=True)
    geometry = ET.SubElement(cell, "mxGeometry", {"relative": "1", "as": "geometry"})
    ET.SubElement(
        geometry,
        "mxPoint",
        {"x": str(round(source_point[0], 2)), "y": str(round(source_point[1], 2)), "as": "sourcePoint"},
    )
    ET.SubElement(
        geometry,
        "mxPoint",
        {"x": str(round(target_point[0], 2)), "y": str(round(target_point[1], 2)), "as": "targetPoint"},
    )
    if points:
        array = ET.SubElement(geometry, "Array", {"as": "points"})
        for x, y in points:
            ET.SubElement(array, "mxPoint", {"x": str(round(x, 2)), "y": str(round(y, 2))})
    return cell


def save(document: dict[str, Any], output_path: Path) -> None:
    """Save the draw.io XML file."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    xml_text = ET.tostring(document["mxfile"], encoding="unicode", method="xml")
    output_path.write_text(xml_text, encoding="utf-8")
