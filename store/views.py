from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .cart import (
    add_to_cart,
    cart_summary,
    get_cart,
    remove_cart_item,
    update_cart_item,
)
from .forms import ReviewForm
from .models import Category, Product, RecentlyViewed, Review, Wishlist

SORT_OPTIONS = {
    "popular": ("-sales_count", "-created_at"),
    "newest": ("-created_at",),
    "price_low": ("price",),
    "price_high": ("-price",),
    "name": ("name",),
}


def _wants_json(request) -> bool:
    return (
        request.headers.get("x-requested-with") == "XMLHttpRequest"
        or "application/json" in request.headers.get("accept", "")
    )


def _filtered_products(request, base_qs=None):
    qs = (base_qs or Product.objects.active()).select_related("category")
    query = (request.GET.get("q") or "").strip()
    category_slug = request.GET.get("category") or ""
    min_price = request.GET.get("min_price") or ""
    max_price = request.GET.get("max_price") or ""
    sort = request.GET.get("sort") or "popular"
    availability = request.GET.get("availability") or ""

    if query:
        qs = qs.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(brand__icontains=query)
            | Q(category__name__icontains=query)
            | Q(sku__icontains=query)
        )
    if category_slug:
        qs = qs.filter(category__slug=category_slug)
    if min_price:
        try:
            qs = qs.filter(price__gte=Decimal(min_price))
        except InvalidOperation:
            pass
    if max_price:
        try:
            qs = qs.filter(price__lte=Decimal(max_price))
        except InvalidOperation:
            pass
    if availability == "in_stock":
        qs = qs.filter(stock__gt=0)

    if sort == "discount":
        qs = qs.filter(discount_price__isnull=False).order_by((F("price") - F("discount_price")) * -1)
    else:
        qs = qs.order_by(*SORT_OPTIONS.get(sort, SORT_OPTIONS["popular"]))

    return qs, {"q": query, "category": category_slug, "min_price": min_price,
                "max_price": max_price, "sort": sort, "availability": availability}


def shop(request):
    qs, filters = _filtered_products(request)
    return render(
        request,
        "store/shop.html",
        {
            "products": qs,
            "filters": filters,
            "categories": Category.objects.filter(is_active=True),
            "heading": "All products",
            "active_category": None,
        },
    )


def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug, is_active=True)
    qs, filters = _filtered_products(request, base_qs=Product.objects.active().filter(category=category))
    return render(
        request,
        "store/shop.html",
        {
            "products": qs,
            "filters": filters,
            "categories": Category.objects.filter(is_active=True),
            "active_category": category,
            "heading": category.name,
            "category": category,
        },
    )


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related("category").prefetch_related("gallery"),
        slug=slug,
        is_active=True,
    )

    # Recently viewed (account or session based)
    if request.user.is_authenticated:
        RecentlyViewed.objects.update_or_create(
            user=request.user, product=product, defaults={}
        )
        RecentView = RecentlyViewed.objects.filter(user=request.user)
    else:
        if not request.session.session_key:
            request.session.create()
        RecentlyViewed.objects.update_or_create(
            session_key=request.session.session_key, product=product, defaults={}
        )
        RecentView = RecentlyViewed.objects.filter(session_key=request.session.session_key)

    recent = (
        RecentView.exclude(product=product)
        .select_related("product", "product__category")[:6]
    )

    related = (
        Product.objects.active()
        .filter(category=product.category)
        .exclude(pk=product.pk)
        .select_related("category")[:4]
    )
    reviews = product.reviews.filter(is_approved=True).select_related("user")
    rating_breakdown = {
        star: product.reviews.filter(is_approved=True, rating=star).count()
        for star in range(5, 0, -1)
    }
    user_review = None
    wishlisted = False
    if request.user.is_authenticated:
        user_review = product.reviews.filter(user=request.user).first()
        wishlisted = Wishlist.objects.filter(user=request.user, product=product).exists()

    return render(
        request,
        "store/product_detail.html",
        {
            "product": product,
            "related": related,
            "reviews": reviews,
            "review_form": ReviewForm(instance=user_review),
            "user_review": user_review,
            "rating_breakdown": rating_breakdown,
            "average": product.average_rating or 0,
            "wishlisted": wishlisted,
            "recent_products": [r.product for r in recent],
        },
    )


