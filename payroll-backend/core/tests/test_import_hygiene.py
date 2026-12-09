"""
T-18: project-wide guard against imports inside functions.

The users <-> site_manage cycle (T-11) used to be "solved" with defensive
imports inside functions, which hid the coupling from linters and readers. T-11
locked that down for the `users` inner layers; this test extends the rule to
every first-party module, so a new late import fails CI instead of slipping in.

Only idioms that genuinely need a deferred import are allowed, each with its
reason below.
"""

import ast
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]

FIRST_PARTY_PACKAGES = (
    "core",
    "site_manage",
    "users",
    "app_emails",
    "utils",
    "testing",
)

# (relative path, function name) pairs where a deferred import is the idiom.
ALLOWED_LATE_IMPORTS = {
    # Django's documented way to register signal handlers / models once the
    # app registry is ready.
    ("site_manage/apps.py", "ready"),
}


def _first_party_modules():
    for package in FIRST_PARTY_PACKAGES:
        for path in sorted((BACKEND_ROOT / package).rglob("*.py")):
            if "migrations" in path.parts:
                continue
            yield path


def _late_imports(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for inner in ast.walk(node):
            if isinstance(inner, (ast.Import, ast.ImportFrom)):
                found.append((node.name, inner.lineno))
    return found


def test_the_scan_actually_covers_the_codebase():
    # Guards against the test silently passing because the glob matched nothing.
    modules = list(_first_party_modules())
    assert len(modules) > 50
    assert BACKEND_ROOT / "site_manage" / "api" / "views.py" in modules


def test_no_imports_inside_functions():
    offenders = []
    for path in _first_party_modules():
        relative = path.relative_to(BACKEND_ROOT).as_posix()
        offenders += [
            f"{relative}:{lineno} in {func}()"
            for func, lineno in _late_imports(path)
            if (relative, func) not in ALLOWED_LATE_IMPORTS
        ]
    assert offenders == [], "Move these imports to module level: " + ", ".join(
        offenders
    )
