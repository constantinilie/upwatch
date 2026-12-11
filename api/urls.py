"""API routes, one subfolder per entity (mounted under /api/v1/ in config/urls.py)."""
from django.urls import include, path

app_name = "api"

urlpatterns = [
    path("auth/", include("api.auth.urls")),
    path("monitors/", include("api.monitors.urls")),
    path("plans/", include("api.plans.urls")),
    path("credits/", include("api.credits.urls")),
    path("alerts/", include("api.alerts.urls")),
]
