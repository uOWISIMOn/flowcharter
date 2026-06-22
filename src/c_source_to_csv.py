"""Heuristic C source to Flowcharter CSV converter.

This is intentionally lightweight. It extracts school-report style macros,
function comments, and a compact MVP flow from a C file.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FunctionInfo:
    return_type: str
    name: str
    params: str
    brief: str
    retval: str
    body: str
    body_start_line: int


@dataclass(frozen=True)
class SourceLine:
    line_no: int
    raw: str


@dataclass(frozen=True)
class FlowStatement:
    node_type: str
    text: str


@dataclass(frozen=True)
class IfBranch:
    condition: str
    then_lines: list[SourceLine]
    else_lines: list[SourceLine]


@dataclass(frozen=True)
class StructMember:
    struct: str
    role: str
    member_type: str
    member_name: str
    member_role: str


DEFINE_RE = re.compile(r"^\s*#define\s+(\w+)\s+\(?([^)\/]+)\)?\s*(?:/\*\s*(.*?)\s*\*/)?")
FUNCTION_RE = re.compile(
    r"(?P<return>[A-Za-z_]\w*(?:\s*\*)?)\s+"
    r"(?P<name>[A-Za-z_]\w*)\s*"
    r"\((?P<params>[^)]*)\)\s*\{",
    re.DOTALL,
)

DECLARATION_RE = re.compile(
    r"^(?P<type>"
    r"(?:(?:static|extern|register|auto|const|volatile)\s+)*"
    r"(?:(?:signed|unsigned)\s+)?"
    r"(?:(?:long|short)\s+)*"
    r"(?:void|char|int|float|double|bool|_Bool|size_t|ssize_t|signed|unsigned|long|short|"
    r"struct\s+[A-Za-z_]\w*|union\s+[A-Za-z_]\w*|enum\s+[A-Za-z_]\w*|"
    r"[A-Z][A-Za-z0-9_]*|[A-Za-z_]\w*_t)"
    r")(?:(?P<pointer>\s*\*+)\s*|\s+)(?P<rest>.+)$"
)

TERMINATION_CALL_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:"
    r"fclose|"
    r"(?:close|stop|shutdown|disconnect|release|free|destroy|deinit|cleanup)(?:_[A-Za-z0-9_]+)?|"
    r"[A-Za-z_][A-Za-z0-9_]*_(?:close|stop|shutdown|disconnect|release|free|destroy|deinit|cleanup)"
    r")(?![A-Za-z0-9_])",
    re.IGNORECASE,
)

TERMINATION_TEXT_MARKERS = (
    "接続を終了",
    "接続終了",
    "リソースを解放",
    "メモリを解放",
    "後始末",
    "クリーンアップ",
    "終了準備",
    "終了処理",
)


def convert(source_path: Path, input_dir: Path) -> None:
    """Generate macros.csv, functions.csv, and flows.csv from one C source file."""

    text = source_path.read_text(encoding="utf-8-sig")
    input_dir.mkdir(parents=True, exist_ok=True)
    functions = _extract_functions(text)
    structures = _extract_structs(text)
    _write_macros(input_dir / "macros.csv", _extract_macros(text))
    _write_structs(input_dir / "structs.csv", structures)
    _write_functions(input_dir / "functions.csv", functions)
    _write_flows(input_dir / "flows.csv", functions, {row.struct for row in structures})


def _extract_macros(text: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    section = "マクロ"
    in_macro_block = False

    for line in text.splitlines():
        comment = re.search(r"/\*\s*(.*?)\s*\*/", line)
        if comment and "#define" not in line:
            label = comment.group(1).strip()
            if label == "オブジェクト形式マクロ定義":
                in_macro_block = True
                continue
            if in_macro_block and not label.startswith(("プロトタイプ", "=", "@")):
                section = label
                continue

        match = DEFINE_RE.match(line)
        if not match:
            continue
        name, value, meaning = match.groups()
        rows.append(
            {
                "section": section,
                "name": name,
                "value": value.strip(),
                "meaning": (meaning or section).strip(),
            }
        )

    return rows


def _extract_structs(text: str) -> list[StructMember]:
    rows: list[StructMember] = []
    pattern = re.compile(r"typedef\s+struct\s*(?:[A-Za-z_]\w*)?\s*\{(?P<body>.*?)\}\s*(?P<name>[A-Za-z_]\w*)\s*;", re.DOTALL)
    for match in pattern.finditer(text):
        struct_name = match.group("name").strip()
        role = _guess_struct_role(struct_name)
        for line in match.group("body").splitlines():
            member = _parse_struct_member(line)
            if not member:
                continue
            member_type, member_name = member
            rows.append(
                StructMember(
                    struct=struct_name,
                    role=role,
                    member_type=member_type,
                    member_name=member_name,
                    member_role=_guess_member_role(member_name),
                )
            )
    return rows


def _parse_struct_member(line: str) -> tuple[str, str] | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("/*"):
        return None
    stripped = re.sub(r"/\*.*?\*/", "", stripped).strip()
    match = re.match(
        r"(?P<type>(?:const\s+)?[A-Za-z_]\w*(?:\s*\*)?)\s+"
        r"(?P<name>[A-Za-z_]\w*(?:\[[^\]]+\])?)\s*;",
        stripped,
    )
    if not match:
        return None
    return " ".join(match.group("type").split()), match.group("name").strip()


def _guess_struct_role(struct_name: str) -> str:
    roles = {
        "ST_CALI": "BMP180の補正用キャリブレーションデータを表わす",
        "ST_RESULT": "温度・気圧・標高の計算結果を表わす",
        "ST_CALC": "温度・気圧の計算で使用する中間値を表わす",
        "ST_READ": "BMP180から読み出した3byteデータを表わす",
        "ST_INIT_FLOW": "LCD初期化コマンドと待ち時間を表わす",
    }
    if struct_name in roles:
        return roles[struct_name]
    return f"{struct_name}の情報を表わす"


def _guess_member_role(member_name: str) -> str:
    base = re.sub(r"\[[^\]]+\]$", "", member_name)
    if match := re.search(r"cali_([a-z]+\d*)$", base):
        return f"補正係数{match.group(1).upper()}"

    direct_roles = {
        "s8_temperature": "温度",
        "s8_pressure": "気圧",
        "dl_altitude": "標高",
        "u1_msb": "上位バイト",
        "u1_lsb": "下位バイト",
        "u1_xlsb": "拡張下位バイト",
        "u1_command": "送信コマンド",
        "dl_wait_time": "待ち時間",
    }
    if base in direct_roles:
        return direct_roles[base]

    normalized = re.sub(r"^(?:[su]\d|dl)_", "", base)
    if re.match(r"[xbu]\d+$", normalized):
        return f"計算用中間値{normalized.upper()}"
    if normalized.endswith("flag"):
        return "フラグ値"
    return normalized


def _extract_functions(text: str) -> list[FunctionInfo]:
    functions: list[FunctionInfo] = []
    for match in FUNCTION_RE.finditer(text):
        name = match.group("name")
        if name in {"if", "for", "while", "switch"}:
            continue
        body_start = match.end()
        body_end = _find_matching_brace(text, body_start - 1)
        if body_end < 0:
            continue
        comment = _nearest_comment_before(text, match.start())
        functions.append(
            FunctionInfo(
                return_type=" ".join(match.group("return").split()),
                name=name,
                params=_extract_params(comment, match.group("params")),
                brief=_extract_comment_field(comment, "brief") or f"{_call_action_summary(name, [])}。",
                retval=_extract_retval(comment, match.group("return")),
                body=text[body_start:body_end],
                body_start_line=text[:body_start].count("\n") + 1,
            )
        )
    return functions


def _nearest_comment_before(text: str, function_start: int) -> str:
    comments = list(re.finditer(r"/\*.*?\*/", text[:function_start], re.DOTALL))
    if not comments:
        return ""
    last = comments[-1]
    between = text[last.end() : function_start]
    return last.group(0) if between.strip() == "" else ""


def _find_matching_brace(text: str, open_brace_index: int) -> int:
    depth = 0
    for index in range(open_brace_index, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
    return -1


def _extract_comment_field(comment: str, field: str) -> str:
    match = re.search(rf"@\s*{field}\s+(.*)", comment)
    return match.group(1).strip() if match else ""


def _extract_retval(comment: str, return_type: str) -> str:
    lines = comment.splitlines()
    values: list[str] = []
    capture = False
    for raw in lines:
        line = raw.strip().lstrip("*").strip()
        if not line or line.startswith("="):
            continue
        if line.startswith("@retval"):
            capture = True
            values.append(line.replace("@retval", "", 1).strip())
        elif capture and not line.startswith("@"):
            values.append(line)
        elif capture and line.startswith("@"):
            break
    return "\\n".join(values) if values else return_type.strip()


def _extract_params(comment: str, signature_params: str) -> str:
    params = _split_signature_params(signature_params)
    if not params or params == ["void"]:
        return "void"

    descriptions = _extract_param_descriptions(comment)
    rows = []
    for param in params:
        name = _param_name(param)
        description = descriptions.get(name, "")
        if not description and name.startswith("s4_") and name[3:] in descriptions:
            description = descriptions[name[3:]]
        if not description:
            description = _guess_param_description(name)
        rows.append(f"{param}\t{description}")
    return "\\n".join(rows)


def _split_signature_params(signature_params: str) -> list[str]:
    compact = " ".join(signature_params.split())
    if not compact or compact == "void":
        return ["void"]
    return [part.strip() for part in compact.split(",") if part.strip()]


def _extract_param_descriptions(comment: str) -> dict[str, str]:
    descriptions: dict[str, str] = {}
    capture = False
    for raw in comment.splitlines():
        line = raw.strip().lstrip("*").strip()
        if not line or line.startswith("="):
            continue
        if line.startswith("@retval"):
            break
        if line.startswith("@param"):
            capture = True
            line = line.replace("@param", "", 1).strip()
        elif not capture or line.startswith("@"):
            continue

        decl, description = _split_param_comment_line(line)
        name = _param_name(decl)
        if name:
            descriptions[name] = description
    return descriptions


def _split_param_comment_line(line: str) -> tuple[str, str]:
    parts = re.split(r"\t+|\s{2,}", line, maxsplit=1)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return line.strip(), ""


def _param_name(param: str) -> str:
    matches = re.findall(r"[A-Za-z_]\w*", param.replace("*", " "))
    return matches[-1] if matches else ""


def _guess_param_description(name: str) -> str:
    if name in {"pi", "s4_pi"}:
        return "pigpio_startの戻り値"
    if "lcd" in name and "handle" in name:
        return "LCDのI2Cハンドル"
    if "bmp" in name and "handle" in name:
        return "BMP180のI2Cハンドル"
    if name.endswith("handle"):
        return "i2c_openの戻り値"
    if name == "st_cali":
        return "補正用キャリブレーションデータ"
    if name == "st_result":
        return "温度・気圧・標高の計算結果"
    if name == "st_init_flow":
        return "LCD初期化流れの先頭アドレス"
    if name == "family_name":
        return "LCDに表示する苗字の文字列"
    if name == "first_name":
        return "LCDに表示する名前の文字列"
    if name == "user_gpio":
        return "スイッチのBCM番号"
    if name == "edge":
        return "検出したエッジの種類"
    if name == "tick":
        return "bootからの経過時間[us]"
    if name == "u4_off_flag":
        return "終了フラグを指すポインタ"
    return f"{name}の値" if name else ""


def _write_macros(path: Path, rows: list[dict[str, str]]) -> None:
    _write_csv(path, ["section", "name", "value", "meaning"], rows)


def _write_structs(path: Path, rows: list[StructMember]) -> None:
    _write_csv(
        path,
        ["struct", "role", "member_type", "member_name", "member_role"],
        [
            {
                "struct": row.struct,
                "role": row.role,
                "member_type": row.member_type,
                "member_name": row.member_name,
                "member_role": row.member_role,
            }
            for row in rows
        ],
    )


def _write_functions(path: Path, functions: list[FunctionInfo]) -> None:
    rows = []
    for index, function in enumerate(functions):
        rows.append(
            {
                "function": function.name,
                "title": function.name,
                "brief": function.brief,
                "param": function.params,
                "retval": function.retval,
                "x": str(240 + index * 4300),
                "y": "1250",
            }
        )
    _write_csv(path, ["function", "title", "brief", "param", "retval", "x", "y"], rows)


def _write_flows(path: Path, functions: list[FunctionInfo], structure_names: set[str]) -> None:
    rows: list[dict[str, str]] = []
    function_summaries = {
        function.name: function.brief.rstrip("。. ")
        for function in functions
        if function.brief.strip()
    }
    for function in functions:
        rows.extend(_function_flow(function, function_summaries, structure_names))
    _write_csv(path, ["id", "function", "type", "text", "condition", "return_text", "yes_label", "no_label"], rows)


def _remove_multiline_block_comments(text: str) -> str:
    """Remove multi-line comments while preserving source line numbers."""

    def replace(match: re.Match[str]) -> str:
        value = match.group(0)
        return "\n" * value.count("\n") if "\n" in value else value

    return re.sub(r"/\*.*?\*/", replace, text, flags=re.DOTALL)


def _function_flow(
    function: FunctionInfo,
    function_summaries: dict[str, str],
    structure_names: set[str],
) -> list[dict[str, str]]:
    rows = [_node(f"{function.name}_start", function.name, "start", "開始")]
    body = _remove_multiline_block_comments(function.body)
    lines = [
        SourceLine(function.body_start_line + index, raw)
        for index, raw in enumerate(body.splitlines())
    ]
    index = 0
    node_index = 1
    pending_loop_ends: dict[int, list[tuple[str, str]]] = {}

    while index < len(lines):
        for node_type, text in pending_loop_ends.pop(index, []):
            rows.append(_node(f"{function.name}_{node_type}{node_index}", function.name, node_type, text))
            node_index += 1

        source_line = lines[index]
        code, comment = _split_code_comment(source_line.raw)
        code = _normalize_code_line(code)

        if _skip_code_line(code):
            index += 1
            continue

        aggregate = _aggregate_initializer(lines, index, code, comment, structure_names)
        if aggregate:
            statement, next_index = aggregate
            rows.append(
                _node(
                    f"{function.name}_p{node_index}",
                    function.name,
                    statement.node_type,
                    statement.text,
                )
            )
            node_index += 1
            index = next_index
            continue

        if _is_for_line(code):
            start, check, step = _for_parts(code)
            if start:
                statement = _describe_statement(
                    start,
                    function_summaries=function_summaries,
                    structure_names=structure_names,
                )
                rows.append(
                    _node(
                        f"{function.name}_p{node_index}",
                        function.name,
                        statement.node_type,
                        statement.text,
                    )
                )
                node_index += 1
            rows.append(
                _node(
                    f"{function.name}_for_start{node_index}",
                    function.name,
                    "for_start",
                    _describe_for_condition(check),
                )
            )
            block_end = _find_line_block_end(lines, index)
            if step:
                statement = _describe_statement(
                    step,
                    function_summaries=function_summaries,
                    structure_names=structure_names,
                )
                pending_loop_ends.setdefault(block_end, []).append((statement.node_type, statement.text))
            pending_loop_ends.setdefault(block_end, []).append(("for_end", ""))
            node_index += 1
            index += 1
            continue

        if _is_while_line(code):
            rows.append(
                _node(
                    f"{function.name}_while_start{node_index}",
                    function.name,
                    "while_start",
                    _describe_while(code),
                )
            )
            block_end = _find_line_block_end(lines, index)
            pending_loop_ends.setdefault(block_end, []).append(("while_end", ""))
            node_index += 1
            index += 1
            continue

        if _is_if_line(code):
            block_end = _find_line_block_end(lines, index)
            return_lines = _return_block_lines(lines[index + 1 : block_end])
            condition_text = _describe_condition(code, comment)
            call_before_if = _if_call_process_and_condition(code, comment, function_summaries)
            if call_before_if:
                call_statement, condition_text = call_before_if
                rows.append(
                    _node(
                        f"{function.name}_p{node_index}",
                        function.name,
                        call_statement.node_type,
                        call_statement.text,
                    )
                )
                node_index += 1
            if return_lines:
                rows.append(
                    _if_return(
                        f"{function.name}_d{node_index}",
                        function.name,
                        condition_text,
                        "\\n".join(
                            _describe_source_line(line, function_summaries, structure_names).text
                            for line in return_lines
                        ),
                    )
                )
                node_index += 1
                index = max(block_end, index + 1)
                continue
            rows.append(
                _if_check(
                    f"{function.name}_d{node_index}",
                    function.name,
                    condition_text,
                )
            )
            node_index += 1
            then_lines, else_lines = _if_else_block_lines(lines, index, block_end)
            else_if = _else_if_branch(else_lines)
            if then_lines or else_lines:
                for branch_line in then_lines:
                    statement = _describe_source_line(branch_line, function_summaries, structure_names)
                    rows.append(
                        _node(
                            f"{function.name}_yes{node_index}",
                            function.name,
                            _branch_node_type("yes", statement.node_type),
                            statement.text,
                        )
                    )
                    node_index += 1
                if else_if:
                    rows.append(
                        _if_check(
                            f"{function.name}_no_d{node_index}",
                            function.name,
                            else_if.condition,
                            node_type="if_no_check",
                        )
                    )
                    node_index += 1
                    for branch_line in else_if.then_lines:
                        statement = _describe_source_line(branch_line, function_summaries, structure_names)
                        rows.append(
                            _node(
                                f"{function.name}_no_yes{node_index}",
                                function.name,
                                _nested_branch_node_type("no_yes", statement.node_type),
                                statement.text,
                            )
                        )
                        node_index += 1
                    for branch_line in else_if.else_lines:
                        statement = _describe_source_line(branch_line, function_summaries, structure_names)
                        rows.append(
                            _node(
                                f"{function.name}_no_no{node_index}",
                                function.name,
                                _nested_branch_node_type("no_no", statement.node_type),
                                statement.text,
                            )
                        )
                        node_index += 1
                else:
                    for branch_line in else_lines:
                        statement = _describe_source_line(branch_line, function_summaries, structure_names)
                        rows.append(
                            _node(
                                f"{function.name}_no{node_index}",
                                function.name,
                                _branch_node_type("no", statement.node_type),
                                statement.text,
                            )
                        )
                        node_index += 1
                index = max(block_end, index + 1)
                continue
            index += 1
            continue

        statement = _describe_statement(code, comment, function_summaries, structure_names)
        rows.append(_node(f"{function.name}_p{node_index}", function.name, statement.node_type, statement.text))
        node_index += 1
        index += 1

    for position in sorted(pending_loop_ends):
        for node_type, text in pending_loop_ends[position]:
            rows.append(_node(f"{function.name}_{node_type}{node_index}", function.name, node_type, text))
            node_index += 1

    rows.append(_node(f"{function.name}_end", function.name, "end", "終了"))
    if function.name == "main":
        rows = _tag_main_sections(rows)
    return rows


def _branch_node_type(branch: str, statement_type: str) -> str:
    if statement_type == "predefined_process":
        return f"if_{branch}_predefined_process"
    return f"if_{branch}_process"


def _nested_branch_node_type(branch: str, statement_type: str) -> str:
    if statement_type == "predefined_process":
        return f"if_{branch}_predefined_process"
    return f"if_{branch}_process"


def _tag_main_sections(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Insert structural section markers used by the layout engine."""

    result: list[dict[str, str]] = []
    section = ""
    while_depth = 0

    for row in rows:
        node_type = row.get("type", "").strip()
        if node_type == "start":
            result.append(row)
            continue
        if node_type == "end":
            if section != "終了操作":
                result.append(_node("main_title_end", "main", "title", "終了操作"))
            result.append(row)
            continue

        next_section = section
        if section == "終了操作":
            next_section = section
        elif _is_termination_row(row):
            next_section = "終了操作"
        elif _is_main_declaration_row(row) and section in {"", "宣言"}:
            next_section = "宣言"
        elif node_type == "while_start":
            next_section = "主要操作"
            while_depth += 1
        elif while_depth > 0:
            next_section = "主要操作"
            if node_type == "while_end":
                while_depth -= 1
        elif section in {"", "宣言"}:
            next_section = "初期化"

        if next_section != section:
            result.append(_node(f"main_title_{_section_id(next_section)}", "main", "title", next_section))
            section = next_section
        result.append(row)

    return result


