from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.overview, name="overview"),

    path("counter/", views.counter, name="counter"),
    path("counter/products/", views.counter_products, name="counter_products"),
    path("counter/lookup/", views.counter_lookup, name="counter_lookup"),
    path("counter/checkout/", views.counter_checkout, name="counter_checkout"),
    path("counter/<str:number>/receipt/", views.counter_receipt, name="counter_receipt"),
    path("counter/<str:number>/paid/", views.counter_mark_paid, name="counter_mark_paid"),

    path("products/", views.product_list, name="products"),
    path("products/add/", views.product_create, name="product_create"),
    path("products/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("products/<int:pk>/toggle/", views.product_toggle, name="product_toggle"),
    path("products/<int:pk>/delete/", views.product_delete, name="product_delete"),
    path("gallery/<int:pk>/delete/", views.gallery_delete, name="gallery_delete"),

    path("categories/", views.category_list, name="categories"),
    path("categories/add/", views.category_create, name="category_create"),
    path("categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path("categories/<int:pk>/delete/", views.category_delete, name="category_delete"),

    path("inventory/", views.inventory, name="inventory"),
    path("inventory/<int:pk>/adjust/", views.inventory_adjust, name="inventory_adjust"),
    path("inventory/export/", views.inventory_report, name="inventory_export"),

    path("orders/", views.order_list, name="orders"),
    path("orders/<str:number>/", views.order_detail, name="order_detail"),
    path("orders/<str:number>/payment/", views.order_payment_status, name="order_payment_status"),

    path("coupons/", views.coupon_list, name="coupons"),
    path("coupons/add/", views.coupon_create, name="coupon_create"),
    path("coupons/<int:pk>/edit/", views.coupon_edit, name="coupon_edit"),
    path("coupons/<int:pk>/delete/", views.coupon_delete, name="coupon_delete"),

    path("banners/", views.banner_list, name="banners"),
    path("banners/add/", views.banner_create, name="banner_create"),
    path("banners/<int:pk>/edit/", views.banner_edit, name="banner_edit"),
    path("banners/<int:pk>/delete/", views.banner_delete, name="banner_delete"),

    path("customers/", views.customer_list, name="customers"),
    path("customers/<int:pk>/", views.customer_detail, name="customer_detail"),
    path("customers/<int:pk>/toggle/", views.customer_toggle, name="customer_toggle"),

    path("reports/", views.reports, name="reports"),
    path("reports/export/", views.report_export, name="report_export"),

    path("settings/", views.store_settings, name="settings"),
    path("notifications/", views.notifications, name="notifications"),
    path("messages/", views.messages_inbox, name="messages"),
    path("messages/<int:pk>/toggle/", views.message_handled, name="message_handled"),
    path("reviews/", views.reviews, name="reviews"),
    path("reviews/<int:pk>/toggle/", views.review_toggle, name="review_toggle"),
]
