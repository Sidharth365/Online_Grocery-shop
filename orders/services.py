"""Order domain logic: totals, placement, status transitions and notifications."""
import logging
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from store.apps import money
from store.models import Product

from .models import (
    Coupon,
    DeliverySettings,
    Notification,
    Order,
    OrderItem,
    OrderStatusHistory,
)

WALK_IN_USERNAME = "counter-customer"

logger = logging.getLogger(__name__)


class CheckoutError(Exception):
    """Raised when an order cannot be placed; message is user-safe."""


def calculate_totals(cart, coupon=None, settings_obj=None) -> dict:
    settings_obj = settings_obj or DeliverySettings.load()
    subtotal = money(cart.subtotal)
    discount = Decimal("0.00")
    if coupon:
        ok, message = coupon.validate_for(subtotal, cart.user)
        if ok:
            discount = coupon.discount_for(subtotal)
    charge = settings_obj.delivery_charge_for(subtotal - discount)
    total = money(max(subtotal - discount, Decimal("0")) + charge)
    return {
        "subtotal": subtotal,
        "discount": money(discount),
        "delivery_charge": money(charge),
        "total": total,
        "free_delivery_gap": money(max(settings_obj.free_delivery_above - subtotal, Decimal("0")))
        if settings_obj.free_delivery_above
        else Decimal("0.00"),
    }


def resolve_coupon(code: str):
    code = (code or "").strip().upper()
    if not code:
        return None
    return Coupon.objects.filter(code=code).first()


def whatsapp_link(number: str, message: str) -> str:
    digits = "".join(ch for ch in (number or "") if ch.isdigit())
    return f"https://wa.me/{digits}?text={quote(message)}"


def notify_shopkeepers(title: str, message: str, kind: str = "order", link: str = "") -> None:
    Notification.objects.create(user=None, title=title, message=message, kind=kind, link=link)


def notify_customer(user, title: str, message: str, kind: str = "order", link: str = "") -> None:
    if not user:
        return
    Notification.objects.create(user=user, title=title, message=message, kind=kind, link=link)


@transaction.atomic
def place_order(*, user, cart, address, payment_method: str, coupon=None, note: str = "") -> Order:
    """Create an order from the cart.

    Prices are recalculated from the database, stock is locked and re-validated,
    and stock is deducted atomically. Never trust totals posted by the browser.
    """
    settings_obj = DeliverySettings.load()
    items = list(cart.items.select_related("product"))
    if not items:
        raise CheckoutError("Your cart is empty.")

    product_ids = [item.product_id for item in items]
    locked = {
        p.pk: p for p in Product.objects.select_for_update().filter(pk__in=product_ids)
    }

    subtotal = Decimal("0.00")
    order_lines = []
    for item in items:
        product = locked.get(item.product_id)
        if not product or not product.is_active:
            raise CheckoutError(f"{item.product.name} is no longer available. Please remove it.")
        if item.quantity > product.stock:
            raise CheckoutError(
                f"Only {product.stock} unit(s) of {product.name} remain. Please update your cart."
            )
        unit_price = product.current_price
        subtotal += unit_price * item.quantity
        order_lines.append((product, item.quantity, unit_price))

    subtotal = money(subtotal)
    if subtotal < settings_obj.min_order_value:
        raise CheckoutError(
            f"Minimum order value is Rs.{settings_obj.min_order_value}. Please add a few more items."
        )

    discount = Decimal("0.00")
    if coupon:
        ok, message = coupon.validate_for(subtotal, user)
        if not ok:
            raise CheckoutError(message)
        discount = coupon.discount_for(subtotal)

    delivery_charge = settings_obj.delivery_charge_for(subtotal - discount)
    total = money(subtotal - discount + delivery_charge)

    if payment_method == Order.PaymentMethod.COD:
        if not settings_obj.cod_enabled:
            raise CheckoutError("Cash on Delivery is currently unavailable.")
        if settings_obj.cod_max_amount and total > settings_obj.cod_max_amount:
            raise CheckoutError(
                f"Cash on Delivery is limited to Rs.{settings_obj.cod_max_amount}. Please pay online."
            )
    elif payment_method == Order.PaymentMethod.ONLINE:
        if not settings_obj.online_payments_available:
            raise CheckoutError("Online payment is not configured yet. Please choose Cash on Delivery.")
    else:
        raise CheckoutError("Choose a valid payment method.")

    order = Order.objects.create(
        user=user,
        payment_method=payment_method,
        ship_full_name=address.full_name,
        ship_phone=address.phone,
        ship_address=address.one_line,
        ship_city=address.city,
        ship_pincode=address.pincode,
        subtotal=subtotal,
        discount=discount,
        delivery_charge=money(delivery_charge),
        total=total,
        coupon=coupon,
        customer_note=note.strip()[:500],
    )

    for product, quantity, unit_price in order_lines:
        OrderItem.objects.create(
            order=order,
            product=product,
            product_name=product.name,
            unit=product.unit,
            unit_price=unit_price,
            mrp=product.price,
            quantity=quantity,
            # product FK is set above
        )
        product.reduce_stock(quantity, user=user, reason=f"Order {order.number}")

    if coupon:
        Coupon.objects.filter(pk=coupon.pk).update(used_count=coupon.used_count + 1)

    OrderStatusHistory.objects.create(
        order=order, status=Order.Status.PLACED, note="Order received.", changed_by=user
    )
    cart.items.all().delete()

    notify_shopkeepers(
        f"New order {order.number}",
        f"{order.ship_full_name} placed an order worth Rs.{order.total} ({order.get_payment_method_display()}).",
        link=reverse("dashboard:order_detail", args=[order.number]),
    )
    notify_customer(
        user,
        f"Order {order.number} placed",
        "We have received your order and will confirm it shortly.",
        link=order.get_absolute_url(),
    )
    check_low_stock([p for p, _, _ in order_lines])
    return order


