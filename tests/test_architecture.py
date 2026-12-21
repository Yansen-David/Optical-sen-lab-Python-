"""架构边界测试：静态检查各层的 import。"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "src" / "optical_lab"

FORBIDDEN = {
    "scene": (
        "optical_lab.domain",
        "optical_lab.application",
        "optical_lab.presentation",
        "optical_lab.rendering",
    ),
    "domain": (
        "optical_lab.presentation",
        "optical_lab.application",
        "optical_lab.scene",
        "matplotlib",
    ),
    "rendering": (
        "optical_lab.domain",
        "optical_lab.application",
        "optical_lab.presentation",
    ),
    "application": (
        "optical_lab.presentation",
        "optical_lab.rendering",
        "matplotlib",
        "tkinter",
    ),
    "analysis": (
        "optical_lab.presentation",
        "optical_lab.application",
        "optical_lab.rendering",
        "matplotlib",
        "tkinter",
    ),
}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_layers_do_not_import_forbidden_modules() -> None:
    violations: list[str] = []
    for layer, forbidden in FORBIDDEN.items():
        for path in (ROOT / layer).rglob("*.py"):
            for module in _imports(path):
                if any(module == item or module.startswith(item + ".") for item in forbidden):
                    violations.append(f"{path.relative_to(ROOT)} -> {module}")

    assert not violations, "架构越界：\n" + "\n".join(violations)