def _section_id(section: str) -> str:
    return {
        "宣言": "declaration",
        "初期化": "initialization",
        "主要操作": "main_operation",
        "終了操作": "termination",
    }.get(section, "section")


def _is_main_declaration_row(row: dict[str, str]) -> bool:
    if row.get("type", "").strip() != "process":
        return False
    text = row.get("text", "")
    if any(marker in text for marker in ("定義する", "型の変数", "型の配列", "構造体配列")):
        return True
    first_line = text.splitlines()[0] if text else ""
    return bool(re.match(r"^(?:char|int|float|double|long|short|S\d|U\d|DL)\b", first_line))


def _is_termination_row(row: dict[str, str]) -> bool:
    """Return true at the first explicit end-of-process preparation step."""

    if row.get("type", "").strip() == "return":
        return True
    text = row.get("text", "")
    return bool(TERMINATION_CALL_RE.search(text)) or any(marker in text for marker in TERMINATION_TEXT_MARKERS)


def _split_code_comment(raw: str) -> tuple[str, str]:
    line = raw.strip()
    comments = [match.strip() for match in re.findall(r"/\*(.*?)\*/", line) if match.strip()]
    line = re.sub(r"/\*.*?\*/", " ", line)
    if "//" in line:
        line, trailing_comment = line.split("//", 1)
        if trailing_comment.strip():
            comments.append(trailing_comment.strip())
    code = line.strip()
    return code, " ".join(comments) if code else ""