def check_low_stock(products) -> None:
    settings_obj = DeliverySettings.load()
    if not settings_obj.low_stock_alerts_enabled:
        return
    for product in products:
        product.refresh_from_db(fields=["stock"])
        threshold = product.low_stock_threshold or settings_obj.low_stock_threshold
        if product.stock <= threshold:
            count = Notification.objects.filter(
                user__isnull=True, kind=Notification.Kind.STOCK, is_read=False,
                message__startswith=f"{product.name}",
            ).count()
            if not count:
                notify_shopkeepers(
                    "Low stock alert",
                    f"{product.name} has only {product.stock} unit(s) left (threshold {threshold}).",
                    kind=Notification.Kind.STOCK,
                    link=reverse("dashboard:inventory"),
                )


def award_loyalty(order: Order) -> int:
    settings_obj = DeliverySettings.load()
    if not settings_obj.loyalty_enabled or not settings_obj.loyalty_points_per_100:
        return 0
    points = int(order.total / Decimal("100") * settings_obj.loyalty_points_per_100)
    if points <= 0:
        return 0
    profile = getattr(order.user, "profile", None)
    if profile:
        profile.add_loyalty_points(points)
    order.loyalty_points_awarded = points
    order.save(update_fields=["loyalty_points_awarded"])
    return points


@transaction.atomic
def change_order_status(order: Order, new_status: str, user=None, note: str = "") -> Order:
    valid = {choice for choice, _ in Order.Status.choices}
    if new_status not in valid:
        raise ValueError("Invalid order status.")
    if order.status == new_status:
        return order

    order = Order.objects.select_for_update().get(pk=order.pk)
    previous = order.status
    order.status = new_status
    if new_status == Order.Status.DELIVERED:
        order.delivered_at = timezone.now()
        if order.payment_method == Order.PaymentMethod.COD:
            order.payment_status = Order.PaymentStatus.PAID
    if new_status in {Order.Status.CANCELLED, Order.Status.REJECTED}:
        order.cancelled_at = timezone.now()
        for item in order.items.all():
            if item.product_id:
                item.product.restore_stock(
                    item.quantity, user=user, reason=f"Order {order.number} {new_status}"
                )
    order.save()

    OrderStatusHistory.objects.create(
        order=order, status=new_status, note=note[:240], changed_by=user
    )
    notify_customer(
        order.user,
        f"Order {order.number}: {order.get_status_display()}",
        note or f"Your order status changed from {previous} to {new_status}.",
        link=order.get_absolute_url(),
    )
    if new_status in {Order.Status.CANCELLED, Order.Status.REJECTED}:
        notify_shopkeepers(
            f"Order {order.number} {order.get_status_display().lower()}",
            f"{order.user.display_name} · Rs.{order.total}. Stock has been restored.",
            kind=Notification.Kind.ORDER,
            link=reverse("dashboard:order_detail", args=[order.number]),
        )
    if new_status == Order.Status.DELIVERED:
        award_loyalty(order)
    return order


