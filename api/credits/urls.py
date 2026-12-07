from django.urls import path

from . import views

urlpatterns = [
    path("", views.CreditSummaryAPIView.as_view(), name="credit_summary"),
    path("transactions/", views.CreditTransactionListAPIView.as_view(), name="credit_transactions"),
    path("packs/", views.CreditPackListAPIView.as_view(), name="credit_pack_list"),
    path("packs/<int:pk>/buy/", views.CreditPackBuyAPIView.as_view(), name="credit_pack_buy"),
]
