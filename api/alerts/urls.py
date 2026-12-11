from django.urls import path

from . import views

urlpatterns = [
    path("channels/", views.AlertChannelListAPIView.as_view(), name="alert_channel_list"),
    path("channels/<int:pk>/", views.AlertChannelDetailAPIView.as_view(), name="alert_channel_detail"),
    path("channels/<int:pk>/test/", views.AlertChannelTestAPIView.as_view(), name="alert_channel_test"),
]
