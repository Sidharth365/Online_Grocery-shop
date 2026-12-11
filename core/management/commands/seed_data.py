"""Seed MATHA STORES with a realistic sample catalogue.

All catalogue values here are SAMPLE data for demonstration and handover; the
shopkeeper replaces them from the dashboard. Run with --with-demo to also create
local demo accounts.
"""
from datetime import timedelta
from decimal import Decimal
import os

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from accounts.models import Address, CustomerProfile
from core.svgart import product_image
from orders.models import Coupon, DeliverySettings
from store.models import Banner, Category, Product, Review

User = get_user_model()

CATEGORIES = [
    {
        "name": "Vegetables", "slug": "vegetables", "tagline": "Picked fresh this morning",
        "description": "Everyday vegetables weighed and packed at the shop — tomatoes, onions, potatoes, chillies and more.",
        "kind": "leafy", "colors": ("#5fbf7a", "#1f6b3a"),
    },
    {
        "name": "Biscuits and Bakery", "slug": "biscuits-bakery", "tagline": "Tea-time favourites",
        "description": "Biscuits, cookies, bread, cakes and bakery treats from trusted brands.",
        "kind": "bread", "colors": ("#e8c07a", "#a4662e"),
    },
    {
        "name": "Snacks", "slug": "snacks", "tagline": "Crunch for every craving",
        "description": "Chips, mixture, chocolates and packaged snacks for the evening chai.",
        "kind": "bag", "colors": ("#f0a24a", "#b3261e"),
    },
    {
        "name": "Fruits and Fresh Essentials", "slug": "fruits-fresh-essentials", "tagline": "Local produce, honestly priced",
        "description": "Coconut, bananas, tapioca and fresh essentials from around Kottayam.",
        "kind": "sphere", "colors": ("#f2b705", "#b2760a"),
    },
    {
        "name": "Beverages", "slug": "beverages", "tagline": "Chilled and ready",
        "description": "Juices, soft drinks, mineral water and bottled beverages.",
        "kind": "bottle", "colors": ("#7fc7e8", "#1f6b8f"),
    },
    {
        "name": "Personal Care", "slug": "personal-care", "tagline": "Daily grooming essentials",
        "description": "Toothpaste, soaps, shampoos, perfumes and personal care basics.",
        "kind": "tube", "colors": ("#8fd6ae", "#146b40"),
    },
    {
        "name": "Household Essentials", "slug": "household-essentials", "tagline": "Keep the home running",
        "description": "Detergents, cleaning supplies, kitchen essentials and daily-use products.",
        "kind": "box", "colors": ("#9fb8c9", "#3d5a6c"),
    },
    {
        "name": "Other Grocery Products", "slug": "other-grocery-products", "tagline": "Pantry staples",
        "description": "Rice, pulses, spices, oils and packaged foods for the Kerala kitchen.",
        "kind": "sack", "colors": ("#d8b48a", "#7a5230"),
    },
]

