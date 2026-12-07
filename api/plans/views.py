"""Plans controller: the offer (public) and changing the client's plan."""
from dependency_injector.wiring import Provide, inject
from django.core.exceptions import ValidationError
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from billing.models import BillingCycle
from billing.services import BillingService
from config.container import Container


class BillingAPIView(APIView):
    """Base controller: the DI container passes BillingService to the constructor."""

    @inject
    def __init__(self, billing_service: BillingService = Provide[Container.billing_service], **kwargs):
        super().__init__(**kwargs)
        self.billing_service = billing_service


class PlanListAPIView(BillingAPIView):
    """GET /api/v1/plans/  the active plans with credits, limits and features (public, cached)."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response(self.billing_service.plan_catalog())


class SubscribeSerializer(serializers.Serializer):
    billing_cycle = serializers.ChoiceField(choices=BillingCycle.choices, default=BillingCycle.MONTHLY)


class PlanSubscribeAPIView(BillingAPIView):
    """POST /api/v1/plans/<id>/subscribe/  {billing_cycle} → 201: the client switches to this plan.

    The old subscription is cancelled; a paid plan issues a (simulated) invoice and adds its credits.
    """

    def post(self, request, pk):
        plan = self.billing_service.active_plan_get(pk)
        if plan is None:
            return Response({"detail": f"Planul cu id {pk} nu există."}, status=status.HTTP_404_NOT_FOUND)
        serializer = SubscribeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            subscription = self.billing_service.subscription_create(
                request.user, plan, serializer.validated_data["billing_cycle"]
            )
        except ValidationError as error:
            raise serializers.ValidationError(serializers.as_serializer_error(error))
        return Response(
            {"plan": plan.code, "billing_cycle": subscription.billing_cycle}, status=status.HTTP_201_CREATED
        )
