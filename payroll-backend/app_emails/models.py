import uuid

from django.db import models

from users.models import Company


class EmailTemplate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(
        max_length=100, unique=True, verbose_name="Template Name"
    )
    subject = models.CharField(max_length=255, verbose_name="Subject")
    html_content = models.TextField(verbose_name="HTML Content")
    text_content = models.TextField(
        blank=True, null=True, verbose_name="Text Content"
    )
    variables = models.JSONField(
        blank=True, null=True, verbose_name="Expected Variables"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Email Template"
        verbose_name_plural = "Email Templates"

    def __str__(self):
        return self.name


class EmailLog(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("sent", "Sent"),
        ("failed", "Failed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    template = models.ForeignKey(
        EmailTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Template",
    )
    to_email = models.EmailField(verbose_name="Recipient")
    subject = models.CharField(max_length=255, verbose_name="Subject")
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="pending", verbose_name="Status"
    )

    error_message = models.TextField(
        blank=True, null=True, verbose_name="Error Message"
    )
    context = models.JSONField(blank=True, null=True, verbose_name="Context")

    sent_at = models.DateTimeField(blank=True, null=True, verbose_name="Sent At")
    created_at = models.DateTimeField(auto_now_add=True)

    # Optional linking to tenant/company if needed for multi-tenancy visibility
    company = models.ForeignKey(
        Company, on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        verbose_name = "Email Log"
        verbose_name_plural = "Email Logs"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.to_email} - {self.subject} ({self.status})"
