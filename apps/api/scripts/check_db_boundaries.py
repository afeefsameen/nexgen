"""CI boundary check: forbid raw AsyncSession, connection(), __table__, and insert/update/delete."""

from __future__ import annotations

import ast
from pathlib import Path
import sys

MODULES_DIR = Path(__file__).resolve().parents[1] / "src" / "nexgile_api" / "modules"
FORBIDDEN_IMPORTS = {"AsyncSession", "NexgileAsyncSession", "insert", "update", "delete"}
FORBIDDEN_ATTRS = {"connection", "__table__"}


def check_file(path: Path) -> list[str]:
    errors: list[str] = []
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name in FORBIDDEN_IMPORTS:
                    errors.append(
                        f"{path}:{node.lineno}: forbidden import '{alias.name}' outside core"
                    )
        elif isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
            errors.append(
                f"{path}:{node.lineno}: forbidden attribute '.{node.attr}' outside core"
            )
    return errors


def main() -> int:
    violations: list[str] = []
    for py_file in MODULES_DIR.rglob("*.py"):
        if "tests" in py_file.parts:
            continue
        violations.extend(check_file(py_file))

    if violations:
        for v in violations:
            print(v, file=sys.stderr)
        return 1

    print("DB boundary check passed: no raw AsyncSession, connection(), __table__, or DML in modules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
