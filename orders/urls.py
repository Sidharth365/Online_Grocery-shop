from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("checkout/", views.checkout, name="checkout"),
    path("checkout/coupon/apply/", views.coupon_apply, name="coupon_apply"),
    path("checkout/coupon/remove/", views.coupon_remove, name="coupon_remove"),
    path("orders/", views.order_list, name="list"),
    path("orders/<str:number>/", views.order_detail, name="detail"),
    path("orders/<str:number>/success/", views.order_success, name="success"),
    path("orders/<str:number>/cancel/", views.order_cancel, name="cancel"),
    path("orders/<str:number>/invoice/", views.order_invoice, name="invoice"),
    path("orders/<str:number>/reorder/", views.reorder, name="reorder"),
]