# (name, category slug, price, discount price or None, stock, unit, art kind, colours, flags)
PRODUCTS = [
    ("Tomato (Nadan)", "vegetables", "42.00", "36.00", 45, "1 kg", "sphere", ("#e8543f", "#a8231a"), "fb"),
    ("Onion", "vegetables", "38.00", None, 60, "1 kg", "sphere", ("#c98a4b", "#7a4a1e"), "b"),
    ("Potato", "vegetables", "34.00", None, 8, "1 kg", "sphere", ("#d8b17a", "#8a5a2a"), ""),
    ("Carrot", "vegetables", "46.00", "42.00", 24, "500 g", "root", ("#f08a24", "#b45309"), ""),
    ("Green Chilli", "vegetables", "18.00", None, 30, "100 g", "long", ("#5fbf6a", "#1f6b3a"), ""),
    ("Cucumber", "vegetables", "28.00", None, 18, "500 g", "long", ("#7cc98a", "#2f7d4f"), ""),
    ("Curry Leaves", "vegetables", "12.00", None, 40, "1 bunch", "leafy", ("#4fae6a", "#1f5f38"), ""),
    ("Marie Biscuits", "biscuits-bakery", "30.00", None, 55, "250 g", "box", ("#e2c48d", "#a4662e"), "fb"),
    ("Butter Cookies", "biscuits-bakery", "85.00", "75.00", 26, "300 g", "box", ("#e8c07a", "#9a5f24"), ""),
    ("Milk Bread", "biscuits-bakery", "45.00", None, 14, "400 g", "bread", ("#f2dcb3", "#b98344"), "b"),
    ("Banana Cake", "biscuits-bakery", "110.00", "99.00", 10, "350 g", "bread", ("#d9a35e", "#8a5424"), ""),
    ("Rusk Toast", "biscuits-bakery", "55.00", None, 32, "300 g", "bread", ("#e2b878", "#a4662e"), ""),
    ("Potato Chips (Salted)", "snacks", "20.00", None, 70, "52 g", "bag", ("#f0a24a", "#b3261e"), "fb"),
    ("Kerala Mixture", "snacks", "45.00", "40.00", 38, "200 g", "bag", ("#e8a23a", "#a8481a"), "b"),
    ("Chocolate Bar", "snacks", "40.00", None, 48, "40 g", "bar", ("#8a5a3a", "#3a2114"), ""),
    ("Salted Peanuts", "snacks", "32.00", None, 4, "150 g", "bag", ("#d9a35e", "#8a5424"), ""),
    ("Banana Chips", "snacks", "65.00", "58.00", 22, "250 g", "bag", ("#f2c14e", "#b07a12"), ""),
    ("Coconut", "fruits-fresh-essentials", "45.00", None, 28, "1 pc", "sphere", ("#8a6040", "#4a2c18"), "b"),
    ("Robusta Banana", "fruits-fresh-essentials", "55.00", None, 20, "1 dozen", "long", ("#f2d24e", "#b08a12"), "f"),
    ("Tapioca (Kappa)", "fruits-fresh-essentials", "40.00", "36.00", 16, "1 kg", "root", ("#c9b48a", "#7a5a38"), ""),
    ("Mango", "fruits-fresh-essentials", "120.00", "110.00", 12, "1 kg", "sphere", ("#f2b705", "#c2560a"), "f"),
    ("Lemon", "fruits-fresh-essentials", "20.00", None, 3, "4 pcs", "sphere", ("#f2e14e", "#a8a012"), ""),
    ("Orange Juice", "beverages", "110.00", "99.00", 18, "1 L", "bottle", ("#f5a623", "#b45309"), "fb"),
    ("Cola Soft Drink", "beverages", "40.00", None, 60, "750 ml", "bottle", ("#8a3a2a", "#3a1410"), "b"),
    ("Mineral Water", "beverages", "20.00", None, 90, "1 L", "bottle", ("#9fd6ea", "#2f7d9f"), ""),
    ("Tender Coconut Water", "beverages", "45.00", None, 25, "300 ml", "can", ("#a8d8b0", "#2f7d4f"), ""),
    ("Tea Powder", "beverages", "135.00", "125.00", 30, "500 g", "box", ("#b07a3a", "#5f3a18"), "f"),
    ("Herbal Toothpaste", "personal-care", "95.00", None, 40, "150 g", "tube", ("#8fd6ae", "#146b40"), ""),
    ("Soft Toothbrush", "personal-care", "45.00", "39.00", 35, "1 pc", "long", ("#7fb8e8", "#2f5f9f"), ""),
    ("Bath Soap", "personal-care", "38.00", None, 55, "100 g", "bar", ("#e8c9a0", "#a06a3a"), "b"),
    ("Herbal Shampoo", "personal-care", "210.00", "189.00", 16, "340 ml", "bottle", ("#8fd6ae", "#146b40"), "f"),
    ("Fresh Perfume", "personal-care", "350.00", None, 9, "50 ml", "bottle", ("#d9b8e8", "#6a3a8a"), ""),
    ("Detergent Powder", "household-essentials", "185.00", "169.00", 26, "1 kg", "sack", ("#7fb8e8", "#1f5f9f"), "fb"),
    ("Dishwash Liquid", "household-essentials", "99.00", None, 30, "500 ml", "bottle", ("#f2d24e", "#a88a12"), ""),
    ("Floor Cleaner", "household-essentials", "135.00", None, 6, "1 L", "bottle", ("#8fd6c9", "#1f7a6a"), ""),
    ("Kitchen Towel", "household-essentials", "65.00", None, 20, "2 rolls", "bar", ("#e8e2d0", "#9a9480"), ""),
    ("Scrub Pad", "household-essentials", "25.00", None, 44, "3 pcs", "bar", ("#c9a8e8", "#6a3a8a"), ""),
    ("Matta Rice", "other-grocery-products", "58.00", "54.00", 42, "1 kg", "sack", ("#d8b48a", "#7a5230"), "fb"),
    ("Toor Dal", "other-grocery-products", "145.00", None, 24, "1 kg", "sack", ("#f2c14e", "#a87a12"), "b"),
    ("Turmeric Powder", "other-grocery-products", "48.00", None, 33, "250 g", "jar", ("#f2b705", "#a87a12"), ""),
    ("Coconut Oil", "other-grocery-products", "198.00", "185.00", 21, "1 L", "bottle", ("#f2e14e", "#a8a012"), "f"),
    ("Whole Wheat Atta", "other-grocery-products", "62.00", None, 38, "1 kg", "sack", ("#e8d4b0", "#9a7a4a"), ""),
    ("Sugar", "other-grocery-products", "52.00", None, 50, "1 kg", "sack", ("#f2f0e8", "#b0aa9a"), ""),
    ("Rock Salt", "other-grocery-products", "22.00", None, 0, "500 g", "sack", ("#f2f0e8", "#b0aa9a"), ""),
]

