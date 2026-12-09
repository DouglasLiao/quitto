import logging
import re

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

from .models import EmailLog, EmailTemplate

logger = logging.getLogger(__name__)

# Matches Django-style {{ var }} placeholders with simple identifier names only.
# Django tags such as {% ... %} contain characters outside \w and are therefore
# never matched, so they are preserved literally (no template engine, no RCE).
_PLACEHOLDER_RE = re.compile(r"{{\s*(\w+)\s*}}")


class SafeDict(dict):
    """dict that leaves unknown placeholders literal instead of raising."""

    def __missing__(self, key):
        return "{{ %s }}" % key


def render_safe(template_string, context):
    """
    Safe placeholder substitution for DB-stored templates.

    Replaces {{ var }} with the matching context value. Unknown keys are left
    literal and Django template tags ({% ... %}) are never evaluated — the full
    template engine is NOT used, eliminating RCE via stored email templates.
    """
    if not template_string:
        return template_string
    safe = SafeDict(context or {})
    return _PLACEHOLDER_RE.sub(lambda m: str(safe[m.group(1)]), template_string)


class EmailSender:
    def send_email(
        self,
        to_email,
        subject,
        html_content,
        text_content=None,
        template_name=None,
        context=None,
        attachments=None,
        company=None,
    ):
        """
        Send an email and log it.
        """
        email_log = EmailLog.objects.create(
            to_email=to_email,
            subject=subject,
            status="pending",
            context=context,
            company=company,
        )

        if template_name:
            try:
                template = EmailTemplate.objects.get(name=template_name)
                email_log.template = template
                email_log.save()
            except EmailTemplate.DoesNotExist:
                logger.warning(
                    f"Template '{template_name}' not found. Logging but sending without template link."
                )

        try:
            # Create email object
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content or "Please enable HTML to view this email.",
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[to_email],
            )

            email.attach_alternative(html_content, "text/html")

            # Handle attachments
            # attachments should be a list of dicts: {'filename': str, 'content': bytes/str, 'content_type': str}
            # or a list of tuples (filename, content, mime_type)
            if attachments:
                for attachment in attachments:
                    if isinstance(attachment, dict):
                        email.attach(
                            attachment["filename"],
                            attachment["content"],
                            attachment.get("content_type"),
                        )
                    elif isinstance(attachment, (tuple, list)) and len(attachment) >= 2:
                        email.attach(*attachment)

            # Send email
            email.send()

            # Update log
            email_log.status = "sent"
            email_log.sent_at = timezone.now()
            email_log.save()

            logger.info("Email sent (template: %s)", template_name or "inline")
            return True

        except Exception as e:
            logger.error("Failed to send an email (template: %s)", template_name or "inline", exc_info=True)
            email_log.status = "failed"
            email_log.error_message = str(e)
            email_log.save()
            return False

    def send_from_template(
        self, template_name, to_email, context, attachments=None, company=None
    ):
        try:
            template = EmailTemplate.objects.get(name=template_name)

            # Render fields via safe placeholder substitution (no template engine).
            subject = render_safe(template.subject, context)
            html_content = render_safe(template.html_content, context)

            text_content = None
            if template.text_content:
                text_content = render_safe(template.text_content, context)

            return self.send_email(
                to_email=to_email,
                subject=subject,
                html_content=html_content,
                text_content=text_content,
                template_name=template_name,
                context=context,
                attachments=attachments,
                company=company,
            )

        except EmailTemplate.DoesNotExist:
            logger.error(f"Template '{template_name}' not found")
            return False
        except Exception as e:
            logger.error(
                f"Error rendering template '{template_name}': {e}", exc_info=True
            )
            return False
