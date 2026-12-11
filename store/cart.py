from decimal import Decimal

from django.db import transaction

from .models import Cart, CartItem, Product

MAX_PER_ITEM = 50


def _ensure_session(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def get_cart(request) -> Cart:
    """Return the active cart, merging a guest cart into the account on login."""
    if request.user.is_authenticated:
        cart, _ = Cart.objects.get_or_create(user=request.user)
        session_key = request.session.session_key
        if session_key:
            guest_cart = (
                Cart.objects.filter(session_key=session_key, user__isnull=True)
                .exclude(pk=cart.pk)
                .first()
            )
            if guest_cart:
                with transaction.atomic():
                    for item in guest_cart.items.select_related("product"):
                        existing = cart.items.filter(product=item.product).first()
                        if existing:
                            existing.quantity = min(
                                existing.quantity + item.quantity,
                                MAX_PER_ITEM,
                                item.product.stock,
                            )
                            existing.save(update_fields=["quantity"])
                        else:
                            item.cart = cart
                            item.save(update_fields=["cart"])
                    guest_cart.delete()
        return cart

    session_key = _ensure_session(request)
    cart, _ = Cart.objects.get_or_create(session_key=session_key, user__isnull=True)
    return cart


def add_to_cart(cart: Cart, product: Product, quantity: int = 1) -> tuple[bool, str]:
    if not product.is_active:
        return False, "This product is currently unavailable."
    if product.stock <= 0:
        return False, f"{product.name} is out of stock."
    try:
        quantity = max(1, int(quantity))
    except (TypeError, ValueError):
        quantity = 1

    item, created = CartItem.objects.get_or_create(
        cart=cart, product=product, defaults={"quantity": 0}
    )
    requested = quantity if created else item.quantity + quantity
    requested = min(requested, MAX_PER_ITEM, product.stock)
    if requested <= 0:
        return False, f"{product.name} is out of stock."
    item.quantity = requested
    item.save(update_fields=["quantity"])
    cart.save(update_fields=["updated_at"])
    return True, f"{product.name} added to your cart."


def update_cart_item(cart: Cart, product_id: int, quantity: int) -> tuple[bool, str]:
    item = cart.items.select_related("product").filter(product_id=product_id).first()
    if not item:
        return False, "Item is not in your cart."
    if quantity <= 0:
        item.delete()
        return True, "Item removed from cart."
    quantity = min(int(quantity), MAX_PER_ITEM, item.product.stock)
    if quantity <= 0:
        return False, f"{item.product.name} is out of stock."
    item.quantity = quantity
    item.save(update_fields=["quantity"])
    return True, "Cart updated."


def remove_cart_item(cart: Cart, product_id: int) -> tuple[bool, str]:
    deleted, _ = cart.items.filter(product_id=product_id).delete()
    if deleted:
        return True, "Item removed from cart."
    return False, "Item is not in your cart."


def cart_summary(cart: Cart) -> dict:
    items = cart.items.select_related("product")
    subtotal = sum((item.line_total for item in items), Decimal("0"))
    savings = sum((item.discount_total for item in items), Decimal("0"))
    count = sum(item.quantity for item in items)
    return {
        "items": items,
        "subtotal": subtotal,
        "savings": savings,
        "count": count,
    }
