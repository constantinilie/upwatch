"""Data access layer for status pages. The only place that queries StatusPage through the ORM."""
from django.db.models import Count, Prefetch, Q

from .models import StatusPage, StatusPageMonitor


class StatusPageRepository:
    def _with_details(self):
        # soft-deleted monitors no longer appear on status pages, so they are not counted either
        visible = Q(page_monitors__monitor__is_deleted=False)
        return StatusPage.objects.select_related("user").annotate(monitor_count=Count("page_monitors", filter=visible))

    def get_all(self):
        return self._with_details().order_by("title")

    def get_by_id(self, pk):
        """A page, with its monitors (in display order) and each monitor's owner."""
        entries = (
            StatusPageMonitor.objects.filter(monitor__is_deleted=False).select_related("monitor").order_by("sort_order")
        )
        return (
            self._with_details()
            .prefetch_related(Prefetch("page_monitors", queryset=entries))
            .filter(pk=pk)
            .first()
        )

    def update(self, status_page, **fields):
        for field, value in fields.items():
            setattr(status_page, field, value)
        status_page.save(update_fields=[*fields, "updated_at"])
        return status_page

    def delete(self, status_page):
        """Hard delete: removes the row; its StatusPageMonitor links go with it (CASCADE)."""
        status_page.delete()
