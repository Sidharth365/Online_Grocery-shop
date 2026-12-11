import json
import logging
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from orders.models import Notification, Order
from orders.services import notify_customer, notify_shopkeepers, whatsapp_link

from . import services
from .models import Payment

logger = logging.getLogger("payments")


@login_required
def start(request, number):
    """Payment page that opens Razorpay Checkout for a pending online order."""
    order = get_object_or_404(Order, number=number, user=request.user)
    if order.payment_status == Order.PaymentStatus.PAID:
        messages.info(request, "This order is already paid.")
        return redirect("orders:success", number=order.number)
    if not services.is_configured():
        messages.error(
            request,
            "Online payment is not configured for this store yet. Your order is saved - "
            "please contact the store to pay.",
        )
        return redirect("orders:detail", number=order.number)
    return render(
        request,
        "payments/pay.html",
        {
            "order": order,
            "razorpay_key": settings.RAZORPAY_KEY_ID,
            "store": order,
        },
    )


@login_required
@require_POST
def create_order(request, number):
    order = get_object_or_404(Order, number=number, user=request.user)
    if order.payment_status == Order.PaymentStatus.PAID:
        return JsonResponse({"ok": False, "message": "Order already paid."}, status=400)
    try:
        data = services.create_provider_order(order)
    except services.PaymentError as exc:
        return JsonResponse({"ok": False, "message": str(exc)}, status=400)

    Payment.objects.create(
        order=order,
        provider_order_id=data["provider_order_id"],
        amount=order.total,
        currency=data["currency"],
        status=Payment.Status.CREATED,
    )
    return JsonResponse(
        {
            "ok": True,
            "key_id": data["key_id"],
            "provider_order_id": data["provider_order_id"],
            "amount": data["amount"],
            "currency": data["currency"],
            "name": "MATHA STORES",
            "description": f"Order {order.number}",
            "prefill": {"name": order.ship_full_name, "contact": order.ship_phone,
                        "email": order.user.email},
            "order_number": order.number,
            "verify_url": f"/payments/verify/{order.number}/",
            "success_url": f"/orders/{order.number}/success/",
        }
    )


@login_required
@require_POST
def verify(request, number):
    """Verify the Razorpay signature, then confirm the payment server-side."""
    order = get_object_or_404(Order, number=number, user=request.user)
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "message": "Invalid request."}, status=400)

    provider_order_id = payload.get("razorpay_order_id", "")
    payment_id = payload.get("razorpay_payment_id", "")
    signature = payload.get("razorpay_signature", "")

    if not all([provider_order_id, payment_id, signature]):
        return JsonResponse({"ok": False, "message": "Missing payment details."}, status=400)

    payment = Payment.objects.filter(
        order=order, provider_order_id=provider_order_id
    ).first()

    if not services.verify_payment_signature(
        provider_order_id=provider_order_id, payment_id=payment_id, signature=signature
    ):
        if payment:
            payment.status = Payment.Status.FAILED
            payment.failure_reason = "Signature verification failed"
            payment.save(update_fields=["status", "failure_reason", "updated_at"])
        order.payment_status = Order.PaymentStatus.FAILED
        order.save(update_fields=["payment_status"])
        logger.warning("Invalid Razorpay signature for order %s", order.number)
        return JsonResponse(
            {"ok": False, "message": "Payment verification failed. Please contact the store."},
            status=400,
        )

    # Signature is valid; confirm the captured amount with the gateway too.
    try:
        gateway_payment = services.fetch_payment(payment_id)
    except services.PaymentError as exc:
        return JsonResponse({"ok": False, "message": str(exc)}, status=400)

    expected_paise = int((Decimal(order.total) * 100).to_integral_value())
    if int(gateway_payment.get("amount", 0)) != expected_paise:
        logger.error(
            "Amount mismatch for order %s: gateway=%s expected=%s",
            order.number, gateway_payment.get("amount"), expected_paise,
        )
        return JsonResponse(
            {"ok": False, "message": "Paid amount does not match the order total."}, status=400
        )

    with transaction.atomic():
        if payment:
            payment.provider_payment_id = payment_id
            payment.signature = signature
            payment.status = Payment.Status.PAID
            payment.raw_response = gateway_payment
            payment.save()
        else:
            Payment.objects.create(
                order=order,
                provider_order_id=provider_order_id,
                provider_payment_id=payment_id,
                signature=signature,
                amount=order.total,
                status=Payment.Status.PAID,
                raw_response=gateway_payment,
            )
        order.payment_status = Order.PaymentStatus.PAID
        order.save(update_fields=["payment_status"])

    notify_shopkeepers(
        f"Payment received - {order.number}",
        f"Rs.{order.total} received online for order {order.number}.",
        kind=Notification.Kind.PAYMENT,
        link=f"/dashboard/orders/{order.number}/",
    )
    notify_customer(
        order.user,
        "Payment successful",
        f"We received Rs.{order.total} for order {order.number}.",
        kind=Notification.Kind.PAYMENT,
        link=order.get_absolute_url(),
    )
    return JsonResponse(
        {
            "ok": True,
            "message": "Payment successful.",
            "success_url": f"/orders/{order.number}/success/",
        }
    )


