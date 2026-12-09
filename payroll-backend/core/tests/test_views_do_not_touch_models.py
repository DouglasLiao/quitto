"""
Views never touch models (ADR 0015, ADR 0016).

Every read goes through `application/queries/selectors.py` and every write
through `application/commands/`. A views module may not import a model class,
query a manager, or catch `Model.DoesNotExist`: a selector returning `None`
expresses "not found" instead.

Enums such as `UserRole` are fine: they are choices, not models.
"""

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


# ADR 0016: no queryset refinement, no write, no transaction either. Filters
# belong in a selector, writes and their rules in a command.
FORBIDDEN_IN_VIEWS = (
    ".objects.",
    ".DoesNotExist",
    "get_object_or_404(",
    ".filter(",
    ".exclude(",
    ".update(",
    ".delete()",
    "refresh_from_db",
    "transaction.atomic",
    "from django.db",
)


@pytest.mark.parametrize("module_name", VIEW_MODULES)
def test_views_never_query_write_or_open_transactions(module_name):
    source = inspect.getsource(importlib.import_module(module_name))
    for forbidden in FORBIDDEN_IN_VIEWS:
        assert forbidden not in source, f"{module_name} uses {forbidden!r}"
