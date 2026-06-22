"""Inspect whether the repository has enough user material for Agent initialization."""

from __future__ import annotations

from dataclasses import dataclass
import csv
from pathlib import Path
import re


CODE_EXTENSIONS = {".c", ".h", ".cc", ".cpp", ".cxx"}
PROFILE_STATUS_RE = re.compile(r"^\s*status\s*:\s*([A-Za-z_-]+)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class ReferencePair:
    code: Path
    flowchart: Path


def profile_status(profile_path: Path) -> str:
    if not profile_path.exists():
        return "missing"
    for line in profile_path.read_text(encoding="utf-8-sig").splitlines():
        match = PROFILE_STATUS_RE.match(line)
        if match:
            return match.group(1).lower()
    return "unknown"


def discover_reference_pairs(sample_dir: Path) -> list[ReferencePair]:
    if not sample_dir.exists():
        return []

    code_files: dict[tuple[str, str], list[Path]] = {}
    flowchart_files: dict[tuple[str, str], list[Path]] = {}
    for path in sorted(candidate for candidate in sample_dir.rglob("*") if candidate.is_file()):
        relative_parent = path.relative_to(sample_dir).parent.as_posix().lower()
        code_stem = _code_stem(path)
        if code_stem is not None:
            code_files.setdefault((relative_parent, code_stem.lower()), []).append(path)
            continue
        flowchart_stem = _flowchart_stem(path)
        if flowchart_stem is not None:
            flowchart_files.setdefault((relative_parent, flowchart_stem.lower()), []).append(path)

    pairs: list[ReferencePair] = _manifest_pairs(sample_dir)
    for key in sorted(code_files.keys() & flowchart_files.keys()):
        for code in code_files[key]:
            for flowchart in flowchart_files[key]:
                pairs.append(ReferencePair(code=code, flowchart=flowchart))
    unique: dict[tuple[Path, Path], ReferencePair] = {}
    for pair in pairs:
        unique[(pair.code.resolve(), pair.flowchart.resolve())] = pair
    return list(unique.values())


def readiness(sample_dir: Path, profile_path: Path) -> tuple[str, list[ReferencePair], bool]:
    status = profile_status(profile_path)
    pairs = discover_reference_pairs(sample_dir)
    return status, pairs, status == "initialized" and bool(pairs)


def _code_stem(path: Path) -> str | None:
    if path.suffix.lower() not in CODE_EXTENSIONS:
        return None
    return path.stem


def _flowchart_stem(path: Path) -> str | None:
    lowered = path.name.lower()
    if lowered.endswith(".drawio.xml"):
        return path.name[: -len(".drawio.xml")]
    if lowered.endswith(".drawio"):
        return path.name[: -len(".drawio")]
    return None


def _manifest_pairs(sample_dir: Path) -> list[ReferencePair]:
    manifest = sample_dir / "reference_pairs.csv"
    if not manifest.exists():
        return []
    sample_root = sample_dir.resolve()
    pairs: list[ReferencePair] = []
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            code_value = (row.get("code") or "").strip()
            flowchart_value = (row.get("flowchart") or "").strip()
            if not code_value or not flowchart_value:
                continue
            code = (sample_dir / code_value).resolve()
            flowchart = (sample_dir / flowchart_value).resolve()
            if not code.is_relative_to(sample_root) or not flowchart.is_relative_to(sample_root):
                continue
            if (
                code.is_file()
                and flowchart.is_file()
                and _code_stem(code) is not None
                and _flowchart_stem(flowchart) is not None
            ):
                pairs.append(ReferencePair(code=code, flowchart=flowchart))
    return pairs