def _normalize_code_line(code: str) -> str:
    code = code.strip()
    while code.startswith("}"):
        code = code[1:].strip()
    if code.startswith("else"):
        code = code[4:].strip()
    return code.strip()


def _skip_code_line(code: str) -> bool:
    if not code:
        return True
    compact = re.sub(r"[\s{};]", "", code)
    if not compact or compact in {"else", "DONOTHING"}:
        return True
    return False


def _is_if_line(code: str) -> bool:
    return code.startswith("if")


def _is_for_line(code: str) -> bool:
    return code.startswith("for")


def _is_while_line(code: str) -> bool:
    return code.startswith("while")


def _find_line_block_end(lines: list[SourceLine], start_index: int) -> int:
    depth = 0
    seen_open = False
    for index in range(start_index, len(lines)):
        code, _ = _split_code_comment(lines[index].raw)
        depth += code.count("{")
        if "{" in code:
            seen_open = True
        depth -= code.count("}")
        if seen_open and depth <= 0:
            return index + 1
    return start_index + 1


def _return_block_lines(lines: list[SourceLine]) -> list[SourceLine]:
    result: list[SourceLine] = []
    has_return = False
    for line in lines:
        code, _ = _split_code_comment(line.raw)
        code = _normalize_code_line(code)
        if _skip_code_line(code):
            continue
        result.append(line)
        if "return" in code:
            has_return = True
    return result if has_return else []


