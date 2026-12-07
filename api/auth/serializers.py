"""Serializers for authentication (JWT login and the current client)."""
import logging

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from rest_framework import exceptions, serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer

logger = logging.getLogger(__name__)


class ClientTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Login with email + password → {access, refresh}; staff accounts get no token."""

    def validate(self, attrs):
        # Emails are stored lowercase (see RegisterSerializer), so Ana@x.ro must log in as ana@x.ro.
        attrs[self.username_field] = attrs[self.username_field].strip().lower()
        email = attrs[self.username_field]
        try:
            data = super().validate(attrs)  # checks the email, the password and that the account is active; sets self.user
        except exceptions.AuthenticationFailed:
            logger.warning("Failed login for %s", email)  # never log the password
            raise
        if self.user.is_staff:
            logger.warning("Staff account %s tried to log in to the API", email)
            raise exceptions.AuthenticationFailed(
                "Conturile de staff nu au acces la API. Folosește back office-ul.", code="staff_not_allowed"
            )
        logger.info("Login: %s", email)
        return data


class ClientTokenRefreshSerializer(TokenRefreshSerializer):
    """Refresh → new access token; a token whose user was deleted gives 401, not a 500."""

    def validate(self, attrs):
        try:
            return super().validate(attrs)
        except get_user_model().DoesNotExist:  # simplejwt 5.5 uses objects.get() without handling it
            raise exceptions.AuthenticationFailed(
                "Contul pentru această sesiune nu mai există.", code="user_not_found"
            )


class MeSerializer(serializers.Serializer):
    """The authenticated client and the plan of their active subscription (null without one).

    The view passes the active subscription in context["subscription"].
    """

    id = serializers.IntegerField()
    email = serializers.EmailField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    timezone = serializers.CharField()
    date_joined = serializers.DateTimeField()
    plan = serializers.SerializerMethodField()

    def get_plan(self, user):
        subscription = self.context.get("subscription")
        if subscription is None:
            return None
        plan = subscription.plan
        return {
            "code": plan.code,
            "name": plan.name,
            "billing_cycle": subscription.billing_cycle,
            "current_period_end": subscription.current_period_end,
            "monthly_credits": plan.monthly_credits,
            "max_monitors": plan.max_monitors,
            "min_check_interval_sec": plan.min_check_interval_sec,
            "features": [feature.code for feature in plan.features.all()],
        }


class RegisterSerializer(serializers.Serializer):
    """Sign-up body. Checks only the shape of the data; account rules live in accounts/services.py."""

    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, style={"input_type": "password"})
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")

    def validate_email(self, email):
        # Stored lowercase so the same address cannot be registered twice with different casing.
        return email.strip().lower()

    def validate(self, attrs):
        # Run Django's AUTH_PASSWORD_VALIDATORS; an unsaved user lets the similarity check compare
        # the password with the email and the name.
        candidate = get_user_model()(email=attrs["email"], first_name=attrs["first_name"], last_name=attrs["last_name"])
        try:
            validate_password(attrs["password"], user=candidate)
        except ValidationError as error:
            raise serializers.ValidationError({"password": list(error.messages)})
        return attrs
