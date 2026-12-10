from rest_framework import serializers

from payroll_lifecycle.application.commands.handlers import ACTIONS
from payroll_lifecycle.infrastructure.models import PayrollTimelineEntry


class LifecycleTransitionRequestSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=ACTIONS)


class PayrollTimelineEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = PayrollTimelineEntry
        fields = ["version", "event_type", "status_after", "actor_id", "occurred_at"]
        read_only_fields = fields
