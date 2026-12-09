"""
B3: the published OpenAPI schema must generate cleanly.

Before B3, `manage.py spectacular` reported 75 warnings and 112 errors (views
whose serializer could not be guessed, an unresolved authenticator, method
fields without type hints). The Swagger UI silently dropped those endpoints'
bodies. `--fail-on-warn` makes any regression fail the suite.
"""

from django.core.management import call_command


def test_schema_generates_without_warnings_and_validates(tmp_path):
    call_command(
        "spectacular",
        "--validate",
        "--fail-on-warn",
        "--file",
        str(tmp_path / "schema.yml"),
    )
    assert (tmp_path / "schema.yml").stat().st_size > 0