def _aggregate_initializer(
    lines: list[SourceLine],
    start_index: int,
    code: str,
    comment: str,
    structure_names: set[str],
) -> tuple[FlowStatement, int] | None:
    statement = code.strip().rstrip(";").strip()
    match = re.match(
        r"^(?P<type>[A-Z][A-Za-z0-9_]*)\s+(?P<name>[A-Za-z_]\w*(?:\s*\[[^\]]*\])?)\s*=\s*\{\s*$",
        statement,
    )
    if not match:
        return None

    depth = code.count("{") - code.count("}")
    index = start_index + 1
    entries: list[str] = []
    while index < len(lines) and depth > 0:
        next_code, next_comment = _split_code_comment(lines[index].raw)
        entry = _initializer_entry_text(next_code, next_comment)
        if entry:
            entries.append(entry)
        depth += next_code.count("{") - next_code.count("}")
        index += 1

    type_name = match.group("type")
    name = match.group("name")
    clean_name = name.replace("[]", "")
    is_structure = type_name in structure_names or type_name.startswith("ST_")
    is_array = "[" in name
    suffix = (
        "構造体配列"
        if is_structure and is_array
        else "構造体変数"
        if is_structure
        else "配列"
        if is_array
        else "変数"
    )
    text = f"{type_name}型の{suffix}\\n{clean_name} を定義する"
    if entries:
        text += "\\n初期化内容\\n{\\n" + "\\n".join(entries) + "\\n};"
    if comment:
        text = f"{comment}を格納する{text}"
    return FlowStatement("process", text), index


