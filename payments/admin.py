from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("order", "provider", "amount", "status", "provider_payment_id", "created_at")
    list_filter = ("provider", "status")
    search_fields = ("order__number", "provider_order_id", "provider_payment_id")
    readonly_fields = ("created_at", "updated_at", "raw_response")