def _walk_in_customer():
    """Shared account that owns counter sales (walk-in customers have no login)."""
    from django.contrib.auth import get_user_model

    User = get_user_model()
    user, created = User.objects.get_or_create(
        username=WALK_IN_USERNAME,
        defaults={
            "email": "counter@mathastores.local",
            "first_name": "Walk-in",
            "last_name": "Customer",
            "role": "customer",
            "is_active": False,
        },
    )
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
    return user


@transaction.atomic
def place_counter_sale(
    *, items, customer_name: str = "", phone: str = "",
    payment_method: str = Order.PaymentMethod.CASH, served_by=None,
    discount=Decimal("0.00"),
) -> Order:
    """Create an in-store sale.

    Item prices come from the database, stock is locked and re-validated, and
    stock is deducted immediately. Cash sales are marked paid; UPI sales stay
    pending until the shopkeeper confirms the money arrived.
    """
    if payment_method not in {Order.PaymentMethod.CASH, Order.PaymentMethod.UPI}:
        raise CheckoutError("Choose cash or UPI for a counter sale.")

    wanted: dict[int, int] = {}
    for row in items or []:
        try:
            product_id = int(row.get("product_id"))
            quantity = int(row.get("quantity", 1))
        except (TypeError, ValueError, AttributeError):
            raise CheckoutError("One of the cart items is invalid.")
        if quantity < 1 or quantity > 99:
            raise CheckoutError("Quantity must be between 1 and 99.")
        wanted[product_id] = wanted.get(product_id, 0) + quantity

    if not wanted:
        raise CheckoutError("Add at least one product to the sale.")
    if len(wanted) > 60:
        raise CheckoutError("Too many different products in one sale.")

    products = {
        p.pk: p for p in Product.objects.select_for_update().filter(pk__in=wanted)
    }
    lines = []
    subtotal = Decimal("0.00")
    for product_id, quantity in wanted.items():
        product = products.get(product_id)
        if not product or not product.is_active:
            raise CheckoutError("A product in this sale is no longer available.")
        if quantity > product.stock:
            raise CheckoutError(
                f"Only {product.stock} unit(s) of {product.name} left in stock."
            )
        subtotal += product.current_price * quantity
        lines.append((product, quantity))

    subtotal = money(subtotal)

    try:
        discount = money(Decimal(str(discount or "0")))
    except (InvalidOperation, TypeError, ValueError):
        raise CheckoutError("The discount on this bill is not valid.")
    if discount < 0:
        raise CheckoutError("The discount cannot be negative.")
    if discount > subtotal:
        raise CheckoutError("The discount cannot be more than the bill subtotal.")
    total = money(subtotal - discount)

    cash = payment_method == Order.PaymentMethod.CASH
    settings_obj = DeliverySettings.load()
    customer_name = (customer_name or "Walk-in customer").strip()[:120]
    phone = "".join(ch for ch in (phone or "") if ch.isdigit())[:15]
    now = timezone.now()

    order = Order.objects.create(
        user=_walk_in_customer(),
        channel=Order.Channel.COUNTER,
        payment_method=payment_method,
        payment_status=Order.PaymentStatus.PAID if cash else Order.PaymentStatus.PENDING,
        status=Order.Status.DELIVERED if cash else Order.Status.READY,
        served_by=served_by,
        ship_full_name=customer_name,
        ship_phone=phone or settings_obj.phone,
        ship_address="In-store purchase at MATHA STORES",
        ship_city="Aruvikuzhy",
        ship_pincode="686574",
        subtotal=subtotal,
        discount=discount,
        delivery_charge=Decimal("0.00"),
        total=total,
        delivered_at=now if cash else None,
    )

    for product, quantity in lines:
        OrderItem.objects.create(
            order=order,
            product=product,
            product_name=product.name,
            unit=product.unit,
            unit_price=product.current_price,
            mrp=product.price,
            quantity=quantity,
        )
        product.reduce_stock(quantity, user=served_by, reason=f"Counter sale {order.number}")

    OrderStatusHistory.objects.create(
        order=order,
        status=order.status,
        note="Counter sale — cash received" if cash else "Counter sale — awaiting UPI payment",
        changed_by=served_by,
    )
    check_low_stock([product for product, _ in lines])
    return order
