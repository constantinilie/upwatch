"""Credits controller: the client's balance, history and credit packs."""
from dependency_injector.wiring import Provide, inject
from django.core.exceptions import ValidationError
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from billing.services import BillingService
from config.container import Container
from credits.services import CreditService
from monitoring.services import MonitorService

from .serializers import CreditPackSerializer, CreditTransactionSerializer


class CreditAPIView(APIView):
    """Base controller: the DI container passes the services to the constructor."""

    @inject
    def __init__(
        self,
        credit_service: CreditService = Provide[Container.credit_service],
        billing_service: BillingService = Provide[Container.billing_service],
        monitor_service: MonitorService = Provide[Container.monitor_service],
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.credit_service = credit_service
        self.billing_service = billing_service
        self.monitor_service = monitor_service


class CreditSummaryAPIView(CreditAPIView):
    """GET /api/v1/credits/  balance, credits used this month, what the plan adds and what monitors cost."""

    def get(self, request):
        user = request.user
        subscription = self.billing_service.active_subscription_for_user(user)
        return Response({
            "balance": self.credit_service.balance(user),
            "used_this_month": self.credit_service.used_this_month(user),
            "monthly_credits": subscription.plan.monthly_credits if subscription else 0,
            "estimated_monthly_cost": self.monitor_service.estimated_monthly_credits(user),
        })


class CreditTransactionListAPIView(CreditAPIView):
    """GET /api/v1/credits/transactions/  the last 100 ledger lines, newest first."""

    def get(self, request):
        transactions = self.credit_service.transaction_list(request.user)
        return Response(CreditTransactionSerializer(transactions, many=True).data)


class CreditPackListAPIView(CreditAPIView):
    """GET /api/v1/credits/packs/  the packs on offer."""

    def get(self, request):
        return Response(CreditPackSerializer(self.credit_service.active_pack_list(), many=True).data)


class CreditPackBuyAPIView(CreditAPIView):
    """POST /api/v1/credits/packs/<id>/buy/  → 201 {invoice_number, balance} (payment is simulated)."""

    def post(self, request, pk):
        pack = self.credit_service.pack_get(pk)
        if pack is None:
            return Response({"detail": f"Pachetul cu id {pk} nu există."}, status=status.HTTP_404_NOT_FOUND)
        try:
            invoice = self.billing_service.buy_credit_pack(request.user, pack)
        except ValidationError as error:
            raise serializers.ValidationError(serializers.as_serializer_error(error))
        return Response(
            {"invoice_number": invoice.number, "balance": self.credit_service.balance(request.user)},
            status=status.HTTP_201_CREATED,
        )
