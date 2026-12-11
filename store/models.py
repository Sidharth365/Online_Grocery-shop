from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from .apps import money


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    tagline = models.CharField(max_length=140, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="categories/", blank=True, null=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("store:category", args=[self.slug])

    @property
    def product_count(self) -> int:
        return self.products.filter(is_active=True).count()


class ProductQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True, category__is_active=True)

    def in_stock(self):
        return self.active().filter(stock__gt=0)

    def featured(self):
        return self.active().filter(is_featured=True)

    def offers(self):
        return self.active().filter(discount_price__isnull=False, discount_price__lt=models.F("price"))


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    sku = models.CharField("SKU", max_length=40, unique=True)
    brand = models.CharField(max_length=80, blank=True)
    description = models.TextField(blank=True)
    unit = models.CharField(max_length=40, default="1 pc", help_text="e.g. 1 kg, 500 g, 1 L")
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    discount_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    stock = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=10)
    image = models.ImageField(upload_to="products/", blank=True, null=True)
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    is_best_seller = models.BooleanField(default=False)
    sales_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        ordering = ["-is_featured", "name"]
        indexes = [models.Index(fields=["slug"]), models.Index(fields=["category", "is_active"])]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:170] or "product"
            slug = base
            counter = 2
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        if self.discount_price and self.discount_price >= self.price:
            self.discount_price = None
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("store:product", args=[self.slug])

    # -- pricing -----------------------------------------------------------
    @property
    def current_price(self) -> Decimal:
        if self.discount_price and self.discount_price < self.price:
            return money(self.discount_price)
        return money(self.price)

    @property
    def has_discount(self) -> bool:
        return bool(self.discount_price and self.discount_price < self.price)

    @property
    def saving(self) -> Decimal:
        return money(self.price - self.current_price) if self.has_discount else Decimal("0.00")

    @property
    def discount_percent(self) -> int:
        if not self.has_discount or not self.price:
            return 0
        return int(round((self.saving / self.price) * 100))

    # -- stock -------------------------------------------------------------
    @property
    def in_stock(self) -> bool:
        return self.is_active and self.stock > 0

    @property
    def is_low_stock(self) -> bool:
        return 0 < self.stock <= self.low_stock_threshold

    @property
    def stock_label(self) -> str:
        if self.stock == 0:
            return "Out of stock"
        if self.is_low_stock:
            return f"Only {self.stock} left"
        return "In stock"

    @property
    def average_rating(self):
        return self.reviews.filter(is_approved=True).aggregate(
            value=models.Avg("rating")
        )["value"]

    @property
    def review_count(self) -> int:
        return self.reviews.filter(is_approved=True).count()

    def reduce_stock(self, quantity: int, user=None, reason="Order confirmed"):
        from .models import InventoryHistory  # local import keeps module graph simple

        quantity = int(quantity)
        if quantity <= 0:
            raise ValueError("Quantity must be positive.")
        if quantity > self.stock:
            raise ValueError(f"Only {self.stock} unit(s) of {self.name} available.")
        self.stock = models.F("stock") - quantity
        self.save(update_fields=["stock", "updated_at"])
        self.refresh_from_db(fields=["stock"])
        InventoryHistory.objects.create(
            product=self, change=-quantity, stock_after=self.stock, reason=reason, created_by=user
        )
        return self.stock

    def restore_stock(self, quantity: int, user=None, reason="Stock restored"):
        quantity = int(quantity)
        if quantity <= 0:
            return self.stock
        self.stock = models.F("stock") + quantity
        self.save(update_fields=["stock", "updated_at"])
        self.refresh_from_db(fields=["stock"])
        InventoryHistory.objects.create(
            product=self, change=quantity, stock_after=self.stock, reason=reason, created_by=user
        )
        return self.stock


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="gallery")
    image = models.ImageField(upload_to="products/gallery/")
    alt_text = models.CharField(max_length=140, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        return f"{self.product.name} image"


class Cart(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="cart", null=True, blank=True,
    )
    session_key = models.CharField(max_length=64, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart #{self.pk}"

    @property
    def subtotal(self) -> Decimal:
        return money(sum((item.line_total for item in self.items.select_related("product")), Decimal("0")))

    @property
    def item_count(self) -> int:
        return sum(item.quantity for item in self.items.all())

    @property
    def total_discount(self) -> Decimal:
        return money(sum((item.discount_total for item in self.items.select_related("product")), Decimal("0")))


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(50)])
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("cart", "product")
        ordering = ["-added_at"]

    def __str__(self):
        return f"{self.quantity} x {self.product.name}"

    @property
    def unit_price(self) -> Decimal:
        return self.product.current_price

    @property
    def line_total(self) -> Decimal:
        return money(self.unit_price * self.quantity)

    @property
    def discount_total(self) -> Decimal:
        return money(self.product.saving * self.quantity)

    @property
    def exceeds_stock(self) -> bool:
        return self.quantity > self.product.stock


class Wishlist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="wishlisted_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "product")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} -> {self.product}"


class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    title = models.CharField(max_length=120, blank=True)
    comment = models.TextField()
    is_approved = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("product", "user")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.product} - {self.rating}/5"


class RecentlyViewed(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="recently_viewed", null=True, blank=True,
    )
    session_key = models.CharField(max_length=64, blank=True, db_index=True)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="viewed_by")
    viewed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-viewed_at"]

    def __str__(self):
        return f"{self.product} viewed"


class Banner(models.Model):
    class Placement(models.TextChoices):
        HERO = "hero", "Hero"
        PROMO = "promo", "Promotional strip"

    title = models.CharField(max_length=140)
    subtitle = models.CharField(max_length=240, blank=True)
    image = models.ImageField(upload_to="banners/", blank=True, null=True)
    link = models.CharField(max_length=240, blank=True, help_text="e.g. /category/beverages/")
    badge = models.CharField(max_length=60, blank=True)
    placement = models.CharField(max_length=12, choices=Placement.choices, default=Placement.PROMO)
    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "-id"]

    def __str__(self):
        return self.title

    @property
    def is_live(self) -> bool:
        now = timezone.now()
        if not self.is_active:
            return False
        if self.starts_at and self.starts_at > now:
            return False
        if self.ends_at and self.ends_at < now:
            return False
        return True


class InventoryHistory(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="inventory_history")
    change = models.IntegerField(help_text="Positive adds stock, negative removes stock.")
    stock_after = models.PositiveIntegerField()
    reason = models.CharField(max_length=160)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="inventory_changes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "inventory history"

    def __str__(self):
        return f"{self.product} {self.change:+d} -> {self.stock_after}"
