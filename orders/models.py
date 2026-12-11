from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from store.apps import money


class DeliverySettings(models.Model):
    """Singleton row holding store-wide delivery and feature configuration."""

    store_name = models.CharField(max_length=120, default="MATHA STORES")
    tagline = models.CharField(max_length=200, default="Everything your home needs, all in one place.")
    address = models.CharField(
        max_length=250,
        default="Aruvikuzhy, near Aruvikuzhy Waterfalls, Pallikathodu, Kottayam, Kerala",
    )
    phone = models.CharField(max_length=20, default="+91 90000 00000")
    whatsapp_number = models.CharField(
        max_length=15, default="919000000000",
        help_text="Digits with country code, e.g. 919876543210",
    )
    email = models.EmailField(default="orders@mathastores.in")
    opening_hours = models.CharField(max_length=120, default="7:00 AM - 9:30 PM, all days")

    delivery_charge = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal("30.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    free_delivery_above = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal("499.00"),
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Set 0 to always charge delivery.",
    )
    min_order_value = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal("99.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    cod_enabled = models.BooleanField(default=True)
    online_payment_enabled = models.BooleanField(default=True)
    cod_max_amount = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal("5000.00"),
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Orders above this amount cannot use Cash on Delivery.",
    )
    loyalty_points_per_100 = models.PositiveIntegerField(
        default=1, help_text="Loyalty points earned per Rs.100 of delivered value."
    )
    loyalty_enabled = models.BooleanField(default=True)
    coupons_enabled = models.BooleanField(default=True)
    whatsapp_notifications_enabled = models.BooleanField(default=True)
    low_stock_alerts_enabled = models.BooleanField(default=True)
    low_stock_threshold = models.PositiveIntegerField(default=10)
    invoice_prefix = models.CharField(max_length=10, default="MS")
    gstin = models.CharField("GSTIN", max_length=20, blank=True)
    upi_id = models.CharField(
        "UPI ID / VPA", max_length=80, blank=True,
        help_text="Used for the in-store UPI QR, e.g. mathastores@okhdfcbank",
    )
    upi_payee_name = models.CharField(
        max_length=120, blank=True,
        help_text="Name shown in the customer's UPI app. Defaults to the store name.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "delivery & store settings"
        verbose_name_plural = "delivery & store settings"

    def __str__(self):
        return "Store settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "DeliverySettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def delivery_charge_for(self, subtotal) -> Decimal:
        subtotal = Decimal(subtotal)
        if self.free_delivery_above and subtotal >= self.free_delivery_above:
            return money(0)
        if subtotal <= 0:
            return money(0)
        return money(self.delivery_charge)

    @property
    def online_payments_available(self) -> bool:
        return bool(self.online_payment_enabled and settings.ONLINE_PAYMENTS_AVAILABLE)


class Coupon(models.Model):
    class DiscountType(models.TextChoices):
        PERCENT = "percent", "Percentage"
        FLAT = "flat", "Flat amount"

    code = models.CharField(max_length=30, unique=True)
    description = models.CharField(max_length=200, blank=True)
    discount_type = models.CharField(max_length=10, choices=DiscountType.choices, default=DiscountType.PERCENT)
    value = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    min_order_value = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0"))
    max_discount = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True,
        help_text="Optional cap for percentage coupons.",
    )
    valid_from = models.DateTimeField(default=timezone.now)
    valid_to = models.DateTimeField()
    usage_limit = models.PositiveIntegerField(null=True, blank=True, help_text="Total redemptions allowed.")
    used_count = models.PositiveIntegerField(default=0)
    per_user_limit = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.code

    @property
    def is_live(self) -> bool:
        now = timezone.now()
        if not self.is_active or self.valid_from > now or self.valid_to < now:
            return False
        if self.usage_limit is not None and self.used_count >= self.usage_limit:
            return False
        return True

    def validate_for(self, subtotal, user=None):
        """Return (ok, message). Server-side validation used at checkout."""
        if not self.is_live:
            return False, "This coupon is not active or has expired."
        if subtotal < self.min_order_value:
            return False, f"Add items worth Rs.{self.min_order_value} to use {self.code}."
        if user and user.is_authenticated and self.per_user_limit:
            used = Order.objects.filter(user=user, coupon=self).exclude(
                status=Order.Status.CANCELLED
            ).count()
            if used >= self.per_user_limit:
                return False, "You have already used this coupon."
        return True, "Coupon applied."

    def discount_for(self, subtotal) -> Decimal:
        subtotal = Decimal(subtotal)
        if self.discount_type == self.DiscountType.PERCENT:
            discount = subtotal * self.value / Decimal("100")
        else:
            discount = self.value
        if self.max_discount:
            discount = min(discount, self.max_discount)
        return money(min(discount, subtotal))


