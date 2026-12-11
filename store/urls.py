from django.urls import path

from . import views

app_name = "store"

urlpatterns = [
    path("shop/", views.shop, name="shop"),
    path("offers/", views.offers, name="offers"),
    path("offers/today/", views.offers, name="todays_offers"),
    path("category/<slug:slug>/", views.category_detail, name="category"),
    path("product/<slug:slug>/", views.product_detail, name="product"),
    path("product/<slug:slug>/review/", views.review_create, name="review"),
    path("search/suggestions/", views.search_suggestions, name="suggestions"),

    path("cart/", views.cart_view, name="cart"),
    path("cart/add/<int:product_id>/", views.cart_add, name="cart_add"),
    path("cart/update/<int:product_id>/", views.cart_update, name="cart_update"),
    path("cart/remove/<int:product_id>/", views.cart_remove, name="cart_remove"),

    path("wishlist/", views.wishlist_view, name="wishlist"),
    path("wishlist/toggle/<int:product_id>/", views.wishlist_toggle, name="wishlist_toggle"),
    path("wishlist/to-cart/<int:product_id>/", views.wishlist_to_cart, name="wishlist_to_cart"),
]