def _initializer_entry_text(code: str, comment: str) -> str:
    statement = code.strip().rstrip(";").strip()
    if not re.match(r"^\{.*\},?$", statement):
        return ""
    label = comment.strip()
    if label.startswith("↑"):
        label = ""
    prefix = f"/* {label} */" if label else ""
    return f"{prefix}{statement}"


def _if_else_block_lines(
    lines: list[SourceLine],
    start_index: int,
    block_end: int,
) -> tuple[list[SourceLine], list[SourceLine]]:
    then_lines: list[SourceLine] = []
    else_lines: list[SourceLine] = []
    active = then_lines

    for line in lines[start_index + 1 : block_end]:
        if "else" in line.raw:
            already_in_else = active is else_lines
            active = else_lines
            code, _ = _split_code_comment(line.raw)
            code = _normalize_code_line(code)
            if _is_if_line(code):
                active.append(line)
            elif already_in_else:
                active.append(line)
            continue

        code, _ = _split_code_comment(line.raw)
        code = _normalize_code_line(code)
        if _skip_code_line(code):
            continue
        active.append(line)

    return then_lines, else_lines


def _else_if_branch(else_lines: list[SourceLine]) -> IfBranch | None:
    if not else_lines:
        return None

    first_code, first_comment = _split_code_comment(else_lines[0].raw)
    first_code = _normalize_code_line(first_code)
    if not _is_if_line(first_code):
        return None

    condition = _describe_condition(first_code, first_comment)
    then_lines: list[SourceLine] = []
    nested_else_lines: list[SourceLine] = []
    active = then_lines

    for line in else_lines[1:]:
        if "else" in line.raw:
            active = nested_else_lines
            continue
        code, _ = _split_code_comment(line.raw)
        code = _normalize_code_line(code)
        if _skip_code_line(code):
            continue
        active.append(line)

    return IfBranch(condition, then_lines, nested_else_lines)


def _describe_source_line(
    source_line: SourceLine,
    function_summaries: dict[str, str] | None = None,
    structure_names: set[str] | None = None,
) -> FlowStatement:
    code, comment = _split_code_comment(source_line.raw)
    code = _normalize_code_line(code)
    return _describe_statement(code, comment, function_summaries, structure_names)


def _describe_condition(code: str, comment: str = "") -> str:
    condition = _extract_parenthesized(code, "if") or _clean_statement(code)
    text = f"{condition} であるか"
    return _append_comment(text, comment)


