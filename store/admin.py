from django.contrib import admin

from .models import (
    Banner,
    Cart,
    CartItem,
    Category,
    InventoryHistory,
    Product,
    ProductImage,
    RecentlyViewed,
    Review,
    Wishlist,
)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "sort_order", "product_count")
    list_editable = ("is_active", "sort_order")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "discount_price", "stock", "is_active", "is_featured")
    list_filter = ("category", "is_active", "is_featured", "is_best_seller")
    search_fields = ("name", "sku", "brand")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [ProductImageInline]
    list_editable = ("is_active", "is_featured")


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "rating", "is_approved", "created_at")
    list_filter = ("rating", "is_approved")
    search_fields = ("product__name", "user__email", "comment")


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ("title", "placement", "is_active", "starts_at", "ends_at", "sort_order")
    list_filter = ("placement", "is_active")


@admin.register(InventoryHistory)
class InventoryHistoryAdmin(admin.ModelAdmin):
    list_display = ("product", "change", "stock_after", "reason", "created_at", "created_by")
    search_fields = ("product__name", "reason")
    readonly_fields = ("created_at",)


admin.site.register([Cart, CartItem, Wishlist, RecentlyViewed])
