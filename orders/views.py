from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import Address
from store.cart import add_to_cart, cart_summary, get_cart

from .forms import CouponForm
from .models import DeliverySettings, Order, OrderStatusHistory
from .services import (
    CheckoutError,
    calculate_totals,
    change_order_status,
    place_order,
    resolve_coupon,
    whatsapp_link,
)

COUPON_SESSION_KEY = "checkout_coupon"


def _current_coupon(request):
    code = request.session.get(COUPON_SESSION_KEY)
    if not code:
        return None
    coupon = resolve_coupon(code)
    if not coupon or not coupon.is_live:
        request.session.pop(COUPON_SESSION_KEY, None)
        return None
    return coupon


@login_required
def checkout(request):
    cart = get_cart(request)
    summary = cart_summary(cart)
    if not cart.items.exists():
        messages.info(request, "Your cart is empty. Add a few groceries first.")
        return redirect("store:cart")

    settings_obj = DeliverySettings.load()
    addresses = request.user.addresses.all()
    coupon = _current_coupon(request)
    totals = calculate_totals(cart, coupon, settings_obj)

    if totals["subtotal"] < settings_obj.min_order_value:
        messages.warning(
            request,
            f"Minimum order value is Rs.{settings_obj.min_order_value}. Add items worth "
            f"Rs.{settings_obj.min_order_value - totals['subtotal']} more to checkout.",
        )
        return redirect("store:cart")

    if request.method == "POST":
        address_id = request.POST.get("address_id")
        if not address_id:
            messages.error(request, "Please choose a delivery address.")
            return redirect("orders:checkout")
        address = get_object_or_404(Address, pk=address_id, user=request.user)
        method = request.POST.get("payment_method", Order.PaymentMethod.COD)
        note = request.POST.get("customer_note", "")

        try:
            order = place_order(
                user=request.user,
                cart=cart,
                address=address,
                payment_method=method,
                coupon=coupon,
                note=note,
            )
        except CheckoutError as exc:
            messages.error(request, str(exc))
            return redirect("orders:checkout")

        request.session.pop(COUPON_SESSION_KEY, None)
        if order.payment_method == Order.PaymentMethod.ONLINE:
            return redirect("payments:start", number=order.number)
        messages.success(request, f"Order {order.number} placed successfully.")
        return redirect("orders:success", number=order.number)

    return render(
        request,
        "orders/checkout.html",
        {
            "cart": cart,
            "items": summary["items"],
            "subtotal": totals["subtotal"],
            "discount": totals["discount"],
            "delivery_charge": totals["delivery_charge"],
            "total": totals["total"],
            "savings": summary["savings"],
            "count": summary["count"],
            "addresses": addresses,
            "coupon": coupon,
            "coupon_form": CouponForm(initial={"code": coupon.code if coupon else ""}),
            "store": settings_obj,
            "cod_available": settings_obj.cod_enabled
            and totals["total"] <= settings_obj.cod_max_amount,
        },
    )


@login_required
@require_POST
def coupon_apply(request):
    cart = get_cart(request)
    if not cart.items.exists():
        messages.error(request, "Add products to your cart before applying a coupon.")
        return redirect("store:cart")

    form = CouponForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a valid coupon code.")
        return redirect("orders:checkout")

    coupon = resolve_coupon(form.cleaned_data["code"])
    if not coupon:
        messages.error(request, "That coupon code does not exist.")
        return redirect("orders:checkout")

    ok, message = coupon.validate_for(cart.subtotal, request.user)
    if not ok:
        messages.error(request, message)
        return redirect("orders:checkout")

    request.session[COUPON_SESSION_KEY] = coupon.code
    messages.success(request, f"{coupon.code} applied - you saved Rs.{coupon.discount_for(cart.subtotal)}.")
    return redirect("orders:checkout")


@login_required
@require_POST
def coupon_remove(request):
    request.session.pop(COUPON_SESSION_KEY, None)
    messages.info(request, "Coupon removed.")
    return redirect("orders:checkout")


@login_required
def order_success(request, number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items"), number=number, user=request.user
    )
    whatsapp_url = whatsapp_link(
        DeliverySettings.load().whatsapp_number,
        f"Hi MATHA STORES, I have a question about order {order.number}.",
    )
    return render(
        request, "orders/success.html", {"order": order, "whatsapp_url": whatsapp_url}
    )


@login_required
def order_list(request):
    status = request.GET.get("status", "")
    orders = request.user.orders.prefetch_related("items").all()
    if status:
        orders = orders.filter(status=status)
    return render(
        request,
        "orders/order_list.html",
        {"orders": orders, "status_filter": status, "statuses": Order.Status.choices},
    )


@login_required
def order_detail(request, number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items", "history"), number=number
    )
    if order.user_id != request.user.pk and not (
        request.user.is_shopkeeper or request.user.is_staff
    ):
        messages.error(request, "You are not allowed to view that order.")
        return redirect("orders:list")

    statuses = [
        (Order.Status.PLACED, "Order Placed"),
        (Order.Status.ACCEPTED, "Accepted"),
        (Order.Status.PREPARING, "Preparing"),
        (Order.Status.READY, "Ready"),
        (Order.Status.OUT_FOR_DELIVERY, "On the way"),
        (Order.Status.DELIVERED, "Delivered"),
    ]
    reached = {item.status for item in order.history.all()}
    timeline = []
    for value, label in statuses:
        state = "done" if value in reached else "pending"
        if value == order.status:
            state = "current"
        timeline.append({"value": value, "label": label, "state": state})

    return render(
        request,
        "orders/order_detail.html",
        {
            "order": order,
            "timeline": timeline,
            "whatsapp_url": whatsapp_link(
                DeliverySettings.load().whatsapp_number,
                f"Hi MATHA STORES, I need help with order {order.number}.",
            ),
        },
    )


@login_required
@require_POST
def order_cancel(request, number):
    order = get_object_or_404(Order, number=number, user=request.user)
    if not order.is_cancellable:
        messages.error(request, "This order can no longer be cancelled. Please contact the store.")
        return redirect("orders:detail", number=order.number)
    change_order_status(
        order, Order.Status.CANCELLED, user=request.user, note="Cancelled by customer."
    )
    messages.success(request, f"Order {order.number} cancelled. Stock has been restored.")
    return redirect("orders:detail", number=order.number)


@login_required
def order_invoice(request, number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items"), number=number
    )
    if order.user_id != request.user.pk and not (
        request.user.is_shopkeeper or request.user.is_staff
    ):
        messages.error(request, "You are not allowed to view that invoice.")
        return redirect("orders:list")
    return render(
        request,
        "orders/invoice.html",
        {"order": order, "store": DeliverySettings.load()},
    )


@login_required
@require_POST
def reorder(request, number):
    order = get_object_or_404(Order.objects.prefetch_related("items"), number=number, user=request.user)
    cart = get_cart(request)
    added, skipped = 0, []
    for item in order.items.all():
        product = item.product
        if not product or not product.is_active or product.stock <= 0:
            skipped.append(item.product_name)
            continue
        ok, _ = add_to_cart(cart, product, min(item.quantity, product.stock))
        if ok:
            added += 1
        else:
            skipped.append(item.product_name)

    if added:
        messages.success(request, f"{added} item(s) added back to your cart.")
    if skipped:
        messages.warning(request, "Unavailable: " + ", ".join(skipped))
    return redirect("store:cart")