DESCRIPTIONS = {
    "vegetables": "Fresh stock from local Kerala farms, checked and weighed at the MATHA STORES counter. Store in a cool, dry place.",
    "biscuits-bakery": "A trusted everyday bakery pick from our shelves. Sealed for freshness; check the pack for the best-before date.",
    "snacks": "Crisp, sealed and ready for tea time. Packed in a single-serve or family pack straight from the shop shelf.",
    "fruits-fresh-essentials": "Hand-picked local produce from around Kottayam. Weighed fresh at the shop and packed for your kitchen.",
    "beverages": "Chilled beverages stored at shop temperature and delivered with care. Serve cold.",
    "personal-care": "Everyday personal care from brands the neighbourhood already trusts.",
    "household-essentials": "Practical household supplies that keep a home running. Durable packaging, honest pricing.",
    "other-grocery-products": "A pantry staple stocked at the shop. Packed and labelled by the manufacturer; see pack for shelf life.",
}

REVIEWS = [
    ("Tomato (Nadan)", 5, "Genuinely fresh", "The tomatoes were firm and fresh, not the watery ones you get from big stores. Delivered within the hour.", "Anand"),
    ("Orange Juice", 5, "Chilled and well packed", "Arrived cold and sealed. The bottle was wrapped properly so nothing leaked in the bag.", "Meera"),
    ("Marie Biscuits", 4, "Tea-time staple", "Fresh batch, good price. Would like a bigger family pack option.", "Joseph"),
    ("Potato Chips (Salted)", 5, "Crisp and fresh", "Ordered two packs for the evening and they were crisp. Reorder was easy.", "Anand"),
    ("Matta Rice", 5, "Good quality rice", "Cooked well and the weight was exact. The shop called to confirm the delivery time.", "Meera"),
    ("Herbal Toothpaste", 4, "As expected", "Standard product at a fair price, delivered with the rest of my weekly basket.", "Joseph"),
]


