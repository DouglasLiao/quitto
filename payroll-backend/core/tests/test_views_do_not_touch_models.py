"""
Views never touch models (ADR 0015, ADR 0016, ADR 0017).

Every read goes through `application/queries/selectors.py` and every write
through `application/commands/`. The checks parse the code (AST) instead of
searching text, so a comment or a docstring cannot trip them and an
indirection such as `getattr(qs, "filter")` is caught too.

Enums such as `UserRole` are fine: they are choices, not models.
"""

import ast
import importlib
import inspect
from pathlib import Path

import pytest
from django.db import models

BACKEND_ROOT = Path(__file__).resolve().parents[2]
VIEW_MODULES = sorted(
    p.relative_to(BACKEND_ROOT).with_suffix("").as_posix().replace("/", ".")
    for p in BACKEND_ROOT.glob("*/api/views.py")
)

# Queryset refinement, writes and transactions belong to selectors/commands.
FORBIDDEN_METHODS = {
    "filter",
    "exclude",
    "update",
    "delete",
    "save",
    "refresh_from_db",
    "select_for_update",
    "get_or_create",
    "update_or_create",
    "bulk_create",
    "bulk_update",
}
FORBIDDEN_ATTRIBUTES = {"objects", "DoesNotExist", "atomic"}
FORBIDDEN_NAMES = {"get_object_or_404", "transaction"}
# A1: domain errors are mapped centrally; catching these in a view would
# disguise bugs as client errors again.
FORBIDDEN_EXCEPTS = {"ValueError", "Exception", "DomainError"}
# Views that may still catch something broad, and why.
EXCEPT_ALLOWLIST = {
    # Registration re-raises DomainError and turns anything else into the
    # generic `auth_register_failed`, with the traceback logged.
    ("users.api.views", "RegisterAPIView.post", "Exception"),
    ("users.api.views", "RegisterAPIView.post", "DomainError"),
}


def _tree(module_name):
    return ast.parse(inspect.getsource(importlib.import_module(module_name)))


def _qualname(stack):
    return ".".join(node.name for node in stack)


def _walk_with_scope(tree):
    """Yield (node, enclosing class/function names) for every node."""

    def visit(node, stack):
        yield node, stack
        scoped = isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        for child in ast.iter_child_nodes(node):
            yield from visit(child, stack + [node] if scoped else stack)

    yield from visit(tree, [])


def test_the_scan_finds_the_view_modules():
    assert "site_manage.api.views" in VIEW_MODULES
    assert "users.api.views" in VIEW_MODULES


@pytest.mark.parametrize("module_name", VIEW_MODULES)
def test_views_import_no_model_class(module_name):
    module = importlib.import_module(module_name)
    model_names = [
        name
        for name, obj in vars(module).items()
        if inspect.isclass(obj) and issubclass(obj, models.Model)
    ]
    assert model_names == [], f"{module_name} imports models: {model_names}"


@pytest.mark.parametrize("module_name", VIEW_MODULES)
def test_views_never_query_write_or_open_transactions(module_name):
    offenders = []
    for node, _ in _walk_with_scope(_tree(module_name)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in FORBIDDEN_METHODS:
                offenders.append(f"line {node.lineno}: .{node.func.attr}()")
        if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRIBUTES:
            offenders.append(f"line {node.lineno}: .{node.attr}")
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            offenders.append(f"line {node.lineno}: {node.id}")
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "getattr"
            and len(node.args) >= 2
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value in FORBIDDEN_METHODS
        ):
            offenders.append(f"line {node.lineno}: getattr(..., {node.args[1].value!r})")
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] + [getattr(node, "module", "") or ""]
            if any(n == "django.db" or n.startswith("django.db.") for n in names):
                offenders.append(f"line {node.lineno}: imports django.db")
    assert offenders == [], f"{module_name}: {offenders}"


@pytest.mark.parametrize("module_name", VIEW_MODULES)
def test_views_do_not_catch_broad_or_domain_errors(module_name):
    offenders = []
    for node, stack in _walk_with_scope(_tree(module_name)):
        if not isinstance(node, ast.ExceptHandler) or node.type is None:
            if isinstance(node, ast.ExceptHandler):
                offenders.append(f"line {node.lineno}: bare except")
            continue
        types = node.type.elts if isinstance(node.type, ast.Tuple) else [node.type]
        for caught in types:
            name = getattr(caught, "id", getattr(caught, "attr", None))
            if name in FORBIDDEN_EXCEPTS and (
                (module_name, _qualname(stack), name) not in EXCEPT_ALLOWLIST
            ):
                offenders.append(f"line {node.lineno}: except {name} in {_qualname(stack)}")
    assert offenders == [], f"{module_name}: {offenders}"


def test_the_guard_catches_what_it_claims():
    sample = ast.parse(
        "def v(qs):\n"
        "    getattr(qs, 'filter')(a=1)\n"
        "    qs.objects.all()\n"
        "    try:\n        pass\n    except ValueError:\n        pass\n"
    )
    calls = [n for n, _ in _walk_with_scope(sample) if isinstance(n, ast.Call)]
    attrs = [n.attr for n, _ in _walk_with_scope(sample) if isinstance(n, ast.Attribute)]
    handlers = [n for n, _ in _walk_with_scope(sample) if isinstance(n, ast.ExceptHandler)]
    assert any(getattr(c.func, "id", None) == "getattr" for c in calls)
    assert "objects" in attrs
    assert handlers and handlers[0].type.id == "ValueError"
