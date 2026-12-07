from django.urls import path

from . import views

urlpatterns = [
    path("", views.PlanListAPIView.as_view(), name="plan_list"),
    path("<int:pk>/subscribe/", views.PlanSubscribeAPIView.as_view(), name="plan_subscribe"),
]
