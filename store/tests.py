from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from store.cart import add_to_cart, get_cart, update_cart_item
from store.models import Cart, Category, Product


class CartTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Vegetables", slug="vegetables")
        self.product = Product.objects.create(
            name="Tomato", sku="TOM-1", category=self.category,
            price=Decimal("40.00"), discount_price=Decimal("35.00"), stock=5, unit="1 kg",
        )

    def create_cart(self):
        cart = Cart.objects.create(session_key="test-session")
        return cart

    def test_line_total_uses_discount_price(self):
        cart = self.create_cart()
        ok, _ = add_to_cart(cart, self.product, 2)
        self.assertTrue(ok)
        item = cart.items.get()
        self.assertEqual(item.line_total, Decimal("70.00"))
        self.assertEqual(cart.subtotal, Decimal("70.00"))

    def test_quantity_is_capped_by_stock(self):
        cart = self.create_cart()
        add_to_cart(cart, self.product, 9)
        self.assertEqual(cart.items.get().quantity, 5)
        ok, message = add_to_cart(cart, self.product, 1)
        self.assertTrue(ok)
        self.assertEqual(cart.items.get().quantity, 5)
        self.assertIn("added", message.lower())

    def test_out_of_stock_product_cannot_be_added(self):
        self.product.stock = 0
        self.product.save()
        cart = self.create_cart()
        ok, message = add_to_cart(cart, self.product, 1)
        self.assertFalse(ok)
        self.assertIn("out of stock", message.lower())

    def test_update_to_zero_removes_item(self):
        cart = self.create_cart()
        add_to_cart(cart, self.product, 2)
        ok, _ = update_cart_item(cart, self.product.pk, 0)
        self.assertTrue(ok)
        self.assertFalse(cart.items.exists())


class StorefrontSmokeTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Vegetables", slug="vegetables")
        self.product = Product.objects.create(
            name="Tomato", sku="TOM-2", category=self.category,
            price=Decimal("40.00"), stock=10, unit="1 kg", description="Fresh tomatoes.",
        )

    def test_home_renders(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "MATHA STORES")

    def test_shop_and_category_render(self):
        self.assertEqual(self.client.get(reverse("store:shop")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("store:category", args=["vegetables"])).status_code, 200
        )

    def test_product_detail_renders(self):
        response = self.client.get(self.product.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tomato")

    def test_search_suggestions_json(self):
        response = self.client.get(reverse("store:suggestions"), {"q": "tom"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["products"][0]["name"], "Tomato")

    def test_cart_page_renders(self):
        self.assertEqual(self.client.get(reverse("store:cart")).status_code, 200)

    def test_customer_cannot_reach_dashboard(self):
        user = User.objects.create_user(
            username="cust", email="cust@example.com", password="Secret@12345",
            role=User.Role.CUSTOMER,
        )
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("dashboard:overview")).status_code, 403)
