from pathlib import Path
from textwrap import dedent

script = r'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
flowchart_generator.py

CSVから、draw.io / diagrams.net 用の .drawio ファイルを生成する。
主目的：
- 主流程を縦一直線に配置する
- if_return 分岐を「右側 YES return / 下側 NO 継続」に固定する
- return から主流程側へ点線を戻す
- Mermaidでは制御しにくい分岐線を draw.io XML で直接制御する

使い方：
    python3 flowchart_generator.py sample_flow.csv output.drawio

CSV形式：
    id,type,text,condition,return_text,yes_label,no_label

type:
    title       : 説明用の上部ボックス
    start       : 開始楕円
    process     : 定義・処理・代入など
    if_return   : 条件分岐。YES側は右にreturn、NO側は下へ継続
    end         : 終了楕円

例：
    id,type,text,condition,return_text,yes_label,no_label
    1,start,開始,,,,
    2,process,"pigpio_start(NULL, NULL)の結果を\npi に格納する",,,,
    3,if_return,,pi < 0,"1を返す\nreturn 1",YES,NO
    4,process,"i2c_open(pi, 1,\nI2C_ADDRESS, 0) の結果を\nu4_handle に格納する",,,,
"""

import argparse
import csv
import html
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
import xml.etree.ElementTree as ET


# =========================
# 版式設定
# =========================
PAGE_DX = "1200"
PAGE_DY = "900"

MAIN_X = 260          # 主流程中心線
START_Y = 80
VERTICAL_GAP = 48

PROCESS_W = 210
PROCESS_H = 74

DECISION_W = 150
DECISION_H = 92

RETURN_W = 150
RETURN_H = 72
RETURN_X_OFFSET = 230

START_W = 100
START_H = 46

TITLE_W = 330
TITLE_H = 86

FONT_SIZE = 14
STROKE_WIDTH = 2

# draw.io style
STYLE_TITLE = (
    f"rounded=0;whiteSpace=wrap;html=1;strokeWidth={STROKE_WIDTH};"
    f"fillColor=#f5f5f5;fontSize=12;align=left;verticalAlign=top;spacing=8;"
)

STYLE_PROCESS = (
    f"shape=process;whiteSpace=wrap;html=1;backgroundOutline=1;"
    f"strokeWidth={STROKE_WIDTH};fontSize={FONT_SIZE};"
)

STYLE_RECT = (
    f"rounded=0;whiteSpace=wrap;html=1;strokeWidth={STROKE_WIDTH};"
    f"fontSize={FONT_SIZE};"
)

STYLE_DECISION = (
    f"rhombus;whiteSpace=wrap;html=1;strokeWidth={STROKE_WIDTH};"
    f"fontSize={FONT_SIZE};"
)

STYLE_START_END = (
    f"ellipse;whiteSpace=wrap;html=1;strokeWidth={STROKE_WIDTH};"
    f"fontSize={FONT_SIZE};"
)

STYLE_EDGE = (
    f"edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;"
    f"jettySize=auto;html=1;endArrow=block;endFill=1;"
    f"strokeWidth={STROKE_WIDTH};fontSize={FONT_SIZE};"
)

STYLE_EDGE_DASHED = (
    f"edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;"
    f"jettySize=auto;html=1;dashed=1;endArrow=block;endFill=1;"
    f"strokeWidth=1;fontSize={FONT_SIZE};"
)


def read_csv(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    required = {"id", "type", "text", "condition", "return_text", "yes_label", "no_label"}
    missing = required - set(rows[0].keys()) if rows else required
    if missing:
        raise ValueError("CSVヘッダが不足しています: " + ", ".join(sorted(missing)))

    clean_rows = []
    for i, row in enumerate(rows, start=1):
        row = {k: (v or "").replace("\\n", "\n") for k, v in row.items()}
        row_type = row["type"].strip()
        if not row_type:
            continue
        row["type"] = row_type
        row["id"] = row["id"].strip() or str(i)
        clean_rows.append(row)
    return clean_rows


def mx_cell(root, cell_id, value="", style="", parent="1", vertex=False, edge=False, source=None, target=None):
    attrib = {"id": str(cell_id), "value": html.escape(value), "style": style, "parent": parent}
    if vertex:
        attrib["vertex"] = "1"
    if edge:
        attrib["edge"] = "1"
    if source is not None:
        attrib["source"] = str(source)
    if target is not None:
        attrib["target"] = str(target)
    return ET.SubElement(root, "mxCell", attrib)


def add_vertex(root, cell_id, value, style, x, y, w, h):
    cell = mx_cell(root, cell_id, value=value, style=style, vertex=True)
    ET.SubElement(
        cell,
        "mxGeometry",
        {"x": str(x), "y": str(y), "width": str(w), "height": str(h), "as": "geometry"},
    )
    return cell


def add_edge(root, edge_id, source, target, value="", style=STYLE_EDGE, points=None):
    cell = mx_cell(root, edge_id, value=value, style=style, edge=True, source=source, target=target)
    geo = ET.SubElement(cell, "mxGeometry", {"relative": "1", "as": "geometry"})
    if points:
        arr = ET.SubElement(geo, "Array", {"as": "points"})
        for x, y in points:
            ET.SubElement(arr, "mxPoint", {"x": str(x), "y": str(y)})
    return cell


def add_free_edge(root, edge_id, source_point, target_point, value="", style=STYLE_EDGE_DASHED, points=None):
    """
    source/target shapeに接続しない固定座標の線。
    returnから主流程線へ戻る点線を安定して描くために使う。
    """
    cell = mx_cell(root, edge_id, value=value, style=style, edge=True)
    geo = ET.SubElement(cell, "mxGeometry", {"relative": "1", "as": "geometry"})
    ET.SubElement(geo, "mxPoint", {"x": str(source_point[0]), "y": str(source_point[1]), "as": "sourcePoint"})
    ET.SubElement(geo, "mxPoint", {"x": str(target_point[0]), "y": str(target_point[1]), "as": "targetPoint"})
    if points:
        arr = ET.SubElement(geo, "Array", {"as": "points"})
        for x, y in points:
            ET.SubElement(arr, "mxPoint", {"x": str(x), "y": str(y)})
    return cell


def shape_size(row_type):
    if row_type == "title":
        return TITLE_W, TITLE_H
    if row_type == "start" or row_type == "end":
        return START_W, START_H
    if row_type == "if_return":
        return DECISION_W, DECISION_H
    return PROCESS_W, PROCESS_H


def shape_style(row_type):
    if row_type == "title":
        return STYLE_TITLE
    if row_type == "start" or row_type == "end":
        return STYLE_START_END
    if row_type == "if_return":
        return STYLE_DECISION
    return STYLE_PROCESS


def node_text(row):
    if row["type"] == "if_return":
        return row["condition"]
    return row["text"]


def calc_positions(rows):
    """
    主流程の各ノード位置を計算する。
    if_return の return box は右側に追加配置する。
    """
    positions = {}
    y = START_Y

    for row in rows:
        row_type = row["type"]
        w, h = shape_size(row_type)
        x = MAIN_X - w // 2

        if row_type == "title":
            # title は左上寄り、次の流程と少し離す
            x = MAIN_X - TITLE_W // 2
            positions[row["id"]] = {"x": x, "y": y, "w": w, "h": h}
            y += h + VERTICAL_GAP
            continue

        positions[row["id"]] = {"x": x, "y": y, "w": w, "h": h}

        if row_type == "if_return":
            ret_id = f'{row["id"]}_return'
            ret_x = MAIN_X + RETURN_X_OFFSET
            ret_y = y + DECISION_H // 2 - RETURN_H // 2
            positions[ret_id] = {"x": ret_x, "y": ret_y, "w": RETURN_W, "h": RETURN_H}
            y += h + VERTICAL_GAP + 10
        else:
            y += h + VERTICAL_GAP

    return positions


def generate_drawio(rows, output_path: Path):
    positions = calc_positions(rows)

    mxfile = ET.Element(
        "mxfile",
        {
            "host": "app.diagrams.net",
            "modified": datetime.now(timezone.utc).isoformat(),
            "agent": "flowchart_generator.py",
            "version": "24.7.17",
            "type": "device",
        },
    )

    diagram = ET.SubElement(mxfile, "diagram", {"name": "Page-1", "id": uuid.uuid4().hex[:12]})
    model = ET.SubElement(
        diagram,
        "mxGraphModel",
        {
            "dx": PAGE_DX,
            "dy": PAGE_DY,
            "grid": "1",
            "gridSize": "10",
            "guides": "1",
            "tooltips": "1",
            "connect": "1",
            "arrows": "1",
            "fold": "1",
            "page": "1",
            "pageScale": "1",
            "pageWidth": "827",
            "pageHeight": "1169",
            "math": "0",
            "shadow": "0",
        },
    )

    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", {"id": "0"})
    ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})

    # ノード作成
    for row in rows:
        pos = positions[row["id"]]
        add_vertex(
            root,
            row["id"],
            node_text(row),
            shape_style(row["type"]),
            pos["x"], pos["y"], pos["w"], pos["h"]
        )

        if row["type"] == "if_return":
            ret_id = f'{row["id"]}_return'
            ret_pos = positions[ret_id]
            ret_text = row["return_text"] or "1を返す\nreturn 1"
            add_vertex(
                root,
                ret_id,
                ret_text,
                STYLE_RECT,
                ret_pos["x"], ret_pos["y"], ret_pos["w"], ret_pos["h"]
            )

    # 主流程連線 + 分岐連線
    edge_count = 1
    visible_rows = [r for r in rows if r["type"] != "title"]

    for idx, row in enumerate(visible_rows[:-1]):
        next_row = visible_rows[idx + 1]
        row_type = row["type"]

        if row_type == "if_return":
            dec_pos = positions[row["id"]]
            ret_id = f'{row["id"]}_return'
            ret_pos = positions[ret_id]
            next_pos = positions[next_row["id"]]

            # YES: 判断の右側から出て、右側 return box に入る
            yes_label = row["yes_label"] or "YES"
            yes_mid_x = dec_pos["x"] + dec_pos["w"] + 40
            yes_mid_y = dec_pos["y"] + dec_pos["h"] // 2
            ret_top_y = ret_pos["y"] - 16

            add_edge(
                root,
                f"e{edge_count}",
                row["id"],
                ret_id,
                value=yes_label,
                style=STYLE_EDGE,
                points=[(yes_mid_x, yes_mid_y), (yes_mid_x, ret_top_y)],
            )
            edge_count += 1

            # NO: 判断の下側から主流程に進む
            no_label = row["no_label"] or "NO"
            add_edge(
                root,
                f"e{edge_count}",
                row["id"],
                next_row["id"],
                value=no_label,
                style=STYLE_EDGE,
                points=[(MAIN_X, dec_pos["y"] + dec_pos["h"] + 18)],
            )
            edge_count += 1

            # return から主流程線へ点線で戻す
            # スクリーンショットのような「右側return→点線で主線へ戻る」見た目用。
            dashed_y = max(ret_pos["y"] + ret_pos["h"] + 22, next_pos["y"] - 24)
            source_point = (ret_pos["x"] + ret_pos["w"] // 2, ret_pos["y"] + ret_pos["h"])
            target_point = (MAIN_X, dashed_y)
            points = [(ret_pos["x"] + ret_pos["w"] // 2, dashed_y)]
            add_free_edge(
                root,
                f"e{edge_count}",
                source_point=source_point,
                target_point=target_point,
                value="",
                style=STYLE_EDGE_DASHED,
                points=points,
            )
            edge_count += 1

        else:
            # titleからstartへは線を引かない。start以降は普通に連結する。
            if row_type == "title":
                continue

            add_edge(root, f"e{edge_count}", row["id"], next_row["id"], value="", style=STYLE_EDGE)
            edge_count += 1

    xml_text = ET.tostring(mxfile, encoding="unicode", method="xml")
    output_path.write_text(xml_text, encoding="utf-8")
    return output_path


def main():
    parser = argparse.ArgumentParser(description="CSVからdraw.io用フローチャートを生成する")
    parser.add_argument("input_csv", type=Path, help="入力CSV")
    parser.add_argument("output_drawio", type=Path, help="出力.drawio")
    args = parser.parse_args()

    try:
        rows = read_csv(args.input_csv)
        generate_drawio(rows, args.output_drawio)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    print(f"created: {args.output_drawio}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''

sample_csv = '''id,type,text,condition,return_text,yes_label,no_label
t1,title,"main\\nBMP180から温度、気圧、標高を取得し、結果を出力する。\\n引数 void\\n戻り値 int 0 正常値 / int 1 エラー値",,,,
s1,start,開始,,,,
p1,process,"pigpio_start(NULL, NULL)の結果を\\ns4_pi に格納する",,,,
d1,if_return,,s4_pi < 0,"1を返す\\nreturn 1",YES,NO
p2,process,"i2c_open(s4_pi, I2C_BUS_ID,\\nI2C_ADDRESS, 0) の結果を\\ns4_handle に格納する",,,,
d2,if_return,,s4_handle < 0,"pigpio_stopで\\n接続を終了する\\n1を返す\\nreturn 1",YES,NO
p3,process,"calibration data を読み込む\\nREG_AC1_MSB から REG_MD_MSB まで\\n2byteずつ読み込む",,,,
p4,process,"温度センサーをオンにする\\nREG_CONTROL に CMD_TEMPERATURE を送信する",,,,
p5,process,"温度、気圧、標高を算出し\\nprintfで出力する",,,,
p6,process,"i2c_close で\\nBMP180とのi2c接続を終了する",,,,
p7,process,"pigpio_stopで\\n接続を終了する",,,,
p8,process,"0を返す\\nreturn 0",,,,
e1,end,終了,,,,
'''

base = Path('/mnt/data')
script_path = base / 'flowchart_generator.py'
csv_path = base / 'sample_flow.csv'
drawio_path = base / 'sample_output.drawio'

script_path.write_text(script, encoding='utf-8')
csv_path.write_text(sample_csv, encoding='utf-8')

# run script to create sample drawio
import subprocess, sys
res = subprocess.run([sys.executable, str(script_path), str(csv_path), str(drawio_path)], capture_output=True, text=True)
print(res.stdout)
print(res.stderr)
print(f"files:\n{script_path}\n{csv_path}\n{drawio_path}")