def search_suggestions(request):
    query = (request.GET.get("q") or "").strip()
    products = []
    categories = []
    if len(query) >= 2:
        qs = Product.objects.active().filter(
            Q(name__icontains=query) | Q(brand__icontains=query) | Q(category__name__icontains=query)
        )[:6]
        products = [
            {
                "name": p.name,
                "url": p.get_absolute_url(),
                "price": str(p.current_price),
                "unit": p.unit,
                "image": p.image.url if p.image else "",
                "category": p.category.name,
            }
            for p in qs
        ]
        categories = [
            {"name": c.name, "url": c.get_absolute_url()}
            for c in Category.objects.filter(name__icontains=query, is_active=True)[:3]
        ]
    return JsonResponse({"query": query, "products": products, "categories": categories})


def offers(request):
    qs = (
        Product.objects.active()
        .filter(discount_price__isnull=False, discount_price__lt=F("price"))
        .select_related("category")
        .order_by("-created_at")
    )
    return render(request, "store/offers.html", {"products": qs})


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------
def cart_view(request):
    cart = get_cart(request)
    summary = cart_summary(cart)
    from orders.models import DeliverySettings

    settings_obj = DeliverySettings.load()
    context = {
        **summary,
        "store": settings_obj,
        "delivery_charge": settings_obj.delivery_charge_for(summary["subtotal"]),
        "free_delivery_gap": max(settings_obj.free_delivery_above - summary["subtotal"], 0),
    }
    return render(request, "store/cart.html", context)


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    try:
        quantity = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 1
    cart = get_cart(request)
    ok, message = add_to_cart(cart, product, quantity)
    (messages.success if ok else messages.error)(request, message)

    if _wants_json(request):
        return JsonResponse(
            {
                "ok": ok,
                "message": message,
                "cart_count": cart.item_count,
                "cart_subtotal": str(cart.subtotal),
                "product": product.name,
            }
        )
    return redirect(request.POST.get("next") or reverse("store:cart"))


@require_POST
def cart_update(request, product_id):
    cart = get_cart(request)
    try:
        quantity = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 1
    ok, message = update_cart_item(cart, product_id, quantity)
    if _wants_json(request):
        item = cart.items.filter(product_id=product_id).first()
        return JsonResponse(
            {
                "ok": ok,
                "message": message,
                "cart_count": cart.item_count,
                "cart_subtotal": str(cart.subtotal),
                "line_total": str(item.line_total) if item else "0.00",
                "quantity": item.quantity if item else 0,
            }
        )
    messages.success(request, message)
    return redirect("store:cart")


@require_POST
def cart_remove(request, product_id):
    cart = get_cart(request)
    ok, message = remove_cart_item(cart, product_id)
    if _wants_json(request):
        return JsonResponse(
            {
                "ok": ok,
                "message": message,
                "cart_count": cart.item_count,
                "cart_subtotal": str(cart.subtotal),
            }
        )
    messages.success(request, message)
    return redirect("store:cart")


# ---------------------------------------------------------------------------
# Wishlist
# ---------------------------------------------------------------------------
@login_required
def wishlist_view(request):
    items = (
        Wishlist.objects.filter(user=request.user)
        .select_related("product", "product__category")
    )
    return render(request, "store/wishlist.html", {"items": items})


@login_required
@require_POST
def wishlist_toggle(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    entry, created = Wishlist.objects.get_or_create(user=request.user, product=product)
    if not created:
        entry.delete()
    message = "Added to wishlist." if created else "Removed from wishlist."
    if _wants_json(request):
        return JsonResponse(
            {
                "ok": True,
                "wishlisted": created,
                "message": message,
                "wishlist_count": Wishlist.objects.filter(user=request.user).count(),
            }
        )
    messages.success(request, message)
    return redirect(request.POST.get("next") or product.get_absolute_url())


@login_required
@require_POST
def wishlist_to_cart(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    cart = get_cart(request)
    ok, message = add_to_cart(cart, product, 1)
    (messages.success if ok else messages.error)(request, message)
    return redirect("store:cart")


# ---------------------------------------------------------------------------
# Reviews
# ---------------------------------------------------------------------------
@login_required
@require_POST
def review_create(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    existing = Review.objects.filter(product=product, user=request.user).first()
    form = ReviewForm(request.POST, instance=existing)
    if form.is_valid():
        review = form.save(commit=False)
        review.product = product
        review.user = request.user
        review.save()
        messages.success(request, "Thank you for reviewing this product.")
    else:
        messages.error(request, "Please check your review and try again.")
    return redirect(product.get_absolute_url())
