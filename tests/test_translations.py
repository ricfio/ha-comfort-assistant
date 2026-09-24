"""Guards for the translation files.

The Home Assistant frontend parses angle brackets in translation strings
as markup tags: a bracket that is not part of a supported, closed tag
renders in the UI as "Translation error: UNCLOSED_TAG".
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

TRANSLATIONS_DIR = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "comfort"
    / "translations"
)


def _iter_values(node: Any):
    """Yield every string value of a nested JSON structure."""
    if isinstance(node, dict):
        for value in node.values():
            yield from _iter_values(value)
    elif isinstance(node, list):
        for value in node:
            yield from _iter_values(value)
    elif isinstance(node, str):
        yield node


def test_translations_contain_no_angle_brackets():
    """Angle brackets are parsed as tags by the frontend (UNCLOSED_TAG)."""
    files = sorted(TRANSLATIONS_DIR.glob("*.json"))
    assert files, f"No translation files found in {TRANSLATIONS_DIR}"
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        for value in _iter_values(data):
            assert "<" not in value, f"{path.name}: {value!r}"
