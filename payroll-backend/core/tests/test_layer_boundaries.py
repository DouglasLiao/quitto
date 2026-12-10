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
LIFECYCLE_MODULES = sorted(
    p
    for p in (BACKEND_ROOT / "payroll_lifecycle").rglob("*.py")
    if not {"tests", "migrations"} & set(p.relative_to(BACKEND_ROOT).parts)
)
SITE_MANAGE_MODULES = sorted((BACKEND_ROOT / "site_manage").rglob("*.py"))
# What the event-sourced lifecycle study may use from site_manage (ADR 0018):
# the facade, plus the two pure domain modules that define the state machine.
LIFECYCLE_ALLOWED_FROM_SITE_MANAGE = {
    "site_manage.integration",
    "site_manage.domain.payroll_status",
    "site_manage.domain.exceptions",
}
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


@pytest.mark.parametrize("path", LIFECYCLE_MODULES, ids=_rel)
def test_the_lifecycle_study_reaches_site_manage_only_through_its_facade(path):
    offenders = [
        name
        for name in _imported_modules(path)
        if name.startswith("site_manage") and name not in LIFECYCLE_ALLOWED_FROM_SITE_MANAGE
    ]
    assert offenders == [], f"{_rel(path)} imports {offenders}"


@pytest.mark.parametrize("path", LIFECYCLE_MODULES, ids=_rel)
def test_the_lifecycle_domain_is_pure(path):
    if "domain" not in path.relative_to(BACKEND_ROOT).parts:
        pytest.skip("not a domain module")
    offenders = [
        name
        for name in _imported_modules(path)
        if name.startswith(("django", "rest_framework"))
        or ".infrastructure" in name
        or ".application" in name
    ]
    assert offenders == [], f"{_rel(path)} imports {offenders}"


@pytest.mark.parametrize("path", SITE_MANAGE_MODULES, ids=_rel)
def test_site_manage_never_imports_the_lifecycle_study(path):
    offenders = [n for n in _imported_modules(path) if n.startswith("payroll_lifecycle")]
    assert offenders == [], f"{_rel(path)} imports {offenders}"
