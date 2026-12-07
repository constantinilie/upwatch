"""The Monitor controller (like a MonitorsController in ASP.NET Web API).

A client sees only their own monitors; data comes through monitoring/services.py → repository.py,
and MonitorSummarySerializer maps the database model (Monitor) to the API response.
On Post / Put, MonitorSerializer validates the body and shapes the response.
"""
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from monitoring import services as monitoring_services

from .serializers import MonitorSerializer, MonitorSummarySerializer


def _not_found(pk):
    return Response({"detail": f"Monitorul cu id {pk} nu există."}, status=status.HTTP_404_NOT_FOUND)


def _save(save, *args):
    """Runs create / update from services; a broken business rule becomes a 400 with field errors."""
    try:
        return save(*args)
    except ValidationError as error:
        raise serializers.ValidationError(serializers.as_serializer_error(error))


class MonitorListAPIView(APIView):
    """/api/v1/monitors/"""

    def get(self, request):
        """Get: the client's monitors; optional ?status=pending|up|down|paused and ?search=text (name, URL)."""
        monitors = monitoring_services.monitor_list_for_user(
            request.user, request.query_params.get("status"), request.query_params.get("search")
        )
        return Response(MonitorSummarySerializer(monitors, many=True).data)

    def post(self, request):
        """Post: adds a monitor for the client → 201 with the created monitor, or 400 with the errors."""
        serializer = MonitorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        monitor = _save(monitoring_services.monitor_create_for_user, request.user, serializer.validated_data)
        monitor = monitoring_services.monitor_get_for_user(monitor.pk, request.user)  # read again, with incident_count
        location = reverse("api:monitor_detail", args=[monitor.pk])
        return Response(MonitorSerializer(monitor).data, status=status.HTTP_201_CREATED, headers={"Location": location})


class MonitorDetailAPIView(APIView):
    """/api/v1/monitors/<id>/"""

    def get(self, request, pk):
        """Get(int id): one of the client's monitors. Also 404 if the monitor exists but belongs to another client."""
        monitor = monitoring_services.monitor_get_for_user(pk, request.user)
        if monitor is None:
            return _not_found(pk)
        return Response(MonitorSummarySerializer(monitor).data)

    def put(self, request, pk):
        """Put: updates one of the client's monitors → 200 with the updated monitor, 400 or 404."""
        monitor = monitoring_services.monitor_get_for_user(pk, request.user)
        if monitor is None:
            return _not_found(pk)
        serializer = MonitorSerializer(monitor, data=request.data)
        serializer.is_valid(raise_exception=True)
        monitor = _save(monitoring_services.monitor_update_for_user, monitor, serializer.validated_data)
        return Response(MonitorSerializer(monitor).data)

    def delete(self, request, pk):
        """Delete: soft delete of a client's monitor → 204 without body, or 404.

        The row stays in the database (is_deleted=True) together with its incidents and checks;
        afterwards Get / Get(id) / Put no longer find it and answer 404."""
        monitor = monitoring_services.monitor_get_for_user(pk, request.user)
        if monitor is None:
            return _not_found(pk)
        _save(monitoring_services.monitor_delete, monitor)
        return Response(status=status.HTTP_204_NO_CONTENT)
