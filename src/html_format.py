"""HTML formatting helpers for draw.io labels."""

from __future__ import annotations

import html


def function_name_set(extra_names: list[str] | set[str] | tuple[str, ...] = ()) -> set[str]:
    """Retain the caller-facing API without applying identifier styling."""

    return {name for name in extra_names if name}


def format_plain_text(text: str, function_names: set[str] | None = None) -> str:
    """Escape label text without styling identifiers by semantic category."""

    return html.escape(text or "")


def format_function_name(name: str) -> str:
    """Escape a function name without bold or background highlighting."""

    return html.escape(name or "")
