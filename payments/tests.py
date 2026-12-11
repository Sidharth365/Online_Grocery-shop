import hashlib
import hmac

from django.test import TestCase, override_settings

from payments.services import verify_payment_signature, verify_webhook_signature


@override_settings(RAZORPAY_KEY_ID="rzp_test_demo", RAZORPAY_KEY_SECRET="test_secret")
class PaymentSignatureTests(TestCase):
    def test_valid_signature_is_accepted(self):
        expected = hmac.new(
            b"test_secret", b"order_ABC123|pay_XYZ987", hashlib.sha256
        ).hexdigest()
        self.assertTrue(
            verify_payment_signature(
                provider_order_id="order_ABC123",
                payment_id="pay_XYZ987",
                signature=expected,
            )
        )

    def test_tampered_signature_is_rejected(self):
        self.assertFalse(
            verify_payment_signature(
                provider_order_id="order_ABC123",
                payment_id="pay_XYZ987",
                signature="deadbeef",
            )
        )

    @override_settings(RAZORPAY_WEBHOOK_SECRET="hook_secret")
    def test_webhook_signature(self):
        body = b'{"event":"payment.captured"}'
        signature = hmac.new(b"hook_secret", body, hashlib.sha256).hexdigest()
        self.assertTrue(verify_webhook_signature(body, signature))
        self.assertFalse(verify_webhook_signature(body, "wrong"))

    def test_webhook_rejected_without_secret(self):
        self.assertFalse(verify_webhook_signature(b"{}", "anything"))
