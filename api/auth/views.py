"""Authentication controllers. Tokens are JWT (see SIMPLE_JWT in settings)."""
from dependency_injector.wiring import Provide, inject
from django.core.exceptions import ValidationError
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from accounts.services import AccountService
from billing.services import BillingService
from config.container import Container

from .serializers import ClientTokenObtainPairSerializer, MeSerializer, RegisterSerializer


class LoginAPIView(TokenObtainPairView):
    """POST /api/v1/auth/token/  {email, password} → {access, refresh}"""

    serializer_class = ClientTokenObtainPairSerializer
    throttle_scope = "login"  # rate limit per IP, see DEFAULT_THROTTLE_RATES in settings


class MeAPIView(APIView):
    """GET /api/v1/auth/me/  the client from the token and their plan."""

    @inject
    def __init__(self, billing_service: BillingService = Provide[Container.billing_service], **kwargs):
        super().__init__(**kwargs)
        self.billing_service = billing_service

    def get(self, request):
        subscription = self.billing_service.active_subscription_for_user(request.user)
        return Response(MeSerializer(request.user, context={"subscription": subscription}).data)


class RegisterAPIView(APIView):
    """POST /api/v1/auth/register/  {email, password, first_name?, last_name?} → 201 {access, refresh}

    Public endpoint: no token is required (it overrides the default IsClient permission).
    The new client is logged in right away, so the response has the same shape as the login.
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "register"  # rate limit per IP, see DEFAULT_THROTTLE_RATES in settings

    @inject
    def __init__(self, account_service: AccountService = Provide[Container.account_service], **kwargs):
        super().__init__(**kwargs)
        self.account_service = account_service

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = self.account_service.client_register(**serializer.validated_data)
        except ValidationError as error:
            # A broken business rule (e.g. email already taken) becomes a 400 with field errors.
            raise serializers.ValidationError(serializers.as_serializer_error(error))

        refresh = RefreshToken.for_user(user)
        return Response({"access": str(refresh.access_token), "refresh": str(refresh)}, status=status.HTTP_201_CREATED)
