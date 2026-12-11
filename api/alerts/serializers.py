"""Serializers for alert channels."""
from rest_framework import serializers

from alerts.models import AlertChannel

URL_PREVIEW_LENGTH = 40


class AlertChannelSerializer(serializers.ModelSerializer):
    """Input: name, channel_type, target. The full webhook URL is never sent back, only its start:
    whoever has it can post to the client's channel."""

    channel_type_label = serializers.CharField(source="get_channel_type_display", read_only=True)
    target = serializers.CharField(max_length=500, write_only=True)
    target_preview = serializers.SerializerMethodField()

    class Meta:
        model = AlertChannel
        fields = ["id", "name", "channel_type", "channel_type_label", "target", "target_preview", "is_active", "created_at"]
        read_only_fields = ["is_active", "created_at"]

    def get_target_preview(self, channel):
        if channel.channel_type == AlertChannel.Type.EMAIL or len(channel.target) <= URL_PREVIEW_LENGTH:
            return channel.target
        return channel.target[:URL_PREVIEW_LENGTH] + "…"