class Command(BaseCommand):
    help = "Create sample categories, products, coupons, banners and store settings."

    def add_arguments(self, parser):
        parser.add_argument("--with-demo", action="store_true", help="Create demo customer and shopkeeper accounts.")
        parser.add_argument("--reset", action="store_true", help="Delete existing sample catalogue before seeding.")
        parser.add_argument("--password", default="MathaStores@2026", help="Password for the demo accounts.")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            self.stdout.write("Removing previous catalogue...")
            Product.objects.all().delete()
            Category.objects.all().delete()
            Banner.objects.all().delete()
            Coupon.objects.all().delete()

        settings_obj = DeliverySettings.load()
        settings_obj.store_name = "MATHA STORES"
        settings_obj.whatsapp_number = os.getenv("STORE_WHATSAPP", settings_obj.whatsapp_number)
        settings_obj.save()

        categories = {}
        for order, data in enumerate(CATEGORIES):
            category, created = Category.objects.update_or_create(
                slug=data["slug"],
                defaults={
                    "name": data["name"],
                    "tagline": data["tagline"],
                    "description": data["description"],
                    "sort_order": order,
                    "is_active": True,
                },
            )
            if not category.image:
                svg = product_image(data["kind"], data["colors"], "")
                category.image.save(f"{category.slug}.svg", ContentFile(svg.encode()), save=True)
            categories[category.slug] = category
            if created:
                self.stdout.write(f"  category: {category.name}")

        created_count = 0
        for index, row in enumerate(PRODUCTS, start=1):
            name, cat_slug, price, discount, stock, unit, kind, colors, flags = row
            sku = f"MS-{cat_slug[:3].upper()}-{index:03d}"
            product, created = Product.objects.get_or_create(
                sku=sku,
                defaults={
                    "name": name,
                    "category": categories[cat_slug],
                    "price": Decimal(price),
                    "discount_price": Decimal(discount) if discount else None,
                    "stock": stock,
                    "unit": unit,
                    "brand": "MATHA SELECT",
                    "description": DESCRIPTIONS[cat_slug],
                    "is_active": True,
                    "is_featured": "f" in flags,
                    "is_best_seller": "b" in flags,
                    "sales_count": (len(PRODUCTS) - index) * 3,
                    "low_stock_threshold": 10,
                },
            )
            if created:
                created_count += 1
                svg = product_image(kind, colors, name)
                product.image.save(f"{product.slug}.svg", ContentFile(svg.encode()), save=True)

        self.stdout.write(f"  products created: {created_count}")

        now = timezone.now()
        coupons = [
            ("WELCOME10", "10% off your first basket", Coupon.DiscountType.PERCENT, "10", "299", "150"),
            ("FRESH50", "Flat ₹50 off fresh produce orders", Coupon.DiscountType.FLAT, "50", "499", None),
            ("SAVE15", "15% off baskets above ₹999", Coupon.DiscountType.PERCENT, "15", "999", "250"),
        ]
        for code, description, kind, value, minimum, cap in coupons:
            Coupon.objects.get_or_create(
                code=code,
                defaults={
                    "description": description,
                    "discount_type": kind,
                    "value": Decimal(value),
                    "min_order_value": Decimal(minimum),
                    "max_discount": Decimal(cap) if cap else None,
                    "valid_from": now,
                    "valid_to": now + timedelta(days=45),
                    "usage_limit": 200,
                    "per_user_limit": 1,
                    "is_active": True,
                },
            )

        Banner.objects.get_or_create(
            title="The weekend pantry edit",
            defaults={
                "subtitle": "Rice, dal, oil and the everyday staples — bundled savings for the week ahead.",
                "badge": "Weekend special",
                "link": "/shop/",
                "placement": Banner.Placement.PROMO,
                "is_active": True,
                "sort_order": 0,
            },
        )

        if options["with_demo"]:
            self._demo_users(options["password"])
            self._demo_reviews()

        self.stdout.write(self.style.SUCCESS("MATHA STORES sample data is ready."))
        if options["with_demo"]:
            self.stdout.write(
                "Demo accounts:\n"
                "  shopkeeper: daiz / MathaStores@2026\n"
                "  customer:   anand / Customer@2026\n"
                "Change these before any real deployment."
            )

    def _demo_users(self, password):
        demo = [
            ("daiz", "daiz@mathastores.in", "Daiz", "Mathew", User.Role.SHOPKEEPER, True),
            ("anand", "anand@example.com", "Anand", "Nair", User.Role.CUSTOMER, False),
            ("meera", "meera@example.com", "Meera", "Thomas", User.Role.CUSTOMER, False),
            ("joseph", "joseph@example.com", "Joseph", "Kurian", User.Role.CUSTOMER, False),
        ]
        for username, email, first, last, role, staff in demo:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "first_name": first,
                    "last_name": last,
                    "role": role,
                    "is_staff": staff,
                    "is_superuser": staff,
                },
            )
            if created:
                user.set_password(password if role == User.Role.SHOPKEEPER else "Customer@2026")
                user.save()
                CustomerProfile.objects.get_or_create(user=user, defaults={"phone": "9876543210"})
                if role == User.Role.CUSTOMER and not user.addresses.exists():
                    Address.objects.create(
                        user=user,
                        full_name=f"{first} {last}",
                        phone="9876543210",
                        line1="Puthenveedu, near the waterfalls road",
                        line2="Pallikathodu",
                        city="Aruvikuzhy",
                        district="Kottayam",
                        state="Kerala",
                        pincode="686574",
                        is_default=True,
                    )
                self.stdout.write(f"  demo user: {username}")

    def _demo_reviews(self):
        for product_name, rating, title, comment, first_name in REVIEWS:
            product = Product.objects.filter(name=product_name).first()
            user = User.objects.filter(first_name=first_name, role=User.Role.CUSTOMER).first()
            if product and user:
                Review.objects.get_or_create(
                    product=product,
                    user=user,
                    defaults={"rating": rating, "title": title, "comment": comment, "is_approved": True},
                )
