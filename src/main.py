"""Command-line entry point for Flowcharter."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys

import agent_workspace
import code_preprocessor
import c_source_to_csv
import config_loader
import csv_loader
import drawio_writer
import flowchart
import function_box
import layout_engine
import macro_table
import structure_table
import validator


OVERVIEW_PAGE = "概要"
EXTERNAL_INFO_PAGE = "外部情報"

DEBUG_COLUMNS = ["id", "page", "type", "x", "y", "width", "height", "module", "function", "source_row", "text"]


def _default_paths() -> tuple[Path, Path, Path]:
    project_root = Path(__file__).resolve().parents[1]
    return project_root / "config" / "layout.yaml", project_root / "input", project_root / "output" / "result.drawio"


def _agent_paths() -> tuple[Path, Path]:
    project_root = Path(__file__).resolve().parents[1]
    return project_root / "sample", project_root / "style" / "STYLE_PROFILE.md"


def _build_parser() -> argparse.ArgumentParser:
    default_config, default_input, default_output = _default_paths()
    parser = argparse.ArgumentParser(description="Generate editable draw.io flowcharts from CSV input.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for command in ("build", "validate"):
        subparser = subparsers.add_parser(command)
        subparser.add_argument("--config", type=Path, default=default_config, help="Path to config/layout.yaml")
        subparser.add_argument("--input", type=Path, default=default_input, help="Input directory containing CSV files")
        if command == "build":
            subparser.add_argument("--output", type=Path, default=default_output, help="Output .drawio path")

    from_c = subparsers.add_parser("from-c")
    from_c.add_argument("source", type=Path, help="C source file to convert")
    from_c.add_argument("--config", type=Path, default=default_config, help="Path to config/layout.yaml")
    from_c.add_argument("--input", type=Path, default=default_input, help="Input directory to write CSV files")
    from_c.add_argument("--output", type=Path, default=default_output, help="Output .drawio path")
    from_c.add_argument("--no-build", action="store_true", help="Only generate CSV files")

    preprocess = subparsers.add_parser("preprocess")
    preprocess.add_argument("source", type=Path, help="C source file to tag")
    preprocess.add_argument(
        "--output",
        type=Path,
        default=default_output.parent / "source_tags.csv",
        help="Output per-line source tag CSV",
    )

    default_sample, default_profile = _agent_paths()
    agent_status = subparsers.add_parser("agent-status", help="Show style-initialization readiness")
    agent_status.add_argument("--sample", type=Path, default=default_sample, help="Directory containing reference pairs")
    agent_status.add_argument("--profile", type=Path, default=default_profile, help="Path to style profile")
    agent_status.add_argument(
        "--require-ready",
        action="store_true",
        help="Exit with an error unless the profile is initialized and at least one pair is discoverable",
    )

    return parser


def _write_debug(path: Path, debug_rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=DEBUG_COLUMNS)
        writer.writeheader()
        for row in debug_rows:
            writer.writerow({column: row.get(column, "") for column in DEBUG_COLUMNS})


def _tag_debug_rows(debug_rows: list[dict[str, str]], start_index: int, page_name: str) -> None:
    for row in debug_rows[start_index:]:
        row["page"] = page_name


def _function_page_row(row: dict[str, str], config: dict) -> dict[str, str]:
    page_row = dict(row)
    page_row["x"] = str(config["function_box"]["default_x"])
    page_row["y"] = str(config["function_box"]["default_y"])
    return page_row


def _function_name(row: dict[str, str]) -> str:
    return row.get("function", "").strip()


def _render_function_details(config: dict) -> bool:
    return bool(config.get("function_box", {}).get("render_details", False))


def _generate_overview(
    document: dict,
    tables: dict,
    config: dict,
    debug_rows: list[dict[str, str]],
) -> None:
    flows = tables["flows"].rows
    macro_table.generate(document, tables["macros"].rows, config, debug_rows)
    structure_table.generate(document, tables["structs"].rows, config, debug_rows)
    if _render_function_details(config):
        function_box.generate(document, tables["functions"].rows, flows, config, debug_rows)
    flowchart.generate(document, flows, tables["functions"].rows, config, debug_rows)


def _generate_external_info(
    document: dict,
    tables: dict,
    config: dict,
    debug_rows: list[dict[str, str]],
) -> None:
    macro_table.generate(document, tables["macros"].rows, config, debug_rows)
    structure_table.generate(document, tables["structs"].rows, config, debug_rows)


def _generate_function_page(
    document: dict,
    function_row: dict[str, str],
    flows: list[dict[str, str]],
    config: dict,
    debug_rows: list[dict[str, str]],
) -> None:
    function_name = _function_name(function_row)
    local_function = _function_page_row(function_row, config)
    local_flows = [row for row in flows if row.get("function", "").strip() == function_name]
    if _render_function_details(config):
        function_box.generate(document, [local_function], local_flows, config, debug_rows)
    flowchart.generate(document, local_flows, [local_function], config, debug_rows)


def _debug_path(config: dict, output_path: Path) -> Path:
    configured = Path(str(config["debug"]["output_csv"]))
    if configured.is_absolute():
        return configured
    if configured.parts and configured.parts[0] == "output":
        return output_path.parent / configured.name
    return Path.cwd() / configured


def run_validate(config_path: Path, input_dir: Path) -> int:
    try:
        config_loader.load_config(config_path)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    errors = validator.validate(input_dir)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print("validation ok")
    return 0


def run_build(config_path: Path, input_dir: Path, output_path: Path) -> int:
    try:
        config = config_loader.load_config(config_path)
        errors = validator.validate(input_dir)
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1

        tables = csv_loader.load_inputs(input_dir)
        resolved_main_height = layout_engine.main_reference_height(
            tables["functions"].rows,
            tables["flows"].rows,
            config,
        )
        if resolved_main_height is not None:
            config["function_box"]["resolved_main_height"] = resolved_main_height
        debug_rows: list[dict[str, str]] = []
        include_overview = bool(config.get("pages", {}).get("overview", False))
        if include_overview:
            document = drawio_writer.create_document(config, OVERVIEW_PAGE)
            start = len(debug_rows)
            _generate_overview(document, tables, config, debug_rows)
            _tag_debug_rows(debug_rows, start, OVERVIEW_PAGE)
            external_page = drawio_writer.add_page(document, EXTERNAL_INFO_PAGE, config)
        else:
            document = drawio_writer.create_document(config, EXTERNAL_INFO_PAGE)
            external_page = document

        start = len(debug_rows)
        _generate_external_info(external_page, tables, config, debug_rows)
        _tag_debug_rows(debug_rows, start, EXTERNAL_INFO_PAGE)

        for function_row in tables["functions"].rows:
            page_name = _function_name(function_row)
            if not page_name:
                continue
            function_page = drawio_writer.add_page(document, page_name, config)
            start = len(debug_rows)
            _generate_function_page(function_page, function_row, tables["flows"].rows, config, debug_rows)
            _tag_debug_rows(debug_rows, start, page_name)

        drawio_writer.save(document, output_path)

        if config["debug"]["enabled"]:
            _write_debug(_debug_path(config, output_path), debug_rows)

    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"created: {output_path}")
    if config["debug"]["enabled"]:
        print(f"created: {_debug_path(config, output_path)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "validate":
        return run_validate(args.config, args.input)
    if args.command == "build":
        return run_build(args.config, args.input, args.output)
    if args.command == "from-c":
        return run_from_c(args.source, args.config, args.input, args.output, args.no_build)
    if args.command == "preprocess":
        return run_preprocess(args.source, args.output)
    if args.command == "agent-status":
        return run_agent_status(args.sample, args.profile, args.require_ready)

    parser.error(f"unknown command: {args.command}")
    return 2


def run_from_c(source_path: Path, config_path: Path, input_dir: Path, output_path: Path, no_build: bool) -> int:
    try:
        if not source_path.exists():
            print(f"ERROR: C source file not found: {source_path}", file=sys.stderr)
            return 1
        code_preprocessor.preprocess(source_path, input_dir / "source_tags.csv")
        c_source_to_csv.convert(source_path, input_dir)
    except Exception as exc:
        print(f"ERROR: failed to convert C source: {exc}", file=sys.stderr)
        return 1

    print(f"created: {input_dir / 'source_tags.csv'}")
    print(f"created: {input_dir / 'macros.csv'}")
    print(f"created: {input_dir / 'structs.csv'}")
    print(f"created: {input_dir / 'functions.csv'}")
    print(f"created: {input_dir / 'flows.csv'}")

    if no_build:
        return 0
    return run_build(config_path, input_dir, output_path)


def run_preprocess(source_path: Path, output_path: Path) -> int:
    if not source_path.exists():
        print(f"ERROR: C source file not found: {source_path}", file=sys.stderr)
        return 1
    try:
        rows = code_preprocessor.preprocess(source_path, output_path)
    except Exception as exc:
        print(f"ERROR: failed to preprocess C source: {exc}", file=sys.stderr)
        return 1
    print(f"created: {output_path} ({len(rows)} lines tagged)")
    return 0


def run_agent_status(sample_dir: Path, profile_path: Path, require_ready: bool) -> int:
    status, pairs, ready = agent_workspace.readiness(sample_dir, profile_path)
    print(f"profile: {profile_path}")
    print(f"profile status: {status}")
    print(f"sample directory: {sample_dir}")
    print(f"discoverable reference pairs: {len(pairs)}")
    for pair in pairs:
        print(f"- {pair.code} <-> {pair.flowchart}")
    print(f"agent ready: {'yes' if ready else 'no'}")
    if require_ready and not ready:
        print(
            "ERROR: initialization requires status=initialized and at least one discoverable code/flowchart pair",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
