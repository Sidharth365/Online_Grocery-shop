from django.db.models import Q

from orders.models import DeliverySettings, Notification
from store.models import Category, Wishlist

from .models import ContactMessage, NewsletterSubscriber


def storefront(request):
    cart = getattr(request, "_storefront_cart", None)
    if cart is None:
        from store.cart import get_cart

        try:
            cart = get_cart(request)
        except Exception:  # pragma: no cover - never break page rendering
            cart = None
        request._storefront_cart = cart

    wishlist_count = 0
    unread_notifications = 0
    if request.user.is_authenticated:
        wishlist_count = Wishlist.objects.filter(user=request.user).count()
        unread_notifications = Notification.objects.filter(
            user=request.user, is_read=False
        ).count()

    staff_unread = 0
    open_messages = 0
    if request.user.is_authenticated and (request.user.is_shopkeeper or request.user.is_staff):
        staff_unread = Notification.objects.filter(user__isnull=True, is_read=False).count()
        open_messages = ContactMessage.objects.filter(is_handled=False).count()

    settings_obj = DeliverySettings.load()
    return {
        "store_settings": settings_obj,
        "staff_unread_notifications": staff_unread,
        "open_messages": open_messages,
        "nav_categories": Category.objects.filter(is_active=True).order_by("sort_order", "name"),
        "cart_count": cart.item_count if cart else 0,
        "cart_subtotal": cart.subtotal if cart else 0,
        "wishlist_count": wishlist_count,
        "unread_notifications": unread_notifications,
        "online_payments_available": settings_obj.online_payments_available,
        "is_shopkeeper": request.user.is_authenticated
        and (request.user.is_shopkeeper or request.user.is_staff),
    }
