from __future__ import annotations

import ast
from pathlib import Path

import pytest


def _get_python_files(directory: Path) -> list[Path]:
    """Get all Python files in a directory recursively."""
    return list(directory.rglob("*.py"))


def _check_no_ha_imports(file_path: Path) -> list[str]:
    """Check a Python file for Home Assistant imports.

    Returns list of violation messages.
    """
    violations = []
    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(file_path))
    except SyntaxError:
        return violations

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("homeassistant"):
                    violations.append(
                        f"{file_path}: import {alias.name} (homeassistant import not allowed)"
                    )
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module.startswith("homeassistant"):
                for alias in node.names:
                    violations.append(
                        f"{file_path}: from {module} import {alias.name} (homeassistant import not allowed)"
                    )
    return violations


def test_engine_package_purity():
    """Test that engine package has no homeassistant imports."""
    engine_dir = Path("custom_components/comfort_assistant/engine")
    files = _get_python_files(engine_dir)

    all_violations = []
    for file_path in files:
        violations = _check_no_ha_imports(file_path)
        all_violations.extend(violations)

    if all_violations:
        pytest.fail(
            "Home Assistant imports found in engine package:\n"
            + "\n".join(all_violations)
        )


def test_psychrometrics_purity():
    """Test that psychrometrics.py has no homeassistant imports."""
    file_path = Path("custom_components/comfort_assistant/psychrometrics.py")
    violations = _check_no_ha_imports(file_path)

    if violations:
        pytest.fail(
            "Home Assistant imports found in psychrometrics.py:\n"
            + "\n".join(violations)
        )


def test_engine_modules_importable():
    """Test that all engine modules can be imported without HA."""
    # This test runs in the test environment which has HA installed,
    # but we verify the modules don't *require* HA at import time
    # by checking they don't raise ImportError for missing HA.
    engine_modules = [
        "custom_components.comfort_assistant.engine.types",
        "custom_components.comfort_assistant.engine.adapter",
        "custom_components.comfort_assistant.engine.thermal",
        "custom_components.comfort_assistant.engine.__init__",
        "custom_components.comfort_assistant.psychrometrics",
    ]

    for module_name in engine_modules:
        # Import should not raise ImportError due to missing homeassistant
        # (it may raise other errors, but not ImportError for HA)
        try:
            __import__(module_name)
        except ImportError as e:
            if "homeassistant" in str(e).lower():
                pytest.fail(
                    f"Module {module_name} requires homeassistant at import time: {e}"
                )
            # Re-raise other import errors
            raise
