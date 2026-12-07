from django.contrib import admin

from .models import CreditPack, CreditTransaction


@admin.register(CreditPack)
class CreditPackAdmin(admin.ModelAdmin):
    list_display = ["name", "credits", "price", "currency", "is_active", "sort_order"]
    list_editable = ["is_active"]


@admin.register(CreditTransaction)
class CreditTransactionAdmin(admin.ModelAdmin):
    list_display = ["user", "amount", "reason", "description", "created_at"]
    list_filter = ["reason"]
    search_fields = ["user__email"]
    date_hierarchy = "created_at"