@csrf_exempt
@require_POST
def webhook(request):
    """Razorpay server webhook: payment.captured / payment.failed."""
    signature = request.headers.get("X-Razorpay-Signature", "")
    body = request.body
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        logger.error("Webhook received but RAZORPAY_WEBHOOK_SECRET is not set.")
        return JsonResponse({"ok": False, "message": "Webhook secret not configured."}, status=503)
    if not services.verify_webhook_signature(body, signature):
        logger.warning("Rejected Razorpay webhook with invalid signature.")
        return JsonResponse({"ok": False, "message": "Invalid signature."}, status=400)

    try:
        event = json.loads(body)
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "message": "Invalid JSON."}, status=400)

    event_type = event.get("event", "")
    entity = (
        event.get("payload", {}).get("payment", {}).get("entity", {})
    )
    provider_order_id = entity.get("order_id", "")
    payment_id = entity.get("id", "")

    order_number = entity.get("notes", {}).get("order_number", "")
    order = Order.objects.filter(number=order_number).first() if order_number else None
    if order is None and provider_order_id:
        payment = Payment.objects.filter(provider_order_id=provider_order_id).first()
        order = payment.order if payment else None
    if order is None:
        return JsonResponse({"ok": True, "message": "Order not found; ignored."})

    if event_type == "payment.captured" and order.payment_status != Order.PaymentStatus.PAID:
        Order.objects.filter(pk=order.pk).update(payment_status=Order.PaymentStatus.PAID)
        Payment.objects.filter(order=order, provider_order_id=provider_order_id).update(
            provider_payment_id=payment_id, status=Payment.Status.PAID
        )
        notify_shopkeepers(
            f"Payment captured - {order.number}",
            f"Razorpay confirmed Rs.{order.total} for {order.number}.",
            kind=Notification.Kind.PAYMENT,
            link=f"/dashboard/orders/{order.number}/",
        )
    elif event_type == "payment.failed":
        Payment.objects.filter(order=order, provider_order_id=provider_order_id).update(
            status=Payment.Status.FAILED,
            failure_reason=entity.get("error_description", "")[:240],
        )
        Order.objects.filter(pk=order.pk).update(payment_status=Order.PaymentStatus.FAILED)
        notify_shopkeepers(
            f"Payment failed - {order.number}",
            f"Online payment failed for {order.number}.",
            kind=Notification.Kind.PAYMENT,
            link=f"/dashboard/orders/{order.number}/",
        )

    return JsonResponse({"ok": True})


def whatsapp_support(request):
    return redirect(
        whatsapp_link(
            settings_store_number(), "Hi MATHA STORES, I need help with my order."
        )
    )


def settings_store_number():
    from orders.models import DeliverySettings

    return DeliverySettings.load().whatsapp_number
