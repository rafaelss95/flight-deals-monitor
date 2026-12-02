"""Fail when sortable lists, JSON keys, enum members, or dataclass fields are out of order."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

_SKIP = {".venv", "coverage", "data", "dist"}


def main() -> int:
    """Check the repository and return a process status."""
    problems = (
        _json_problems(Path())
        + _python_problems(Path("flight_deals"))
        + _gitignore_problems(Path(".gitignore"))
        + _readme_list_problems(Path("README.md"))
    )
    if problems:
        sys.stdout.write("\n".join(problems) + "\n")
        return 1
    return 0


def _json_problems(root: Path) -> list[str]:
    problems: list[str] = []
    for path in root.rglob("*.json"):
        if any(part in _SKIP for part in path.parts):
            continue
        if path.name == "package-lock.json":
            continue
        problems.extend(_check_json(path, json.loads(path.read_text(encoding="utf-8")), "$"))
    return problems


def _check_json(path: Path, value: object, pointer: str) -> list[str]:
    if isinstance(value, list):
        found: list[str] = []
        for index, item in enumerate(value):
            found.extend(_check_json(path, item, f"{pointer}[{index}]"))
        return found
    if not isinstance(value, dict):
        return []
    keys = list(value)
    if keys != sorted(keys):
        return [f"{path} {pointer} keys are not sorted"]
    found = []
    for key in keys:
        found.extend(_check_json(path, value[key], f"{pointer}.{key}"))
    return found


def _python_problems(root: Path) -> list[str]:
    problems: list[str] = []
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                problems.extend(_class_problems(path, node))
    return problems


def _class_problems(path: Path, node: ast.ClassDef) -> list[str]:
    if _is_enum(node):
        names = [
            target.id
            for item in node.body
            if isinstance(item, ast.Assign)
            for target in item.targets
            if isinstance(target, ast.Name)
        ]
        if names != sorted(names):
            return [f"{path} {node.name} members are not sorted: {', '.join(names)}"]
    if _is_dataclass(node):
        fields = [
            item.target.id
            for item in node.body
            if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)
        ]
        if fields != sorted(fields):
            return [f"{path} {node.name} fields are not sorted: {', '.join(fields)}"]
    return []


def _is_enum(node: ast.ClassDef) -> bool:
    for base in node.bases:
        if isinstance(base, ast.Name) and base.id in {"Enum", "StrEnum"}:
            return True
        if isinstance(base, ast.Attribute) and base.attr in {"Enum", "StrEnum"}:
            return True
    return False


def _is_dataclass(node: ast.ClassDef) -> bool:
    for decorator in node.decorator_list:
        call = decorator.func if isinstance(decorator, ast.Call) else decorator
        if isinstance(call, ast.Name) and call.id == "dataclass":
            return True
        if isinstance(call, ast.Attribute) and call.attr == "dataclass":
            return True
    return False


def _gitignore_problems(path: Path) -> list[str]:
    entries = [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    if entries != sorted(entries):
        return [f"{path} entries are not sorted"]
    return []


def _readme_list_problems(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    problems: list[str] = []
    for name in ("example-destinations", "example-origins", "sources"):
        start = f"<!-- sort:{name} -->"
        end = f"<!-- /sort:{name} -->"
        if start not in text or end not in text:
            problems.append(f"{path} is missing the {name} sort markers")
            continue
        body = text.split(start, 1)[1].split(end, 1)[0]
        items = _readme_items(body)
        if items != sorted(items):
            problems.append(f"{path} {name} is not sorted: {', '.join(items)}")
    return problems


def _readme_items(body: str) -> list[str]:
    items: list[str] = []
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            items.append(stripped[2:].strip())
            continue
        if not stripped.startswith("|") or stripped.startswith(("| ---", "| Source")):
            continue
        cell = stripped.strip("|").split("|", 1)[0].strip()
        if cell and cell != "Source":
            items.append(cell)
    return items


if __name__ == "__main__":
    sys.exit(main())
