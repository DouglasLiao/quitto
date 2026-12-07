from django.test import TestCase

from app_emails.models import EmailTemplate
from app_emails.services import render_safe


class TestSafeTemplateRendering(TestCase):
    """FIX-3: DB-stored templates must not be rendered via the Django engine."""

    def test_django_tags_are_not_executed(self):
        template = EmailTemplate.objects.create(
            name="rce-probe",
            subject="Hello {{ name }}",
            html_content=(
                "<p>Hi {{ name }}</p>"
                "<p>{% csrf_token %}</p>"
                "<p>{% load static %}</p>"
            ),
        )

        rendered = render_safe(template.html_content, {"name": "Ada"})

        # Placeholder substituted...
        self.assertIn("Hi Ada", rendered)
        # ...but Django template tags survive literally (not executed).
        self.assertIn("{% csrf_token %}", rendered)
        self.assertIn("{% load static %}", rendered)

    def test_missing_keys_left_literal(self):
        rendered = render_safe("Hello {{ name }} / {{ missing }}", {"name": "Ada"})
        self.assertEqual(rendered, "Hello Ada / {{ missing }}")
