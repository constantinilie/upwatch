"""Serializers for credits."""
from rest_framework import serializers

from credits.models import CreditPack, CreditTransaction


class CreditTransactionSerializer(serializers.ModelSerializer):
    reason_label = serializers.CharField(source="get_reason_display")
    invoice_number = serializers.CharField(source="invoice.number", default=None)

    class Meta:
        model = CreditTransaction
        fields = ["id", "amount", "reason", "reason_label", "description", "invoice_number", "created_at"]


class CreditPackSerializer(serializers.ModelSerializer):
    class Meta:
        model = CreditPack
        fields = ["id", "name", "credits", "price", "currency"]