class Order(models.Model):
    class Status(models.TextChoices):
        PLACED = "placed", "Order Placed"
        ACCEPTED = "accepted", "Order Accepted"
        PREPARING = "preparing", "Preparing"
        READY = "ready", "Ready for Delivery"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for Delivery"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"
        REJECTED = "rejected", "Rejected"

    class PaymentMethod(models.TextChoices):
        COD = "cod", "Cash on Delivery"
        ONLINE = "online", "Online Payment (Razorpay)"
        CASH = "cash", "Cash at counter"
        UPI = "upi", "UPI QR at counter"

    class Channel(models.TextChoices):
        WEB = "web", "Online order"
        COUNTER = "counter", "Counter sale"

    class PaymentStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    number = models.CharField(max_length=24, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLACED)
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices, default=PaymentMethod.COD)
    payment_status = models.CharField(max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    channel = models.CharField(max_length=10, choices=Channel.choices, default=Channel.WEB)
    served_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="counter_sales", help_text="Staff member who completed an in-store sale.",
    )

    # delivery snapshot - immutable even if the address is later edited
    ship_full_name = models.CharField(max_length=120)
    ship_phone = models.CharField(max_length=15)
    ship_address = models.TextField()
    ship_city = models.CharField(max_length=80)
    ship_pincode = models.CharField(max_length=6)

    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    delivery_charge = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0"))
    total = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    coupon = models.ForeignKey(Coupon, on_delete=models.SET_NULL, null=True, blank=True, related_name="orders")

    customer_note = models.TextField(blank=True)
    loyalty_points_awarded = models.PositiveIntegerField(default=0)
    placed_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-placed_at"]
        indexes = [models.Index(fields=["number"]), models.Index(fields=["user", "status"])]

    def __str__(self):
        return self.number

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = self._generate_number()
        super().save(*args, **kwargs)

    @staticmethod
    def _generate_number() -> str:
        from django.utils.crypto import get_random_string

        prefix = DeliverySettings.load().invoice_prefix or "MS"
        stamp = timezone.localtime().strftime("%Y%m%d")
        for _ in range(20):
            candidate = f"{prefix}-{stamp}-{get_random_string(4, '0123456789')}"
            if not Order.objects.filter(number=candidate).exists():
                return candidate
        return f"{prefix}-{stamp}-{timezone.now().strftime('%H%M%S')}"

    def get_absolute_url(self):
        return reverse("orders:detail", args=[self.number])

    @property
    def total_quantity(self) -> int:
        return sum(item.quantity for item in self.items.all())

    @property
    def is_cancellable(self) -> bool:
        return self.status in {
            self.Status.PLACED, self.Status.ACCEPTED, self.Status.PREPARING
        }

    @property
    def is_live(self) -> bool:
        return self.status not in {self.Status.DELIVERED, self.Status.CANCELLED, self.Status.REJECTED}

    @property
    def status_percent(self) -> int:
        flow = [
            self.Status.PLACED, self.Status.ACCEPTED, self.Status.PREPARING,
            self.Status.READY, self.Status.OUT_FOR_DELIVERY, self.Status.DELIVERED,
        ]
        if self.status in {self.Status.CANCELLED, self.Status.REJECTED}:
            return 100
        try:
            return int((flow.index(self.status) + 1) / len(flow) * 100)
        except ValueError:
            return 0

    @property
    def whatsapp_message(self) -> str:
        lines = [
            f"Hello {self.ship_full_name},",
            f"Your MATHA STORES order {self.number} is currently: {self.get_status_display()}.",
            f"Total: Rs.{self.total}",
        ]
        return "\n".join(lines)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("store.Product", on_delete=models.SET_NULL, null=True, related_name="order_items")
    product_name = models.CharField(max_length=160)
    unit = models.CharField(max_length=40, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    mrp = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.quantity} x {self.product_name}"

    @property
    def line_total(self):
        return money(self.unit_price * self.quantity)


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="history")
    status = models.CharField(max_length=20, choices=Order.Status.choices)
    note = models.CharField(max_length=240, blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name_plural = "order status history"

    def __str__(self):
        return f"{self.order.number} - {self.get_status_display()}"


class Notification(models.Model):
    class Kind(models.TextChoices):
        ORDER = "order", "Order"
        STOCK = "stock", "Low stock"
        PAYMENT = "payment", "Payment"
        OFFER = "offer", "Offer"
        SYSTEM = "system", "System"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="notifications", null=True, blank=True,
        help_text="Leave empty for shopkeeper/staff notifications.",
    )
    title = models.CharField(max_length=140)
    message = models.TextField()
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.SYSTEM)
    link = models.CharField(max_length=240, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