def _if_call_process_and_condition(
    code: str,
    comment: str,
    function_summaries: dict[str, str] | None = None,
) -> tuple[FlowStatement, str] | None:
    condition = _strip_outer_parentheses(_extract_parenthesized(code, "if") or "")
    if not condition:
        return None

    assignment = re.match(
        r"^\(?\s*(?P<left>[A-Za-z_][A-Za-z0-9_.>\-\[\]]*)\s*=\s*(?P<right>.+?)\s*\)?\s*(?P<op><=|>=|==|!=|<|>)\s*(?P<rhs>.+)$",
        condition,
    )
    if assignment:
        left = assignment.group("left").strip()
        right = assignment.group("right").strip()
        call_name = _called_function(right)
        if call_name:
            process_text = _append_comment(
                _describe_call_assignment(left, right, call_name, function_summaries),
                comment,
            )
            condition_text = f"{left} {assignment.group('op')} {assignment.group('rhs').strip()} であるか"
            return FlowStatement("predefined_process", process_text), condition_text

    comparison = re.match(
        r"^(?P<call>[A-Za-z_][A-Za-z0-9_]*\s*\(.*\))\s*(?P<op><=|>=|==|!=|<|>)\s*(?P<rhs>.+)$",
        condition,
    )
    if comparison:
        call_expr = comparison.group("call").strip()
        call_name = _called_function(call_expr)
        if call_name:
            process_text = _append_comment(
                _describe_call_statement(call_expr, call_name, function_summaries),
                comment,
            )
            condition_text = f"{call_name}の戻り値 {comparison.group('op')} {comparison.group('rhs').strip()} であるか"
            return FlowStatement("predefined_process", process_text), condition_text

    return None


def _strip_outer_parentheses(text: str) -> str:
    result = text.strip()
    while result.startswith("(") and result.endswith(")") and _outer_parentheses_wrap(result):
        result = result[1:-1].strip()
    return result


def _outer_parentheses_wrap(text: str) -> bool:
    depth = 0
    for index, char in enumerate(text):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0 and index != len(text) - 1:
                return False
    return depth == 0


def _describe_for(code: str) -> str:
    _, check, _ = _for_parts(code)
    return _describe_for_condition(check)


def _for_parts(code: str) -> tuple[str, str, str]:
    condition = _extract_parenthesized(code, "for")
    parts = [part.strip() for part in condition.split(";")] if condition else []
    if len(parts) == 3:
        return parts[0], parts[1], parts[2]
    return "", "", ""


def _describe_for_condition(check: str) -> str:
    if check:
        return f"{check} の間\n繰り返し処理を行う"
    return "条件を満たす間\n繰り返し処理を行う"


def _describe_while(code: str) -> str:
    condition = _extract_parenthesized(code, "while")
    if condition:
        return f"{condition} の間\\n繰り返し処理を行う"
    return "条件を満たす間\\n繰り返し処理を行う"


def _describe_statement(
    code: str,
    comment: str = "",
    function_summaries: dict[str, str] | None = None,
    structure_names: set[str] | None = None,
) -> FlowStatement:
    statement = _clean_statement(code)
    if not statement:
        return FlowStatement("process", "")

    if statement.startswith("return"):
        value = statement.replace("return", "", 1).strip()
        text = f"{value}を返す\\nreturn {value}" if value else "処理を終了して戻る"
        return FlowStatement("return", text)

    declaration = _describe_declaration(statement, comment, structure_names)
    if declaration:
        return FlowStatement("process", declaration)

    augmented = re.match(r"(.+?)\s*\+=\s*(.+)", statement)
    if augmented:
        left, right = augmented.groups()
        formula = _format_expr(right.strip())
        return FlowStatement("process", _append_comment(f"{left.strip()} に\\n{formula} を加算する", comment))

    assignment = _split_assignment(statement)
    if assignment:
        left, right = assignment
        call_name = _called_function(right)
        if call_name:
            base = _describe_call_assignment(left, right, call_name, function_summaries)
            return FlowStatement("predefined_process", _append_comment(base, comment))
        elif comment:
            base = f"{left} = {_format_expr(right)}\\n{comment}"
            return FlowStatement("process", base)
        else:
            base = f"{left} = {_format_expr(right)}"
        return FlowStatement("process", _append_comment(base, comment))

    call_name = _called_function(statement)
    if call_name:
        base = _describe_call_statement(statement, call_name, function_summaries)
        return FlowStatement("predefined_process", _append_comment(base, comment))

    if statement.endswith("++"):
        return FlowStatement("process", f"{statement[:-2].strip()} をインクリメントする")

    return FlowStatement("process", _append_comment(f"{statement} を処理する", comment))


def _clean_statement(code: str) -> str:
    text = code.rstrip("{").strip()
    text = text[:-1].strip() if text.endswith(";") else text
    return text


def _extract_parenthesized(code: str, keyword: str) -> str:
    start = code.find(keyword)
    if start < 0:
        return ""
    open_index = code.find("(", start)
    if open_index < 0:
        return ""
    depth = 0
    for index in range(open_index, len(code)):
        char = code[index]
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return code[open_index + 1 : index].strip()
    return ""


def _describe_declaration(
    statement: str,
    comment: str,
    structure_names: set[str] | None = None,
) -> str:
    match = DECLARATION_RE.match(statement)
    if not match:
        return ""
    type_name = " ".join(match.group("type").split()) + (match.group("pointer") or "").replace(" ", "")
    rest = match.group("rest").strip()
    variables = [part.strip() for part in _split_declaration_variables(rest) if part.strip()]
    if not variables:
        return ""
    declaration_names = [_declaration_name(variable) for variable in variables]
    if not all(declaration_names):
        return ""
    names = "、".join(declaration_names)
    is_array = any("[" in variable.split("=", 1)[0] for variable in variables)
    base_type = re.sub(
        r"^(?:(?:static|extern|register|auto|const|volatile|signed|unsigned|long|short)\s+)+",
        "",
        match.group("type").strip(),
    )
    known_structures = structure_names or set()
    is_structure = (
        base_type.startswith(("struct ", "union "))
        or base_type in known_structures
        or base_type.startswith("ST_")
    )
    suffix = (
        "構造体配列"
        if is_structure and is_array
        else "構造体変数"
        if is_structure
        else "配列"
        if is_array
        else "変数"
    )
    if comment:
        return f"{comment}を格納する{suffix}\\n{type_name}型 {names} を定義する"
    return f"{type_name}型の{suffix}\\n{names} を定義する"


