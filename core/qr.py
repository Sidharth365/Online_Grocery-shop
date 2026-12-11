"""UPI payment helpers for the in-store counter sale screen.

The QR encodes a standard UPI intent (`upi://pay?...`). Any UPI app can scan it
and pay the shop's VPA. The shopkeeper confirms receipt in the dashboard — the
platform never marks a counter payment as received on its own.
"""
import base64
import io
from decimal import Decimal
from urllib.parse import urlencode

import qrcode


def upi_payment_uri(amount, note: str, store) -> str | None:
    """Return a UPI intent URI, or None when no UPI ID is configured."""
    vpa = (store.upi_id or "").strip()
    if not vpa:
        return None
    payee = (store.upi_payee_name or store.store_name or "MATHA STORES").strip()
    params = {
        "pa": vpa,
        "pn": payee,
        "am": f"{Decimal(amount):.2f}",
        "cu": "INR",
        "tn": (note or "MATHA STORES purchase")[:50],
    }
    return "upi://pay?" + urlencode(params)


def qr_data_uri(text: str) -> str | None:
    """Render any string as a PNG QR code data URI."""
    if not text:
        return None
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=9,
        border=3,
    )
    qr.add_data(text)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#0b3a24", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def counter_upi_qr(amount, note: str, store) -> tuple[str | None, str | None]:
    """Return (upi_uri, qr_data_uri); both None when UPI is not configured."""
    uri = upi_payment_uri(amount, note, store)
    if not uri:
        return None, None
    return uri, qr_data_uri(uri)
