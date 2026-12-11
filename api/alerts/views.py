"""The alert channel controller: a client's own channels (email, Discord, Slack, webhook)."""
from dependency_injector.wiring import Provide, inject
from django.core.exceptions import ValidationError
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from alerts.services import AlertService
from config.container import Container

from .serializers import AlertChannelSerializer


def _not_found(pk):
    return Response({"detail": f"Canalul cu id {pk} nu există."}, status=status.HTTP_404_NOT_FOUND)


def _run(action, *args):
    """A broken business rule from the service becomes a 400 with field errors."""
    try:
        return action(*args)
    except ValidationError as error:
        raise serializers.ValidationError(serializers.as_serializer_error(error))


class AlertAPIView(APIView):
    @inject
    def __init__(self, alert_service: AlertService = Provide[Container.alert_service], **kwargs):
        super().__init__(**kwargs)
        self.alert_service = alert_service


class AlertChannelListAPIView(AlertAPIView):
    """/api/v1/alerts/channels/"""

    def get(self, request):
        return Response(AlertChannelSerializer(self.alert_service.channel_list(request.user), many=True).data)

    def post(self, request):
        """Adds a channel (plan limits apply) and links it to all of the client's monitors → 201."""
        serializer = AlertChannelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        channel = _run(self.alert_service.channel_create, request.user, serializer.validated_data)
        return Response(AlertChannelSerializer(channel).data, status=status.HTTP_201_CREATED)


class AlertChannelDetailAPIView(AlertAPIView):
    """/api/v1/alerts/channels/<id>/"""

    def delete(self, request, pk):
        channel = self.alert_service.channel_get(pk, request.user)
        if channel is None:
            return _not_found(pk)
        self.alert_service.channel_delete(channel)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AlertChannelTestAPIView(AlertAPIView):
    """/api/v1/alerts/channels/<id>/test/  sends a test message now → 200, or 400 with the delivery error."""

    def post(self, request, pk):
        channel = self.alert_service.channel_get(pk, request.user)
        if channel is None:
            return _not_found(pk)
        _run(self.alert_service.channel_test, channel)
        return Response({"detail": "Mesajul de test a fost trimis."})
