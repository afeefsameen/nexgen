"""CI boundary check: forbid sqlalchemy query/session APIs and raw session access in modules."""

from __future__ import annotations

import ast
from pathlib import Path
import sys

MODULES_DIR = Path(__file__).resolve().parents[1] / "src" / "nexgile_api" / "modules"
FORBIDDEN_IMPORTS = {
    "AsyncSession",
    "NexgileAsyncSession",
    "Session",
    "AsyncEngine",
    "Engine",
    "select",
    "func",
    "or_",
    "and_",
    "text",
    "insert",
    "update",
    "delete",
    "alias",
    "aliased",
    "subquery",
    "scalar_subquery",
}
FORBIDDEN_ATTRS = {"connection", "__table__", "sync_session", "run_sync", "_session"}


def check_file(path: Path) -> list[str]:
    errors: list[str] = []
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "text" and path.name == "models.py":
                    continue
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

    print("DB boundary check passed: no sqlalchemy query/session APIs in modules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