def _split_declaration_variables(rest: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    for char in rest:
        if char in "({[":
            depth += 1
        elif char in ")}]" and depth > 0:
            depth -= 1
        if char == "," and depth == 0:
            parts.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    if current:
        parts.append("".join(current).strip())
    return parts


def _declaration_name(variable: str) -> str:
    left = variable.split("=", 1)[0].strip()
    return re.sub(r"^\*+\s*", "", left)


def _split_assignment(statement: str) -> tuple[str, str] | None:
    if "==" in statement or "<=" in statement or ">=" in statement or "!=" in statement:
        return None
    match = re.match(r"(.+?)\s=\s(.+)", statement)
    if not match:
        return None
    return match.group(1).strip(), match.group(2).strip()


def _called_function(text: str) -> str:
    matches = re.findall(r"\b([A-Za-z_]\w*)\s*\(", text)
    type_names = {"S1", "S2", "S4", "S8", "U1", "U2", "U4", "U8", "DL"}
    for name in matches:
        if name not in {"if", "for", "while", "switch", "sizeof", "return"} and name not in type_names:
            return name
    return ""


def _describe_call_assignment(
    left: str,
    right: str,
    call_name: str,
    function_summaries: dict[str, str] | None = None,
) -> str:
    args = _call_args(right, call_name)
    if call_name == "pigpio_start":
        return f"pigpio_startを実行し\\npigpiodへ接続する\\n戻り値を {left} に格納する"
    if call_name == "i2c_open":
        return f"i2c_openを実行し\\nI2Cを起動する\\nハンドルを {left} に格納する"
    if call_name == "i2c_read_byte_data":
        register = args[-1] if args else "指定レジスタ"
        return f"i2c_read_byte_dataを実行し\\n{register} から1byte読み込む\\n結果を {left} に格納する"
    if call_name == "select_pressure_value":
        return f"select_pressure_valueを実行し\\n平均値に一番近い気圧を選択する\\n結果を {left} に格納する"
    if call_name == "fabs":
        return f"fabsを実行し\\n{left} = {_format_expr(right)}"
    if call_name == "pow":
        return f"powを実行し\\nべき乗を計算する\\n{left} = {_format_expr(right)}"
    summary = _call_action_summary(call_name, args, function_summaries)
    return f"{call_name}を実行し\\n{summary}\\n結果を {left} に格納する"


def _describe_call_statement(
    statement: str,
    call_name: str,
    function_summaries: dict[str, str] | None = None,
) -> str:
    args = _call_args(statement, call_name)
    if call_name == "i2c_write_byte_data":
        register = args[2] if len(args) > 2 else "指定レジスタ"
        value = args[3] if len(args) > 3 else "指定値"
        return f"i2c_write_byte_dataを実行し\\n{register} に\\n{_format_expr(value)} を送信する"
    if call_name == "time_sleep":
        duration = args[0] if args else "指定時間"
        return f"time_sleepを実行し\\n{duration} 秒待機する"
    if call_name == "printf":
        return _describe_printf(args)
    if call_name == "i2c_close":
        return "i2c_closeを実行し\\nBMP180とのI2C接続を終了する"
    if call_name == "pigpio_stop":
        return "pigpio_stopを実行し\\npigpiodとの接続を終了する"
    if call_name == "sprintf":
        target = args[0] if args else "文字列バッファ"
        return f"sprintfを実行し\\n文字列を整形して {target} に格納する"
    summary = _call_action_summary(call_name, args, function_summaries)
    return f"{call_name}を実行し\\n{summary}"


def _describe_printf(args: list[str]) -> str:
    if not args:
        return "printfを実行し\\n文字列を標準出力へ出力する"
    fmt = args[0].strip()
    values = [arg.strip() for arg in args[1:]]
    literal = fmt.strip('"').replace("\\n", "").replace("=", "")
    if values:
        return f"printfを実行し\\n{', '.join(values)} を標準出力へ出力する"
    if literal:
        return f"printfを実行し\\n「{literal}」を標準出力へ出力する"
    return "printfを実行し\\n改行を標準出力へ出力する"


def _call_action_summary(
    call_name: str,
    args: list[str],
    function_summaries: dict[str, str] | None = None,
) -> str:
    if function_summaries and call_name in function_summaries:
        return function_summaries[call_name]

    known = {
        "callback_ex": "スイッチ押下時のコールバックを設定する",
        "set_mode": "GPIOピンの入出力モードを設定する",
        "set_pull_up_down": "GPIOピンのプルアップ/プルダウンを設定する",
        "gpio_write": "GPIOピンへ出力値を設定する",
        "lcd_init": "LCDを初期化する",
        "lcd_write": "LCDに測定結果を表示する",
        "lcd_write_name": "LCDに氏名を表示する",
        "get_calibration_data": "BMP180の補正データを取得する",
        "get_temperature_pressure": "温度と気圧を算出する",
        "select_pressure_value": "平均値に近い気圧値を選択する",
        "strlen": "文字列の長さを取得する",
        "fabs": "絶対値を計算する",
        "pow": "べき乗を計算する",
        "snprintf": "文字列を整形して指定バッファに格納する",
    }
    lowered = call_name.lower()
    if lowered in known:
        return known[lowered]

    words = _call_name_words(call_name)
    subject = _call_subject(words[1:], args)
    verb = words[0] if words else ""
    if verb in {"get", "fetch", "acquire"}:
        return f"{subject}を取得する"
    if verb in {"read", "load"}:
        return f"{subject}を読み込む"
    if verb in {"write", "put", "save", "store"}:
        return f"{subject}を書き込む"
    if verb in {"set", "config", "configure"}:
        return f"{subject}を設定する"
    if verb in {"init", "initialize"}:
        return f"{subject}を初期化する"
    if verb in {"close", "stop"}:
        return f"{subject}を終了する"
    if verb in {"open", "start"}:
        return f"{subject}を開始する"
    if lowered.startswith(("get_", "read_")):
        return f"{subject}を取得する"
    if lowered.startswith(("write_", "put_")):
        return f"{subject}を書き込む"
    if lowered.startswith(("set_", "config_", "configure_")):
        return f"{subject}を設定する"
    if lowered.startswith(("init_", "initialize_")) or lowered.endswith("_init"):
        return f"{subject}を初期化する"
    if lowered.startswith(("close_", "stop_")) or lowered.endswith("_close") or lowered.endswith("_stop"):
        return f"{subject}を終了する"
    if lowered.startswith(("open_", "start_")) or lowered.endswith("_open") or lowered.endswith("_start"):
        return f"{subject}を開始する"
    if "calc" in lowered or "calculate" in lowered:
        return "値を計算する"
    if "select" in lowered:
        return "条件に合う値を選択する"
    if words and words[0] in {"print", "display", "show"}:
        return f"{subject}を表示する"
    if words and words[0] in {"parse", "scan"}:
        return f"{subject}を解析する"
    if words and words[0] in {"copy", "clone"}:
        return f"{subject}をコピーする"
    if words and words[0] in {"sort", "order"}:
        return f"{subject}を並べ替える"
    if words and words[0] in {"add", "append", "push"}:
        return f"{subject}を追加する"
    if words and words[0] in {"remove", "delete", "clear"}:
        return f"{subject}を削除する"
    if words and words[0] in {"check", "validate", "verify"}:
        return f"{subject}を確認する"
    return f"{subject}に対して {call_name} を実行する"


def _call_name_words(call_name: str) -> list[str]:
    snake = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", call_name).replace("-", "_")
    return [word.lower() for word in snake.split("_") if word]


def _call_subject(words: list[str], args: list[str]) -> str:
    translations = {
        "product": "商品",
        "products": "商品データ",
        "data": "データ",
        "csv": "CSV",
        "file": "ファイル",
        "result": "結果",
        "results": "結果",
        "profit": "利益",
        "rate": "率",
        "top": "最高値",
        "name": "名称",
        "title": "タイトル",
        "voltage": "電圧",
        "value": "値",
        "values": "値",
        "text": "文字列",
    }
    if words:
        translated = [translations.get(word, word) for word in words]
        return "・".join(translated)
    if args:
        return "、".join(args[:2])
    return "対象"


def _call_args(text: str, call_name: str) -> list[str]:
    start = text.find(call_name)
    if start < 0:
        return []
    open_index = text.find("(", start)
    if open_index < 0:
        return []
    depth = 0
    for index in range(open_index, len(text)):
        char = text[index]
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return _split_args(text[open_index + 1 : index])
    return []


def _split_args(args_text: str) -> list[str]:
    args: list[str] = []
    current: list[str] = []
    depth = 0
    in_string = False
    escaped = False
    for char in args_text:
        if in_string:
            current.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
            current.append(char)
        elif char == "(":
            depth += 1
            current.append(char)
        elif char == ")":
            depth -= 1
            current.append(char)
        elif char == "," and depth == 0:
            args.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    if current:
        args.append("".join(current).strip())
    return args


def _format_expr(expr: str) -> str:
    formatted = expr.strip()
    formatted = re.sub(r"\(([SU]\d|DL)\)", "", formatted)
    formatted = _replace_pow(formatted)
    formatted = re.sub(r"\s+", " ", formatted)
    formatted = formatted.replace("*", "×").replace("/", "÷")
    formatted = formatted.replace("<<", " << ").replace(">>", " >> ")
    formatted = re.sub(r"\s+", " ", formatted)
    return formatted.strip()


def _replace_pow(expr: str) -> str:
    pattern = re.compile(r"pow\(([^(),]+),\s*([^(),]+)\)")
    previous = None
    current = expr
    while previous != current:
        previous = current
        current = pattern.sub(lambda match: f"{match.group(1).strip()}^{match.group(2).strip()}", current)
    return current


def _append_comment(text: str, comment: str) -> str:
    return f"{text}\\n{comment}" if comment and comment not in text else text




def _node(node_id: str, function: str, node_type: str, text: str) -> dict[str, str]:
    return {
        "id": node_id,
        "function": function,
        "type": node_type,
        "text": text,
        "condition": "",
        "return_text": "",
        "yes_label": "",
        "no_label": "",
    }


def _if_return(node_id: str, function: str, condition: str, return_text: str) -> dict[str, str]:
    return {
        "id": node_id,
        "function": function,
        "type": "if_return",
        "text": "",
        "condition": condition,
        "return_text": return_text,
        "yes_label": "YES",
        "no_label": "NO",
    }


def _if_check(node_id: str, function: str, condition: str, node_type: str = "if_check") -> dict[str, str]:
    return {
        "id": node_id,
        "function": function,
        "type": node_type,
        "text": "",
        "condition": condition,
        "return_text": "",
        "yes_label": "YES",
        "no_label": "NO",
    }


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
