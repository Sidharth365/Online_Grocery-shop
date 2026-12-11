from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Address, User
from store.cart import add_to_cart
from store.models import Cart, Category, Product

from .models import Coupon, DeliverySettings, Order
from .services import change_order_status, place_order


class OrderWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="buyer", email="buyer@example.com", password="Secret@12345",
        )
        self.address = Address.objects.create(
            user=self.user, full_name="Anand Nair", phone="9876543210",
            line1="Puthenveedu", city="Aruvikuzhy", district="Kottayam",
            pincode="686574", is_default=True,
        )
        self.category = Category.objects.create(name="Grocery", slug="grocery")
        self.product = Product.objects.create(
            name="Matta Rice", sku="RICE-1", category=self.category,
            price=Decimal("100.00"), discount_price=Decimal("90.00"), stock=20, unit="1 kg",
        )
        self.cart = Cart.objects.create(user=self.user)
        add_to_cart(self.cart, self.product, 2)

        settings_obj = DeliverySettings.load()
        settings_obj.delivery_charge = Decimal("30.00")
        settings_obj.free_delivery_above = Decimal("1000.00")
        settings_obj.min_order_value = Decimal("50.00")
        settings_obj.save()

    def test_order_totals_and_stock_are_server_calculated(self):
        order = place_order(
            user=self.user, cart=self.cart, address=self.address,
            payment_method=Order.PaymentMethod.COD,
        )
        self.assertEqual(order.subtotal, Decimal("180.00"))
        self.assertEqual(order.delivery_charge, Decimal("30.00"))
        self.assertEqual(order.total, Decimal("210.00"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 18)
        self.assertEqual(order.items.get().unit_price, Decimal("90.00"))
        self.assertFalse(self.cart.items.exists())

    def test_free_delivery_threshold(self):
        add_to_cart(self.cart, self.product, 10)
        order = place_order(
            user=self.user, cart=self.cart, address=self.address,
            payment_method=Order.PaymentMethod.COD,
        )
        self.assertEqual(order.delivery_charge, Decimal("0.00"))

    def test_coupon_discount_is_applied(self):
        coupon = Coupon.objects.create(
            code="SAVE10", discount_type=Coupon.DiscountType.PERCENT, value=Decimal("10"),
            min_order_value=Decimal("100"), max_discount=Decimal("50"),
            valid_from=timezone.now() - timedelta(days=1),
            valid_to=timezone.now() + timedelta(days=10),
        )
        order = place_order(
            user=self.user, cart=self.cart, address=self.address,
            payment_method=Order.PaymentMethod.COD, coupon=coupon,
        )
        self.assertEqual(order.discount, Decimal("18.00"))
        self.assertEqual(order.total, Decimal("192.00"))
        coupon.refresh_from_db()
        self.assertEqual(coupon.used_count, 1)

    def test_expired_coupon_is_rejected(self):
        coupon = Coupon.objects.create(
            code="OLD10", discount_type=Coupon.DiscountType.FLAT, value=Decimal("10"),
            valid_from=timezone.now() - timedelta(days=10),
            valid_to=timezone.now() - timedelta(days=1),
        )
        from .services import CheckoutError

        with self.assertRaises(CheckoutError):
            place_order(
                user=self.user, cart=self.cart, address=self.address,
                payment_method=Order.PaymentMethod.COD, coupon=coupon,
            )

    def test_cancellation_restores_stock(self):
        order = place_order(
            user=self.user, cart=self.cart, address=self.address,
            payment_method=Order.PaymentMethod.COD,
        )
        change_order_status(order, Order.Status.CANCELLED, user=self.user)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 20)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)

    def test_customer_cannot_view_another_customers_order(self):
        order = place_order(
            user=self.user, cart=self.cart, address=self.address,
            payment_method=Order.PaymentMethod.COD,
        )
        intruder = User.objects.create_user(
            username="other", email="other@example.com", password="Secret@12345",
        )
        self.client.force_login(intruder)
        response = self.client.get(reverse("orders:detail", args=[order.number]))
        self.assertEqual(response.status_code, 302)

    def test_checkout_requires_login(self):
        response = self.client.get(reverse("orders:checkout"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/auth/login/", response.url)
