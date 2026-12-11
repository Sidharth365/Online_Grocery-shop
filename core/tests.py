"""Full page-rendering checks for the customer and shopkeeper surfaces."""
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Address, CustomerProfile, User
from orders.models import Coupon, DeliverySettings, Order
from orders.services import place_order
from store.cart import add_to_cart
from store.models import Banner, Cart, Category, Product


class SurfaceSmokeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            username="owner", email="owner@mathastores.in", password="Owner@12345",
            first_name="Daiz", last_name="Mathew", role=User.Role.SHOPKEEPER, is_staff=True,
        )
        cls.customer = User.objects.create_user(
            username="customer", email="customer@example.com", password="Cust@12345",
            first_name="Anand", last_name="Nair", phone="9876543210",
        )
        CustomerProfile.objects.create(user=cls.customer, phone="9876543210")
        cls.address = Address.objects.create(
            user=cls.customer, full_name="Anand Nair", phone="9876543210",
            line1="Puthenveedu", city="Aruvikuzhy", district="Kottayam",
            pincode="686574", is_default=True,
        )
        cls.category = Category.objects.create(
            name="Vegetables", slug="vegetables", tagline="Fresh",
            description="Fresh vegetables.", is_active=True,
        )
        cls.product = Product.objects.create(
            name="Tomato", sku="SMK-1", category=cls.category, price=Decimal("150.00"),
            discount_price=Decimal("120.00"), stock=30, unit="1 kg", is_active=True,
            is_featured=True, is_best_seller=True, description="Fresh tomatoes.",
        )
        cls.other = Product.objects.create(
            name="Onion", sku="SMK-2", category=cls.category, price=Decimal("60.00"),
            stock=2, unit="1 kg", is_active=True,
        )
        cls.out_of_stock = Product.objects.create(
            name="Lemon", sku="SMK-3", category=cls.category, price=Decimal("20.00"),
            stock=0, unit="4 pcs", is_active=True,
        )

        settings_obj = DeliverySettings.load()
        settings_obj.delivery_charge = Decimal("30.00")
        settings_obj.free_delivery_above = Decimal("1000.00")
        settings_obj.min_order_value = Decimal("50.00")
        settings_obj.save()

        cls.coupon = Coupon.objects.create(
            code="SMOKE10", discount_type=Coupon.DiscountType.PERCENT,
            value=Decimal("10"),             min_order_value=Decimal("100"), per_user_limit=5,
            valid_from=timezone.now() - timedelta(days=1),
            valid_to=timezone.now() + timedelta(days=30),
        )
        Banner.objects.create(
            title="Weekend pantry edit", subtitle="Staples at a better price",
            badge="Special", link="/shop/", placement=Banner.Placement.PROMO,
        )

        cart = Cart.objects.create(user=cls.customer)
        add_to_cart(cart, cls.product, 2)
        cls.order = place_order(
            user=cls.customer, cart=cart, address=cls.address,
            payment_method=Order.PaymentMethod.COD, coupon=cls.coupon,
        )

    # -- customer storefront -------------------------------------------------
    def test_storefront_pages(self):
        urls = [
            reverse("core:home"),
            reverse("core:about"),
            reverse("core:contact"),
            reverse("store:shop"),
            reverse("store:offers"),
            reverse("store:category", args=["vegetables"]),
            self.product.get_absolute_url(),
            self.out_of_stock.get_absolute_url(),
            reverse("store:cart"),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_shop_filters_render(self):
        response = self.client.get(
            reverse("store:shop"),
            {"q": "tom", "min_price": "10", "max_price": "500",
             "sort": "price_low", "availability": "in_stock"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tomato")

    def test_authenticated_customer_pages(self):
        self.client.force_login(self.customer)
        add_to_cart(Cart.objects.get(user=self.customer), self.product, 1)
        urls = [
            reverse("accounts:profile"),
            reverse("accounts:addresses"),
            reverse("accounts:address_create"),
            reverse("accounts:notifications"),
            reverse("accounts:password_change"),
            reverse("store:wishlist"),
            reverse("orders:checkout"),
            reverse("orders:list"),
            reverse("orders:detail", args=[self.order.number]),
            reverse("orders:invoice", args=[self.order.number]),
            reverse("orders:success", args=[self.order.number]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_order_status_filter_and_coupon_flow(self):
        self.client.force_login(self.customer)
        cart = Cart.objects.get(user=self.customer)
        add_to_cart(cart, self.product, 1)
        response = self.client.post(reverse("orders:coupon_apply"), {"code": "SMOKE10"})
        self.assertEqual(response.status_code, 302)
        response = self.client.get(reverse("orders:checkout"))
        self.assertContains(response, "SMOKE10")
        response = self.client.get(reverse("orders:list"), {"status": "delivered"})
        self.assertEqual(response.status_code, 200)

    def test_reorder_and_wishlist_actions(self):
        self.client.force_login(self.customer)
        self.assertRedirects(
            self.client.post(reverse("orders:reorder", args=[self.order.number])),
            reverse("store:cart"),
        )
        response = self.client.post(
            reverse("store:wishlist_toggle", args=[self.product.pk]),
            {"next": "/"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertTrue(response.json()["wishlisted"])
        self.assertEqual(self.client.get(reverse("store:wishlist")).status_code, 200)

    def test_ajax_add_to_cart(self):
        response = self.client.post(
            reverse("store:cart_add", args=[self.other.pk]),
            {"quantity": 1},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertEqual(response.json()["cart_count"], 1)

    def test_review_submission(self):
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("store:review", args=[self.product.slug]),
            {"rating": "5", "title": "Fresh", "comment": "Really fresh tomatoes, well packed."},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.product.reviews.count(), 1)

    # -- shopkeeper dashboard ------------------------------------------------
    def test_dashboard_pages_render(self):
        self.client.force_login(self.owner)
        urls = [
            reverse("dashboard:overview"),
            reverse("dashboard:products"),
            reverse("dashboard:product_create"),
            reverse("dashboard:product_edit", args=[self.product.pk]),
            reverse("dashboard:categories"),
            reverse("dashboard:category_create"),
            reverse("dashboard:category_edit", args=[self.category.pk]),
            reverse("dashboard:inventory"),
            reverse("dashboard:orders"),
            reverse("dashboard:order_detail", args=[self.order.number]),
            reverse("dashboard:coupons"),
            reverse("dashboard:coupon_create"),
            reverse("dashboard:coupon_edit", args=[self.coupon.pk]),
            reverse("dashboard:banners"),
            reverse("dashboard:banner_create"),
            reverse("dashboard:customers"),
            reverse("dashboard:customer_detail", args=[self.customer.pk]),
            reverse("dashboard:reports"),
            reverse("dashboard:settings"),
            reverse("dashboard:notifications"),
            reverse("dashboard:messages"),
            reverse("dashboard:reviews"),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_dashboard_order_status_update(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("dashboard:order_detail", args=[self.order.number]),
            {"status": Order.Status.ACCEPTED, "note": "Confirmed by shop"},
        )
        self.assertRedirects(
            response, reverse("dashboard:order_detail", args=[self.order.number])
        )
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.ACCEPTED)

    def test_dashboard_inventory_adjustment(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("dashboard:inventory_adjust", args=[self.other.pk]),
            {"change": 10, "reason": "New delivery"},
        )
        self.assertRedirects(response, reverse("dashboard:inventory"))
        self.other.refresh_from_db()
        self.assertEqual(self.other.stock, 12)

    def test_dashboard_report_exports(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("dashboard:report_export"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn(self.order.number, response.content.decode())
        response = self.client.get(reverse("dashboard:inventory_export"))
        self.assertEqual(response.status_code, 200)

    def test_anonymous_cannot_open_dashboard(self):
        response = self.client.get(reverse("dashboard:overview"))
        self.assertEqual(response.status_code, 302)
