from django.contrib import messages
from django.db.models import Avg, Count, F, Q
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from orders.models import Coupon, DeliverySettings
from store.models import Banner, Category, Product, Review

from .forms import ContactForm, NewsletterForm
from .models import NewsletterSubscriber


def home(request):
    settings_obj = DeliverySettings.load()
    categories = (
        Category.objects.filter(is_active=True)
        .annotate(live_products=Count("products", filter=Q(products__is_active=True)))
        .order_by("sort_order", "name")
    )
    products = Product.objects.active().select_related("category")

    best_sellers = products.filter(is_best_seller=True)[:8]
    if len(best_sellers) < 4:
        best_sellers = products.order_by("-sales_count", "-created_at")[:8]

    featured = products.filter(is_featured=True)[:8]
    offers = (
        products.filter(discount_price__isnull=False, discount_price__lt=F("price"))
        .order_by("-created_at")[:8]
    )
    fresh = (
        Product.objects.active()
        .select_related("category")
        .filter(category__slug__in=["vegetables", "fruits-fresh-essentials"])
        .order_by("-is_featured", "name")[:8]
    )
    vegetable_category = Category.objects.filter(slug="vegetables").first()

    banners = [b for b in Banner.objects.filter(is_active=True) if b.is_live]
    promo_banners = [b for b in banners if b.placement == Banner.Placement.PROMO]

    testimonials = (
        Review.objects.filter(is_approved=True, rating__gte=4)
        .select_related("user", "product")
        .order_by("-created_at")[:6]
    )
    if testimonials:
        rating_summary = Review.objects.filter(is_approved=True).aggregate(
            avg=Avg("rating"), total=Count("id")
        )
    else:
        rating_summary = {"avg": None, "total": 0}

    live_coupons = [c for c in Coupon.objects.filter(is_active=True)[:3] if c.is_live]

    return render(
        request,
        "core/home.html",
        {
            "categories": categories,
            "best_sellers": best_sellers,
            "featured_products": featured,
            "offer_products": offers,
            "fresh_products": fresh,
            "fresh_category": vegetable_category,
            "promo_banners": promo_banners,
            "testimonials": testimonials,
            "rating_summary": rating_summary,
            "live_coupons": live_coupons,
            "store": settings_obj,
            "newsletter_form": NewsletterForm(),
            "contact_form": ContactForm(),
        },
    )


def about(request):
    return render(request, "core/about.html", {"store": DeliverySettings.load()})


@require_POST
def newsletter_subscribe(request):
    form = NewsletterForm(request.POST)
    if form.is_valid():
        _, created = NewsletterSubscriber.objects.get_or_create(
            email=form.cleaned_data["email"].lower(), defaults={"is_active": True}
        )
        messages.success(
            request,
            "You're on the list! Fresh offers will land in your inbox."
            if created
            else "You are already subscribed. Thank you!",
        )
    else:
        messages.error(request, "Please enter a valid email address.")
    return redirect(request.POST.get("next") or "core:home")


@require_POST
def contact(request):
    form = ContactForm(request.POST)
    if form.is_valid():
        form.save()
        messages.success(request, "Message sent. The MATHA STORES team will get back to you soon.")
    else:
        messages.error(request, "Please complete the contact form correctly.")
    return redirect(request.POST.get("next") or "core:contact")


def contact_page(request):
    return render(
        request,
        "core/contact.html",
        {"store": DeliverySettings.load(), "form": ContactForm()},
    )


def handler403(request, exception=None):
    return render(request, "errors/403.html", status=403)


def handler404(request, exception=None):
    return render(request, "errors/404.html", status=404)


def handler500(request):
    return render(request, "errors/500.html", status=500)
