"""Razorpay integration.

Nothing is simulated: orders are created through Razorpay's REST API and a
payment is only accepted after its HMAC signature is verified with the account
secret. When keys are absent, online payment is unavailable and the UI hides it.
"""
import hashlib
import hmac
import logging
from decimal import Decimal

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

RAZORPAY_API = "https://api.razorpay.com/v1"


class PaymentError(Exception):
    """User-safe payment failure."""


def is_configured() -> bool:
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


def _auth():
    return (settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)


def create_provider_order(order) -> dict:
    if not is_configured():
        raise PaymentError("Online payments are not configured. Please choose Cash on Delivery.")
    if order.payment_status == order.PaymentStatus.PAID:
        raise PaymentError("This order is already paid.")

    payload = {
        "amount": int((Decimal(order.total) * 100).to_integral_value()),
        "currency": settings.RAZORPAY_CURRENCY,
        "receipt": order.number,
        "notes": {
            "order_number": order.number,
            "customer": order.ship_full_name,
            "phone": order.ship_phone,
        },
    }
    try:
        response = requests.post(
            f"{RAZORPAY_API}/orders", json=payload, auth=_auth(), timeout=15
        )
    except requests.RequestException as exc:
        logger.exception("Razorpay order request failed for %s", order.number)
        raise PaymentError("Could not reach the payment gateway. Please try again.") from exc

    if response.status_code >= 400:
        logger.error("Razorpay order error %s: %s", response.status_code, response.text[:500])
        raise PaymentError("The payment gateway rejected this request. Please retry.")

    data = response.json()
    return {
        "provider_order_id": data["id"],
        "amount": data["amount"],
        "currency": data.get("currency", "INR"),
        "key_id": settings.RAZORPAY_KEY_ID,
    }


def verify_payment_signature(*, provider_order_id: str, payment_id: str, signature: str) -> bool:
    """HMAC-SHA256(order_id|payment_id, key_secret) must equal the signature."""
    if not is_configured():
        return False
    expected = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode(),
        f"{provider_order_id}|{payment_id}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature or "")


def verify_webhook_signature(body: bytes, signature: str) -> bool:
    secret = settings.RAZORPAY_WEBHOOK_SECRET
    if not secret:
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature or "")


def fetch_payment(payment_id: str) -> dict:
    """Fetch payment state directly from Razorpay for server-side confirmation."""
    if not is_configured():
        raise PaymentError("Online payments are not configured.")
    try:
        response = requests.get(
            f"{RAZORPAY_API}/payments/{payment_id}", auth=_auth(), timeout=15
        )
    except requests.RequestException as exc:
        logger.exception("Razorpay fetch failed for %s", payment_id)
        raise PaymentError("Could not verify the payment with the gateway.") from exc
    if response.status_code >= 400:
        raise PaymentError("The payment could not be found at the gateway.")
    return response.json()
