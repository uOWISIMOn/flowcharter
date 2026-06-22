"""Deterministic per-line C source tagging for Agent-assisted analysis."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
import re


TAG_ORDER = (
    "空行",
    "コメント",
    "プリプロセッサ",
    "インクルード",
    "マクロ定義",
    "型定義",
    "構造体定義",
    "構造体定義終了",
    "構造体メンバ定義",
    "関数プロトタイプ",
    "関数定義行",
    "変数定義",
    "配列定義",
    "初期化",
    "代入処理",
    "関数呼び出し",
    "条件分岐",
    "else",
    "switch",
    "case",
    "forループ",
    "whileループ",
    "doループ",
    "return",
    "break",
    "continue",
    "goto",
    "インクリメント・デクリメント",
    "ブロック開始",
    "ブロック終了",
    "その他処理",
)

CONTROL_WORDS = {
    "if",
    "else",
    "for",
    "while",
    "do",
    "switch",
    "case",
    "return",
    "sizeof",
}

TYPE_PATTERN = re.compile(
    r"^\s*(?:(?:static|extern|register|auto|const|volatile|signed|unsigned|long|short)\s+)*"
    r"(?:void|char|int|float|double|size_t|ssize_t|bool|_Bool|"
    r"struct\s+[A-Za-z_]\w*|enum\s+[A-Za-z_]\w*|union\s+[A-Za-z_]\w*|"
    r"[A-Z][A-Za-z0-9_]*|[A-Za-z_]\w*_t)\s*(?:\*+\s*)?\s+"
    r"(?P<declarators>.+?);?\s*$"
)

FUNCTION_DEFINITION_RE = re.compile(
    r"(?m)^\s*(?:(?:static|inline|extern|const|volatile|signed|unsigned|long|short)\s+)*"
    r"(?:void|char|int|float|double|size_t|ssize_t|bool|_Bool|"
    r"struct\s+[A-Za-z_]\w*|enum\s+[A-Za-z_]\w*|[A-Za-z_]\w*(?:_t)?)\s*\**\s+"
    r"(?P<name>[A-Za-z_]\w*)\s*\((?P<params>[^;{}]*)\)\s*\{"
)

STRUCT_DEFINITION_RE = re.compile(
    r"(?ms)^\s*typedef\s+struct(?:\s+[A-Za-z_]\w*)?\s*\{.*?\}\s*(?P<name>[A-Za-z_]\w*)\s*;"
)

ASSIGNMENT_RE = re.compile(
    r"(?:<<=|>>=|\+=|-=|\*=|/=|%=|&=|\|=|\^=|(?<![=!<>])=(?!=))"
)

CALL_RE = re.compile(r"(?<![A-Za-z0-9_])([A-Za-z_]\w*)\s*\(")


@dataclass(frozen=True)
class ScannedLine:
    line_no: int
    raw: str
    code: str
    comment: str
    has_comment: bool


@dataclass(frozen=True)
class TaggedLine:
    line_no: int
    tags: tuple[str, ...]
    context: str
    function: str
    brace_depth: int
    code: str
    comment: str
    defined_names: tuple[str, ...]
    called_functions: tuple[str, ...]
    assignment_targets: tuple[str, ...]
    raw: str


def preprocess(source_path: Path, output_path: Path) -> list[TaggedLine]:
    """Tag each source line and write an Agent-friendly CSV."""

    text = source_path.read_text(encoding="utf-8-sig")
    scanned = _scan_lines(text)
    code_text = "\n".join(line.code for line in scanned)
    function_ranges, function_signature_lines = _function_ranges(code_text)
    struct_ranges = _struct_ranges(code_text)

    tagged: list[TaggedLine] = []
    brace_depth = 0
    for line in scanned:
        function = _context_name(line.line_no, function_ranges)
        struct_name = _context_name(line.line_no, struct_ranges)
        tags, defined_names, called_functions, assignment_targets = _classify_line(
            line,
            function,
            struct_name,
            function_signature_lines,
        )
        context = f"function:{function}" if function else f"struct:{struct_name}" if struct_name else "global"
        tagged.append(
            TaggedLine(
                line_no=line.line_no,
                tags=tuple(_ordered_tags(tags)),
                context=context,
                function=function,
                brace_depth=brace_depth,
                code=line.code,
                comment=line.comment,
                defined_names=tuple(defined_names),
                called_functions=tuple(called_functions),
                assignment_targets=tuple(assignment_targets),
                raw=line.raw,
            )
        )
        brace_depth = max(0, brace_depth + _brace_delta(line.code))

    _write_tagged_csv(output_path, tagged)
    return tagged


def _scan_lines(text: str) -> list[ScannedLine]:
    result: list[ScannedLine] = []
    in_block_comment = False
    for line_no, raw in enumerate(text.splitlines(), start=1):
        code, comment, has_comment, in_block_comment = _scan_line(raw, in_block_comment)
        result.append(ScannedLine(line_no, raw, code, comment, has_comment))
    return result


def _scan_line(raw: str, in_block_comment: bool) -> tuple[str, str, bool, bool]:
    code: list[str] = []
    comments: list[str] = []
    comment_buffer: list[str] = []
    quote = ""
    escaped = False
    has_comment = in_block_comment
    index = 0

    while index < len(raw):
        char = raw[index]
        next_char = raw[index + 1] if index + 1 < len(raw) else ""
        if in_block_comment:
            has_comment = True
            if char == "*" and next_char == "/":
                if comment_buffer:
                    comments.append("".join(comment_buffer).strip())
                    comment_buffer = []
                in_block_comment = False
                index += 2
            else:
                comment_buffer.append(char)
                index += 1
            continue

        if quote:
            code.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
            index += 1
            continue

        if char in {'"', "'"}:
            quote = char
            code.append(char)
            index += 1
            continue
        if char == "/" and next_char == "*":
            has_comment = True
            in_block_comment = True
            index += 2
            continue
        if char == "/" and next_char == "/":
            has_comment = True
            comments.append(raw[index + 2 :].strip())
            break
        code.append(char)
        index += 1

    if comment_buffer:
        comments.append("".join(comment_buffer).strip())
    comment = " ".join(part for part in comments if part)
    return "".join(code).strip(), comment, has_comment, in_block_comment


def _function_ranges(code_text: str) -> tuple[list[tuple[int, int, str]], dict[int, str]]:
    ranges: list[tuple[int, int, str]] = []
    signature_lines: dict[int, str] = {}
    for match in FUNCTION_DEFINITION_RE.finditer(code_text):
        open_brace = code_text.find("{", match.start(), match.end())
        close_brace = _matching_brace(code_text, open_brace)
        start_line = _line_number(code_text, match.start())
        signature_end_line = _line_number(code_text, open_brace)
        end_line = _line_number(code_text, close_brace) if close_brace >= 0 else signature_end_line
        name = match.group("name")
        ranges.append((start_line, end_line, name))
        for line_no in range(start_line, signature_end_line + 1):
            signature_lines[line_no] = name
    return ranges, signature_lines


def _struct_ranges(code_text: str) -> list[tuple[int, int, str]]:
    return [
        (_line_number(code_text, match.start()), _line_number(code_text, match.end() - 1), match.group("name"))
        for match in STRUCT_DEFINITION_RE.finditer(code_text)
    ]


def _matching_brace(text: str, open_index: int) -> int:
    if open_index < 0:
        return -1
    depth = 0
    quote = ""
    escaped = False
    for index in range(open_index, len(text)):
        char = text[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
            continue
        if char in {'"', "'"}:
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
    return -1


def _line_number(text: str, index: int) -> int:
    return text.count("\n", 0, max(0, index)) + 1


def _context_name(line_no: int, ranges: list[tuple[int, int, str]]) -> str:
    return next((name for start, end, name in ranges if start <= line_no <= end), "")


def _classify_line(
    line: ScannedLine,
    function: str,
    struct_name: str,
    function_signature_lines: dict[int, str],
) -> tuple[set[str], list[str], list[str], list[str]]:
    code = line.code
    stripped = code.strip()
    tags: set[str] = set()
    defined_names: list[str] = []
    assignment_targets: list[str] = []

    if line.has_comment:
        tags.add("コメント")
    if not stripped:
        tags.add("空行" if not line.has_comment else "コメント")
        return tags, defined_names, [], assignment_targets

    if stripped.startswith("#"):
        tags.add("プリプロセッサ")
        if re.match(r"#\s*include\b", stripped):
            tags.add("インクルード")
        define = re.match(r"#\s*define\s+([A-Za-z_]\w*)", stripped)
        if define:
            tags.add("マクロ定義")
            defined_names.append(define.group(1))
        return tags, defined_names, [], assignment_targets

    if line.line_no in function_signature_lines:
        tags.add("関数定義行")
        defined_names.append(function_signature_lines[line.line_no])
    elif not function and re.search(r"\b[A-Za-z_]\w*\s*\([^;{}]*\)\s*;\s*$", stripped):
        tags.add("関数プロトタイプ")
        prototype = CALL_RE.search(stripped)
        if prototype:
            defined_names.append(prototype.group(1))

    if re.search(r"\btypedef\s+struct\b", stripped):
        tags.update({"型定義", "構造体定義"})
    if struct_name and re.match(r"^}\s*[A-Za-z_]\w*\s*;", stripped):
        tags.update({"型定義", "構造体定義終了"})

    declaration = TYPE_PATTERN.match(stripped)
    if declaration and "関数定義行" not in tags and "関数プロトタイプ" not in tags:
        names, has_array, initialized_names = _declaration_details(declaration.group("declarators"))
        if names:
            tags.add("変数定義")
            defined_names.extend(names)
            if struct_name:
                tags.add("構造体メンバ定義")
            if has_array:
                tags.add("配列定義")
            if initialized_names:
                tags.update({"初期化", "代入処理"})
                assignment_targets.extend(initialized_names)

    if re.match(r"^\s*if\s*\(", stripped) or re.match(r"^\s*else\s+if\s*\(", stripped):
        tags.add("条件分岐")
    if re.match(r"^\s*else\b", stripped) or re.match(r"^}\s*else\b", stripped):
        tags.add("else")
    if re.match(r"^\s*switch\s*\(", stripped):
        tags.add("switch")
    if re.match(r"^\s*(?:case\b.*:|default\s*:)", stripped):
        tags.add("case")
    if re.match(r"^\s*for\s*\(", stripped):
        tags.add("forループ")
    if re.match(r"^\s*while\s*\(", stripped) or re.match(r"^}\s*while\s*\(", stripped):
        tags.add("whileループ")
    if re.match(r"^\s*do\b", stripped):
        tags.add("doループ")
    for keyword, tag in (("return", "return"), ("break", "break"), ("continue", "continue"), ("goto", "goto")):
        if re.search(rf"\b{keyword}\b", stripped):
            tags.add(tag)
    if re.search(r"(?:\+\+|--)", stripped):
        tags.add("インクリメント・デクリメント")

    if ASSIGNMENT_RE.search(stripped) and "代入処理" not in tags:
        tags.add("代入処理")
        assignment_targets.extend(_assignment_targets(stripped))

    excluded_calls = set(CONTROL_WORDS)
    called_functions = [
        name
        for name in _unique(CALL_RE.findall(stripped))
        if name not in excluded_calls and name not in defined_names
    ]
    if called_functions:
        tags.add("関数呼び出し")

    if "{" in stripped:
        tags.add("ブロック開始")
    if "}" in stripped:
        tags.add("ブロック終了")
    if not tags:
        tags.add("その他処理")
    return tags, _unique(defined_names), called_functions, _unique(assignment_targets)


def _declaration_details(declarators: str) -> tuple[list[str], bool, list[str]]:
    names: list[str] = []
    initialized: list[str] = []
    has_array = False
    for part in _split_top_level(declarators, ","):
        left, separator, _ = part.partition("=")
        match = re.search(r"([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*$", left.strip())
        if not match:
            continue
        name = match.group(1)
        names.append(name)
        has_array = has_array or "[" in left
        if separator:
            initialized.append(name)
    return names, has_array, initialized


def _assignment_targets(code: str) -> list[str]:
    pattern = re.compile(
        r"([A-Za-z_]\w*(?:\s*\[[^\]]+\])?(?:(?:\.|->)[A-Za-z_]\w*)*)\s*"
        r"(?:<<=|>>=|\+=|-=|\*=|/=|%=|&=|\|=|\^=|(?<![=!<>])=(?!=))"
    )
    return _unique(match.strip() for match in pattern.findall(code))


def _split_top_level(text: str, delimiter: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    quote = ""
    escaped = False
    for char in text:
        if quote:
            current.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
            continue
        if char in {'"', "'"}:
            quote = char
            current.append(char)
        elif char in "([{":
            depth += 1
            current.append(char)
        elif char in ")]}" and depth > 0:
            depth -= 1
            current.append(char)
        elif char == delimiter and depth == 0:
            parts.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    if current:
        parts.append("".join(current).strip())
    return parts


def _brace_delta(code: str) -> int:
    depth = 0
    quote = ""
    escaped = False
    for char in code:
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
            continue
        if char in {'"', "'"}:
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
    return depth


def _ordered_tags(tags: set[str]) -> list[str]:
    order = {tag: index for index, tag in enumerate(TAG_ORDER)}
    return sorted(tags, key=lambda tag: (order.get(tag, len(order)), tag))


def _unique(values) -> list[str]:
    return list(dict.fromkeys(value for value in values if value))


def _write_tagged_csv(path: Path, rows: list[TaggedLine]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "line_no",
                "tags",
                "context",
                "function",
                "brace_depth",
                "code",
                "comment",
                "defined_names",
                "called_functions",
                "assignment_targets",
                "raw",
            ],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "line_no": row.line_no,
                    "tags": "|".join(row.tags),
                    "context": row.context,
                    "function": row.function,
                    "brace_depth": row.brace_depth,
                    "code": row.code,
                    "comment": row.comment,
                    "defined_names": "|".join(row.defined_names),
                    "called_functions": "|".join(row.called_functions),
                    "assignment_targets": "|".join(row.assignment_targets),
                    "raw": row.raw,
                }
            )
