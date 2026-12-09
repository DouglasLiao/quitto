"""
Layer boundaries that are cheap to check statically (ADR 0009, ADR 0016).

- Serializers shape data; they never query. Counters come from selector
  annotations.
- The inner layers of `users` (everything but `api/` and the tests) never
  import `site_manage`: what they need from it is injected by the API layer.
- `integration.py` modules are facades: they delegate to selectors and
  commands and hold no ORM code of their own.
"""

import ast
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _rel(path: Path) -> str:
    return path.relative_to(BACKEND_ROOT).as_posix()


SERIALIZER_MODULES = sorted(BACKEND_ROOT.glob("*/api/serializers.py"))
INTEGRATION_MODULES = sorted(BACKEND_ROOT.glob("*/integration.py"))
USERS_INNER_MODULES = sorted(
    p
    for p in (BACKEND_ROOT / "users").rglob("*.py")
    if not {"api", "tests", "migrations"} & set(p.relative_to(BACKEND_ROOT).parts)
)


def _imported_modules(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(), filename=str(path))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


def _code_without_docstrings(path: Path) -> str:
    """The module's source with docstrings and comments stripped."""
    tree = ast.parse(path.read_text(), filename=str(path))
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if (
            isinstance(body, list)
            and body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            body[0] = ast.Pass()
    return ast.unparse(tree)


def test_the_scans_find_their_modules():
    assert {_rel(p) for p in SERIALIZER_MODULES} >= {
        "site_manage/api/serializers.py",
        "users/api/serializers.py",
    }
    assert {_rel(p) for p in INTEGRATION_MODULES} >= {
        "site_manage/integration.py",
        "users/integration.py",
    }
    inner = {_rel(p) for p in USERS_INNER_MODULES}
    assert "users/application/commands/company_manager.py" in inner
    assert "users/integration.py" in inner
    assert not any(name.startswith("users/api/") for name in inner)


@pytest.mark.parametrize("path", SERIALIZER_MODULES, ids=_rel)
def test_serializers_never_query(path):
    code = _code_without_docstrings(path)
    for forbidden in (".objects.", ".filter(", ".exclude(", ".count()", ".exists()"):
        assert forbidden not in code, f"{_rel(path)} uses {forbidden!r}"


@pytest.mark.parametrize("path", USERS_INNER_MODULES, ids=_rel)
def test_users_inner_layers_never_import_site_manage(path):
    offenders = [
        name
        for name in _imported_modules(path)
        if name == "site_manage" or name.startswith("site_manage.")
    ]
    assert offenders == [], f"{_rel(path)} imports {offenders}"


@pytest.mark.parametrize("path", INTEGRATION_MODULES, ids=_rel)
def test_integration_modules_only_delegate(path):
    code = _code_without_docstrings(path)
    assert ".objects" not in code, f"{_rel(path)} queries the ORM itself"
    models = [
        name for name in _imported_modules(path) if name.split(".")[-1] == "models"
    ]
    assert models == [], f"{_rel(path)} imports models: {models}"
