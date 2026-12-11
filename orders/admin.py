from django.contrib import admin

from .models import (
    Coupon,
    DeliverySettings,
    Notification,
    Order,
    OrderItem,
    OrderStatusHistory,
)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_name", "unit", "unit_price", "mrp", "quantity")


class OrderStatusInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    readonly_fields = ("status", "note", "changed_by", "created_at")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("number", "user", "channel", "status", "payment_method", "payment_status", "total", "placed_at")
    list_filter = ("channel", "status", "payment_method", "payment_status")
    search_fields = ("number", "ship_full_name", "ship_phone", "user__email")
    readonly_fields = ("number", "placed_at", "updated_at")
    inlines = [OrderItemInline, OrderStatusInline]


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ("code", "discount_type", "value", "min_order_value", "valid_to", "used_count", "is_active")
    list_filter = ("discount_type", "is_active")
    search_fields = ("code", "description")


@admin.register(DeliverySettings)
class DeliverySettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not DeliverySettings.objects.exists()


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "kind", "is_read", "created_at")
    list_filter = ("kind", "is_read")
    search_fields = ("title", "message")
