"""The Monitor controller (like a MonitorsController in ASP.NET Web API).

A client sees only their own monitors; data comes through the injected MonitorService → MonitorRepository,
and MonitorSummarySerializer maps the database model (Monitor) to the API response.
On Post / Put, MonitorSerializer validates the body and shapes the response.
"""
from dependency_injector.wiring import Provide, inject
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.urls import reverse
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from config.container import Container
from monitoring.services import MonitorService

from .serializers import MonitorHistorySerializer, MonitorSerializer, MonitorSummarySerializer

PAGE_SIZE = 12  # a full dashboard grid of 3 or 4 cards per row


def _not_found(pk):
    return Response({"detail": f"Monitorul cu id {pk} nu există."}, status=status.HTTP_404_NOT_FOUND)


def _save(save, *args):
    """Runs create / update from services; a broken business rule becomes a 400 with field errors."""
    try:
        return save(*args)
    except ValidationError as error:
        raise serializers.ValidationError(serializers.as_serializer_error(error))


class MonitorAPIView(APIView):
    """Base controller: the DI container passes MonitorService to the constructor (constructor injection)."""

    @inject
    def __init__(self, monitor_service: MonitorService = Provide[Container.monitor_service], **kwargs):
        super().__init__(**kwargs)
        self.monitor_service = monitor_service


class MonitorListAPIView(MonitorAPIView):
    """/api/v1/monitors/"""

    def get(self, request):
        """Get: one page of the client's monitors → {count, page, num_pages, results}.

        Optional ?status=pending|up|down|paused, ?search=text (name, URL), ?sort=name|status|last_checked
        and ?page=N (out of range → last page). Each monitor carries its last 40 checks for the dashboard bar.
        """
        monitors = self.monitor_service.monitor_list_for_user(
            request.user,
            request.query_params.get("status"),
            request.query_params.get("search"),
            request.query_params.get("sort", "name"),
        )
        page = Paginator(monitors, PAGE_SIZE).get_page(request.query_params.get("page"))
        recent = self.monitor_service.recent_checks_by_monitor(page.object_list)
        return Response({
            "count": page.paginator.count,
            "page": page.number,
            "num_pages": page.paginator.num_pages,
            "results": MonitorSummarySerializer(page, many=True, context={"recent": recent}).data,
        })

    def post(self, request):
        """Post: adds a monitor for the client → 201 with the created monitor, or 400 with the errors."""
        serializer = MonitorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        monitor = _save(self.monitor_service.monitor_create_for_user, request.user, serializer.validated_data)
        monitor = self.monitor_service.monitor_get_for_user(monitor.pk, request.user)  # read again, with incident_count
        location = reverse("api:monitor_detail", args=[monitor.pk])
        return Response(MonitorSerializer(monitor).data, status=status.HTTP_201_CREATED, headers={"Location": location})


class MonitorDetailAPIView(MonitorAPIView):
    """/api/v1/monitors/<id>/"""

    def get(self, request, pk):
        """Get(int id): one of the client's monitors. Also 404 if the monitor exists but belongs to another client."""
        monitor = self.monitor_service.monitor_get_for_user(pk, request.user)
        if monitor is None:
            return _not_found(pk)
        return Response(MonitorSummarySerializer(monitor).data)

    def put(self, request, pk):
        """Put: updates one of the client's monitors → 200 with the updated monitor, 400 or 404."""
        monitor = self.monitor_service.monitor_get_for_user(pk, request.user)
        if monitor is None:
            return _not_found(pk)
        serializer = MonitorSerializer(monitor, data=request.data)
        serializer.is_valid(raise_exception=True)
        monitor = _save(self.monitor_service.monitor_update_for_user, monitor, serializer.validated_data)
        return Response(MonitorSerializer(monitor).data)

    def delete(self, request, pk):
        """Delete: soft delete of a client's monitor → 204 without body, or 404.

        The row stays in the database (is_deleted=True) together with its incidents and checks;
        afterwards Get / Get(id) / Put no longer find it and answer 404."""
        monitor = self.monitor_service.monitor_get_for_user(pk, request.user)
        if monitor is None:
            return _not_found(pk)
        _save(self.monitor_service.monitor_delete, monitor)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MonitorHistoryAPIView(MonitorAPIView):
    """/api/v1/monitors/<id>/history/"""

    def get(self, request, pk):
        """Uptime and average response time (24 h), the last 20 checks and the last 10 incidents; 404 if not the client's."""
        monitor = self.monitor_service.monitor_get_for_user(pk, request.user)
        if monitor is None:
            return _not_found(pk)
        return Response(MonitorHistorySerializer(self.monitor_service.monitor_history(monitor)).data)
