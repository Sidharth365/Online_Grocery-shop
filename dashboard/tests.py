import json
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from orders.models import DeliverySettings, Order
from store.models import Category, Product


class CounterSaleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            username="posowner", email="pos@mathastores.in", password="Owner@12345",
            role=User.Role.SHOPKEEPER, is_staff=True,
        )
        cls.customer = User.objects.create_user(
            username="poscustomer", email="customer@example.com", password="Cust@12345",
        )
        cls.category = Category.objects.create(name="Grocery", slug="grocery")
        cls.rice = Product.objects.create(
            name="Matta Rice", sku="POS-1", category=cls.category,
            price=Decimal("100.00"), discount_price=Decimal("80.00"), stock=20, unit="1 kg",
        )
        cls.soap = Product.objects.create(
            name="Bath Soap", sku="POS-2", category=cls.category,
            price=Decimal("40.00"), stock=5, unit="100 g",
        )
        cls.empty = Product.objects.create(
            name="Lemon", sku="POS-3", category=cls.category,
            price=Decimal("20.00"), stock=0, unit="4 pcs",
        )
        store = DeliverySettings.load()
        store.upi_id = ""
        store.save()

    def login(self):
        self.client.force_login(self.owner)

    def checkout(self, items, method="cash", **extra):
        payload = {"items": items, "payment_method": method, **extra}
        return self.client.post(
            reverse("dashboard:counter_checkout"),
            data=json.dumps(payload),
            content_type="application/json",
        )

    def test_counter_screen_renders_for_shopkeeper(self):
        self.login()
        response = self.client.get(reverse("dashboard:counter"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Counter sale")

    def test_customer_cannot_open_counter(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse("dashboard:counter")).status_code, 403)
        self.assertEqual(
            self.client.post(
                reverse("dashboard:counter_checkout"),
                data=json.dumps({"items": [], "payment_method": "cash"}),
                content_type="application/json",
            ).status_code,
            403,
        )

    def test_products_api_excludes_out_of_stock(self):
        self.login()
        response = self.client.get(reverse("dashboard:counter_products"), {"q": "rice"})
        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["products"][0]["sku"], "POS-1")
        response = self.client.get(reverse("dashboard:counter_products"))
        skus = [p["sku"] for p in response.json()["products"]]
        self.assertNotIn("POS-3", skus)

    def test_cash_sale_uses_server_prices_and_reduces_stock(self):
        self.login()
        response = self.checkout(
            [{"product_id": self.rice.pk, "quantity": 2}, {"product_id": self.soap.pk, "quantity": 1}],
            customer_name="Anand",
            phone="9876543210",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        order = Order.objects.get(number=data["order_number"])
        self.assertEqual(order.channel, Order.Channel.COUNTER)
        self.assertEqual(order.payment_method, Order.PaymentMethod.CASH)
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(order.status, Order.Status.DELIVERED)
        self.assertEqual(order.subtotal, Decimal("200.00"))
        self.assertEqual(order.delivery_charge, Decimal("0.00"))
        self.assertEqual(order.total, Decimal("200.00"))
        self.assertEqual(order.ship_full_name, "Anand")
        self.assertEqual(order.served_by, self.owner)
        self.rice.refresh_from_db()
        self.soap.refresh_from_db()
        self.assertEqual(self.rice.stock, 18)
        self.assertEqual(self.soap.stock, 4)

    def test_checkout_returns_today_counter_totals(self):
        self.login()
        first = self.checkout([{"product_id": self.soap.pk, "quantity": 1}]).json()
        self.assertEqual(first["today_bills"], 1)
        self.assertEqual(first["today_total"], "40.00")
        second = self.checkout([{"product_id": self.rice.pk, "quantity": 1}]).json()
        self.assertEqual(second["today_bills"], 2)
        self.assertEqual(second["today_total"], "120.00")
        self.assertEqual(
            Order.objects.filter(channel=Order.Channel.COUNTER).count(), 2
        )

    def test_receipt_offers_whatsapp_bill_for_phone_customer(self):
        self.login()
        data = self.checkout(
            [{"product_id": self.rice.pk, "quantity": 1}],
            customer_name="Joseph",
            phone="98765 43210",
        ).json()
        receipt = self.client.get(data["receipt_url"])
        self.assertContains(receipt, "wa.me/919876543210")
        self.assertContains(receipt, "WhatsApp bill")

    def test_discount_reduces_total_and_shows_on_receipt(self):
        self.login()
        data = self.checkout(
            [{"product_id": self.rice.pk, "quantity": 1}], discount="15.50"
        ).json()
        self.assertEqual(data["total"], "64.50")
        order = Order.objects.get(number=data["order_number"])
        self.assertEqual(order.subtotal, Decimal("80.00"))
        self.assertEqual(order.discount, Decimal("15.50"))
        self.assertEqual(order.total, Decimal("64.50"))
        receipt = self.client.get(data["receipt_url"])
        self.assertContains(receipt, "Discount")
        self.assertContains(receipt, "64.50")

    def test_discount_above_subtotal_is_rejected(self):
        self.login()
        response = self.checkout(
            [{"product_id": self.soap.pk, "quantity": 1}], discount="500"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("discount", response.json()["message"].lower())
        self.assertFalse(Order.objects.filter(channel=Order.Channel.COUNTER).exists())
        self.soap.refresh_from_db()
        self.assertEqual(self.soap.stock, 5)

    def test_quick_picks_lead_with_todays_best_seller(self):
        self.login()
        self.checkout([{"product_id": self.rice.pk, "quantity": 2}])
        payload = self.client.get(reverse("dashboard:counter_products")).json()
        self.assertEqual(payload["quick"][0]["sku"], "POS-1")
        self.assertNotIn("POS-3", [p["sku"] for p in payload["quick"]])

    def test_phone_lookup_finds_returning_customer(self):
        self.login()
        self.checkout(
            [{"product_id": self.soap.pk, "quantity": 1}],
            customer_name="Meera",
            phone="9876543210",
        )
        payload = self.client.get(
            reverse("dashboard:counter_lookup"), {"phone": "98765 43210"}
        ).json()
        self.assertTrue(payload["found"])
        self.assertEqual(payload["name"], "Meera")
        self.assertEqual(payload["bills"], 1)

        self.login()
        self.checkout([{"product_id": self.soap.pk, "quantity": 1}])
        payload = self.client.get(
            reverse("dashboard:counter_lookup"), {"phone": "9000000001"}
        ).json()
        self.assertFalse(payload["found"])

    def test_stock_validation_rejects_oversell(self):
        self.login()
        response = self.checkout([{"product_id": self.soap.pk, "quantity": 9}])
        self.assertEqual(response.status_code, 400)
        self.assertIn("Only 5", response.json()["message"])
        self.soap.refresh_from_db()
        self.assertEqual(self.soap.stock, 5)

    def test_empty_sale_is_rejected(self):
        self.login()
        self.assertEqual(self.checkout([]).status_code, 400)

    def test_upi_requires_configured_upi_id(self):
        self.login()
        response = self.checkout([{"product_id": self.soap.pk, "quantity": 1}], method="upi")
        self.assertEqual(response.status_code, 400)
        self.assertIn("UPI ID", response.json()["message"])

    def test_upi_sale_produces_qr_and_waits_for_confirmation(self):
        store = DeliverySettings.load()
        store.upi_id = "mathastores@okhdfcbank"
        store.upi_payee_name = "MATHA STORES"
        store.save()

        self.login()
        response = self.checkout(
            [{"product_id": self.rice.pk, "quantity": 1}], method="upi", customer_name="Meera"
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertFalse(data["paid"])
        self.assertTrue(data["qr"].startswith("data:image/png;base64,"))
        self.assertIn("upi://pay", data["upi_uri"])
        self.assertIn("am=80.00", data["upi_uri"])

        order = Order.objects.get(number=data["order_number"])
        self.assertEqual(order.payment_status, Order.PaymentStatus.PENDING)
        self.assertEqual(order.status, Order.Status.READY)

        receipt = self.client.get(data["receipt_url"])
        self.assertEqual(receipt.status_code, 200)
        self.assertContains(receipt, "Scan to pay")

        response = self.client.post(reverse("dashboard:counter_mark_paid", args=[order.number]))
        self.assertRedirects(
            response, reverse("dashboard:counter_receipt", args=[order.number])
        )
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(order.status, Order.Status.DELIVERED)
