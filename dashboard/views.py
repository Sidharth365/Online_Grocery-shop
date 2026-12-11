import csv
import json
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncDate
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from urllib.parse import quote

from core.models import ContactMessage
from core.permissions import shopkeeper_required
from core.qr import counter_upi_qr
from orders.models import (
    Coupon,
    DeliverySettings,
    Notification,
    Order,
    OrderItem,
    OrderStatusHistory,
)
from orders.services import CheckoutError, change_order_status, place_counter_sale
from store.models import (
    Banner,
    Category,
    InventoryHistory,
    Product,
    ProductImage,
    Review,
)

from .forms import (
    BannerForm,
    CategoryForm,
    CouponForm,
    DeliverySettingsForm,
    InventoryAdjustForm,
    OrderStatusForm,
    ProductForm,
)

REVENUE_STATUSES = [
    Order.Status.ACCEPTED, Order.Status.PREPARING, Order.Status.READY,
    Order.Status.OUT_FOR_DELIVERY, Order.Status.DELIVERED,
]


def _revenue_qs():
    return Order.objects.exclude(status__in=[Order.Status.CANCELLED, Order.Status.REJECTED])


@shopkeeper_required
def overview(request):
    today = timezone.localdate()
    revenue_qs = _revenue_qs()

    totals = revenue_qs.aggregate(
        total=Coalesce(Sum("total"), Value(Decimal("0")), output_field=DecimalField())
    )
    today_revenue = revenue_qs.filter(placed_at__date=today).aggregate(
        total=Coalesce(Sum("total"), Value(Decimal("0")), output_field=DecimalField())
    )["total"]

    status_counts = dict(Order.objects.values_list("status").annotate(count=Count("id")))
    low_stock = Product.objects.filter(is_active=True, stock__lte=F("low_stock_threshold"))
    pending_count = Order.objects.filter(
        status__in=[Order.Status.PLACED, Order.Status.ACCEPTED, Order.Status.PREPARING]
    ).count()

    days = [today - timedelta(days=offset) for offset in range(13, -1, -1)]
    daily = (
        revenue_qs.filter(placed_at__date__gte=days[0])
        .annotate(day=TruncDate("placed_at"))
        .values("day")
        .annotate(revenue=Sum("total"), orders=Count("id"))
    )
    daily_map = {row["day"]: row for row in daily}
    chart_labels = [f"{d:%d %b}" for d in days]
    chart_revenue = [float(daily_map.get(d, {}).get("revenue") or 0) for d in days]
    chart_orders = [daily_map.get(d, {}).get("orders", 0) for d in days]

    top_products = (
        Product.objects.filter(sales_count__gt=0)
        .order_by("-sales_count")[:5]
    )
    recent_orders = Order.objects.select_related("user").order_by("-placed_at")[:8]

    context = {
        "total_sales": totals["total"],
        "today_revenue": today_revenue,
        "total_orders": Order.objects.count(),
        "pending_orders": pending_count,
        "completed_orders": status_counts.get(Order.Status.DELIVERED, 0),
        "cancelled_orders": status_counts.get(Order.Status.CANCELLED, 0),
        "total_customers": _customer_count(),
        "total_products": Product.objects.count(),
        "low_stock_count": low_stock.count(),
        "low_stock": low_stock.order_by("stock")[:6],
        "recent_orders": recent_orders,
        "top_products": top_products,
        "chart_labels": chart_labels,
        "chart_revenue": chart_revenue,
        "chart_orders": chart_orders,
        "status_breakdown": [
            {"label": label, "value": status_counts.get(value, 0)}
            for value, label in Order.Status.choices
        ],
        "unread_notifications": Notification.objects.filter(is_read=False, user__isnull=True).count(),
        "open_messages": ContactMessage.objects.filter(is_handled=False).count(),
        "chart_max": max(chart_revenue) if chart_revenue else 0,
    }
    return render(request, "dashboard/overview.html", context)


def _customer_count():
    from django.contrib.auth import get_user_model

    return get_user_model().objects.filter(role="customer").count()


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------
@shopkeeper_required
def product_list(request):
    query = (request.GET.get("q") or "").strip()
    category = request.GET.get("category") or ""
    stock = request.GET.get("stock") or ""
    products = Product.objects.select_related("category").order_by("-updated_at")
    if query:
        products = products.filter(Q(name__icontains=query) | Q(sku__icontains=query) | Q(brand__icontains=query))
    if category:
        products = products.filter(category__slug=category)
    if stock == "low":
        products = products.filter(stock__lte=F("low_stock_threshold"), stock__gt=0)
    elif stock == "out":
        products = products.filter(stock=0)
    return render(
        request,
        "dashboard/products.html",
        {
            "products": products,
            "categories": Category.objects.all(),
            "filters": {"q": query, "category": category, "stock": stock},
        },
    )


def _save_gallery(product, files):
    start = product.gallery.count()
    for index, image in enumerate(files):
        ProductImage.objects.create(
            product=product, image=image, alt_text=product.name, sort_order=start + index
        )


@shopkeeper_required
def product_create(request):
    form = ProductForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        _save_gallery(product, request.FILES.getlist("gallery_images"))
        InventoryHistory.objects.create(
            product=product, change=product.stock, stock_after=product.stock,
            reason="Product created", created_by=request.user,
        )
        messages.success(request, f"{product.name} created.")
        return redirect("dashboard:products")
    return render(
        request,
        "dashboard/product_form.html",
        {"form": form, "title": "Add product", "product": None},
    )


@shopkeeper_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    previous_stock = product.stock
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        _save_gallery(product, request.FILES.getlist("gallery_images"))
        if product.stock != previous_stock:
            InventoryHistory.objects.create(
                product=product,
                change=product.stock - previous_stock,
                stock_after=product.stock,
                reason="Stock updated from product form",
                created_by=request.user,
            )
        messages.success(request, f"{product.name} updated.")
        return redirect("dashboard:products")
    return render(
        request,
        "dashboard/product_form.html",
        {"form": form, "title": f"Edit {product.name}", "product": product},
    )


@shopkeeper_required
@require_POST
def product_toggle(request, pk):
    product = get_object_or_404(Product, pk=pk)
    product.is_active = not product.is_active
    product.save(update_fields=["is_active", "updated_at"])
    messages.success(
        request,
        f"{product.name} is now {'active' if product.is_active else 'hidden'}.",
    )
    return redirect(request.POST.get("next") or "dashboard:products")


@shopkeeper_required
@require_POST
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    name = product.name
    product.delete()
    messages.success(request, f"{name} deleted.")
    return redirect("dashboard:products")


@shopkeeper_required
@require_POST
def gallery_delete(request, pk):
    image = get_object_or_404(ProductImage, pk=pk)
    product_id = image.product_id
    image.delete()
    messages.success(request, "Gallery image removed.")
    return redirect("dashboard:product_edit", pk=product_id)


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------
@shopkeeper_required
def category_list(request):
    categories = Category.objects.annotate(product_total=Count("products"))
    return render(request, "dashboard/categories.html", {"categories": categories})


@shopkeeper_required
def category_create(request):
    form = CategoryForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        category = form.save()
        messages.success(request, f"Category '{category.name}' created.")
        return redirect("dashboard:categories")
    return render(
        request, "dashboard/category_form.html",
        {"form": form, "title": "Add category"},
    )


@shopkeeper_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    form = CategoryForm(request.POST or None, request.FILES or None, instance=category)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category updated.")
        return redirect("dashboard:categories")
    return render(
        request, "dashboard/category_form.html",
        {"form": form, "title": f"Edit {category.name}"},
    )


@shopkeeper_required
@require_POST
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if category.products.exists():
        messages.error(
            request,
            "Move or delete the products in this category before removing it.",
        )
        return redirect("dashboard:categories")
    name = category.name
    category.delete()
    messages.success(request, f"Category '{name}' deleted.")
    return redirect("dashboard:categories")


# ---------------------------------------------------------------------------
# Inventory
# ---------------------------------------------------------------------------
@shopkeeper_required
def inventory(request):
    products = Product.objects.select_related("category").order_by("stock", "name")
    stock_filter = request.GET.get("stock", "")
    if stock_filter == "low":
        products = products.filter(stock__lte=F("low_stock_threshold"), stock__gt=0)
    elif stock_filter == "out":
        products = products.filter(stock=0)
    history = InventoryHistory.objects.select_related("product", "created_by")[:40]
    return render(
        request,
        "dashboard/inventory.html",
        {
            "products": products,
            "history": history,
            "form": InventoryAdjustForm(),
            "stock_filter": stock_filter,
            "low_count": Product.objects.filter(stock__lte=F("low_stock_threshold"), stock__gt=0).count(),
            "out_count": Product.objects.filter(stock=0).count(),
        },
    )


@shopkeeper_required
@require_POST
def inventory_adjust(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = InventoryAdjustForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a valid stock change and reason.")
        return redirect("dashboard:inventory")

    change = form.cleaned_data["change"]
    reason = form.cleaned_data["reason"]
    if product.stock + change < 0:
        messages.error(request, "That would make the stock negative.")
        return redirect("dashboard:inventory")

    InventoryHistory.objects.create(
        product=product,
        change=change,
        stock_after=product.stock + change,
        reason=reason,
        created_by=request.user,
    )
    product.stock = product.stock + change
    product.save(update_fields=["stock", "updated_at"])
    messages.success(request, f"{product.name}: stock is now {product.stock}.")
    return redirect("dashboard:inventory")


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------
@shopkeeper_required
def order_list(request):
    query = (request.GET.get("q") or "").strip()
    status = request.GET.get("status") or ""
    payment = request.GET.get("payment") or ""
    orders = Order.objects.select_related("user").prefetch_related("items").order_by("-placed_at")
    if query:
        orders = orders.filter(
            Q(number__icontains=query)
            | Q(ship_full_name__icontains=query)
            | Q(ship_phone__icontains=query)
            | Q(user__email__icontains=query)
        )
    if status:
        orders = orders.filter(status=status)
    if payment:
        orders = orders.filter(payment_status=payment)
    return render(
        request,
        "dashboard/orders.html",
        {
            "orders": orders,
            "statuses": Order.Status.choices,
            "payment_statuses": Order.PaymentStatus.choices,
            "filters": {"q": query, "status": status, "payment": payment},
        },
    )


@shopkeeper_required
def order_detail(request, number):
    order = get_object_or_404(
        Order.objects.select_related("user", "coupon").prefetch_related("items", "history", "payments"),
        number=number,
    )
    if request.method == "POST":
        form = OrderStatusForm(request.POST)
        if form.is_valid():
            new_status = form.cleaned_data["status"]
            if new_status == order.status:
                messages.info(request, "That is already the current status.")
            else:
                change_order_status(
                    order, new_status, user=request.user, note=form.cleaned_data["note"]
                )
                messages.success(
                    request, f"Order {order.number} marked as {order.get_status_display()}."
                )
            return redirect("dashboard:order_detail", number=order.number)
        messages.error(request, "Choose a valid status.")
    else:
        form = OrderStatusForm(initial={"status": order.status})

    return render(
        request,
        "dashboard/order_detail.html",
        {"order": order, "form": form},
    )


@shopkeeper_required
@require_POST
def order_payment_status(request, number):
    order = get_object_or_404(Order, number=number)
    new_status = request.POST.get("payment_status", "")
    valid = {choice for choice, _ in Order.PaymentStatus.choices}
    if new_status not in valid:
        messages.error(request, "Invalid payment status.")
    else:
        order.payment_status = new_status
        order.save(update_fields=["payment_status"])
        messages.success(request, "Payment status updated.")
    return redirect("dashboard:order_detail", number=order.number)


# ---------------------------------------------------------------------------
# Coupons
# ---------------------------------------------------------------------------
@shopkeeper_required
def coupon_list(request):
    return render(
        request,
        "dashboard/coupons.html",
        {"coupons": Coupon.objects.annotate(order_count=Count("orders"))},
    )


@shopkeeper_required
def coupon_create(request):
    form = CouponForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Coupon created.")
        return redirect("dashboard:coupons")
    return render(
        request, "dashboard/coupon_form.html",
        {"form": form, "title": "Create coupon"},
    )


@shopkeeper_required
def coupon_edit(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    form = CouponForm(request.POST or None, instance=coupon)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Coupon updated.")
        return redirect("dashboard:coupons")
    return render(
        request, "dashboard/coupon_form.html",
        {"form": form, "title": f"Edit {coupon.code}"},
    )


@shopkeeper_required
@require_POST
def coupon_delete(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    coupon.delete()
    messages.success(request, "Coupon deleted.")
    return redirect("dashboard:coupons")


# ---------------------------------------------------------------------------
# Banners
# ---------------------------------------------------------------------------
@shopkeeper_required
def banner_list(request):
    return render(
        request, "dashboard/banners.html",
        {"banners": Banner.objects.all()},
    )


@shopkeeper_required
def banner_create(request):
    form = BannerForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Banner created.")
        return redirect("dashboard:banners")
    return render(
        request, "dashboard/banner_form.html", {"form": form, "title": "Add banner"}
    )


@shopkeeper_required
def banner_edit(request, pk):
    banner = get_object_or_404(Banner, pk=pk)
    form = BannerForm(request.POST or None, request.FILES or None, instance=banner)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Banner updated.")
        return redirect("dashboard:banners")
    return render(
        request, "dashboard/banner_form.html",
        {"form": form, "title": f"Edit {banner.title}"},
    )


@shopkeeper_required
@require_POST
def banner_delete(request, pk):
    get_object_or_404(Banner, pk=pk).delete()
    messages.success(request, "Banner deleted.")
    return redirect("dashboard:banners")


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------
@shopkeeper_required
def customer_list(request):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    query = (request.GET.get("q") or "").strip()
    customers = (
        User.objects.filter(role="customer")
        .annotate(
            order_total=Count("orders"),
            spent=Coalesce(Sum("orders__total"), Value(Decimal("0")), output_field=DecimalField()),
        )
        .order_by("-date_joined")
    )
    if query:
        customers = customers.filter(
            Q(username__icontains=query)
            | Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(phone__icontains=query)
        )
    return render(
        request, "dashboard/customers.html",
        {"customers": customers, "query": query},
    )


@shopkeeper_required
def customer_detail(request, pk):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    customer = get_object_or_404(User, pk=pk, role="customer")
    orders = customer.orders.prefetch_related("items").order_by("-placed_at")
    return render(
        request,
        "dashboard/customer_detail.html",
        {"customer": customer, "orders": orders, "addresses": customer.addresses.all()},
    )


@shopkeeper_required
@require_POST
def customer_toggle(request, pk):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    customer = get_object_or_404(User, pk=pk, role="customer")
    customer.is_active = not customer.is_active
    customer.save(update_fields=["is_active"])
    messages.success(
        request,
        f"{customer.display_name} is now {'active' if customer.is_active else 'blocked'}.",
    )
    return redirect("dashboard:customers")


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
def _report_range(request):
    today = timezone.localdate()
    try:
        start = timezone.datetime.strptime(
            request.GET.get("start", ""), "%Y-%m-%d"
        ).date()
    except ValueError:
        start = today - timedelta(days=29)
    try:
        end = timezone.datetime.strptime(request.GET.get("end", ""), "%Y-%m-%d").date()
    except ValueError:
        end = today
    if end < start:
        start, end = end, start
    return start, end


def _report_data(start, end):
    orders = (
        Order.objects.exclude(status__in=[Order.Status.CANCELLED, Order.Status.REJECTED])
        .filter(placed_at__date__range=(start, end))
    )
    summary = orders.aggregate(
        revenue=Coalesce(Sum("total"), Value(Decimal("0")), output_field=DecimalField()),
        delivered=Count("id", filter=Q(status=Order.Status.DELIVERED)),
    )
    daily = (
        orders.annotate(day=TruncDate("placed_at"))
        .values("day")
        .annotate(revenue=Sum("total"), count=Count("id"))
        .order_by("day")
    )
    top_products = (
        OrderItem.objects.filter(order__in=orders)
        .values("product_name")
        .annotate(units=Sum("quantity"), revenue=Sum(F("unit_price") * F("quantity")))
        .order_by("-units")[:10]
    )
    return orders, summary, list(daily), list(top_products)


@shopkeeper_required
def reports(request):
    start, end = _report_range(request)
    orders, summary, daily, top_products = _report_data(start, end)
    return render(
        request,
        "dashboard/reports.html",
        {
            "start": start,
            "end": end,
            "summary": summary,
            "order_count": orders.count(),
            "daily": daily,
            "top_products": top_products,
            "avg_order": (summary["revenue"] / orders.count()) if orders.count() else 0,
        },
    )


@shopkeeper_required
def report_export(request):
    start, end = _report_range(request)
    orders, _, _, _ = _report_data(start, end)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = (
        f'attachment; filename="matha-orders-{start}-to-{end}.csv"'
    )
    writer = csv.writer(response)
    writer.writerow(
        ["Order", "Date", "Customer", "Phone", "Items", "Subtotal", "Discount",
         "Delivery", "Total", "Payment", "Payment status", "Status"]
    )
    for order in orders.select_related("user").prefetch_related("items"):
        writer.writerow([
            order.number,
            timezone.localtime(order.placed_at).strftime("%Y-%m-%d %H:%M"),
            order.ship_full_name,
            order.ship_phone,
            order.total_quantity,
            order.subtotal,
            order.discount,
            order.delivery_charge,
            order.total,
            order.get_payment_method_display(),
            order.get_payment_status_display(),
            order.get_status_display(),
        ])
    return response


@shopkeeper_required
def inventory_report(request):
    products = Product.objects.select_related("category").order_by("stock")
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="matha-inventory.csv"'
    writer = csv.writer(response)
    writer.writerow(["Product", "SKU", "Category", "Price", "Stock", "Threshold", "Status"])
    for product in products:
        writer.writerow([
            product.name, product.sku, product.category.name, product.price,
            product.stock, product.low_stock_threshold,
            "Out of stock" if product.stock == 0 else ("Low" if product.is_low_stock else "OK"),
        ])
    return response


# ---------------------------------------------------------------------------
# Settings, notifications, messages, reviews
# ---------------------------------------------------------------------------
@shopkeeper_required
def store_settings(request):
    settings_obj = DeliverySettings.load()
    form = DeliverySettingsForm(request.POST or None, instance=settings_obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Store settings saved.")
        return redirect("dashboard:settings")
    return render(
        request, "dashboard/settings.html",
        {"form": form, "store": settings_obj},
    )


@shopkeeper_required
def notifications(request):
    items = Notification.objects.filter(user__isnull=True)[:100]
    Notification.objects.filter(user__isnull=True, is_read=False).update(is_read=True)
    return render(request, "dashboard/notifications.html", {"notifications": items})


@shopkeeper_required
def messages_inbox(request):
    contact_messages = ContactMessage.objects.all()
    unread_count = contact_messages.filter(is_handled=False).count()
    return render(
        request, "dashboard/messages.html",
        {"messages_list": contact_messages, "unread_count": unread_count},
    )


@shopkeeper_required
@require_POST
def message_handled(request, pk):
    message = get_object_or_404(ContactMessage, pk=pk)
    message.is_handled = not message.is_handled
    message.save(update_fields=["is_handled"])
    return redirect("dashboard:messages")


@shopkeeper_required
def reviews(request):
    review_qs = Review.objects.select_related("product", "user").order_by("-created_at")
    return render(request, "dashboard/reviews.html", {"reviews": review_qs})


@shopkeeper_required
@require_POST
def review_toggle(request, pk):
    review = get_object_or_404(Review, pk=pk)
    review.is_approved = not review.is_approved
    review.save(update_fields=["is_approved"])
    messages.success(request, "Review visibility updated.")
    return redirect("dashboard:reviews")


# ---------------------------------------------------------------------------
# Counter / POS sales
# ---------------------------------------------------------------------------
def _counter_product_payload(products):
    return [
        {
            "id": p.pk,
            "name": p.name,
            "sku": p.sku,
            "price": str(p.current_price),
            "mrp": str(p.price),
            "unit": p.unit,
            "stock": p.stock,
            "category": p.category.name,
            "image": p.image.url if p.image else "",
        }
        for p in products
    ]


def _counter_quick_products(limit=6):
    """Best sellers of the day first, topped up with featured shelves."""
    today = timezone.localdate()
    sold = (
        OrderItem.objects.filter(
            order__channel=Order.Channel.COUNTER, order__placed_at__date=today
        )
        .values("product_id")
        .annotate(qty=Sum("quantity"))
        .order_by("-qty", "product_id")[:limit]
    )
    ids = [row["product_id"] for row in sold if row["product_id"]]
    by_id = {
        p.pk: p
        for p in Product.objects.active().in_stock().select_related("category").filter(pk__in=ids)
    }
    quick = [by_id[pk] for pk in ids if pk in by_id]
    if len(quick) < limit:
        quick.extend(
            Product.objects.active()
            .in_stock()
            .select_related("category")
            .exclude(pk__in=[p.pk for p in quick])
            .order_by("-is_featured", "name")[: limit - len(quick)]
        )
    return quick


def _counter_today_stats():
    today_orders = Order.objects.filter(
        channel=Order.Channel.COUNTER, placed_at__date=timezone.localdate()
    )
    total = today_orders.aggregate(amount=Sum("total"))["amount"] or Decimal("0")
    return today_orders.count(), total


@shopkeeper_required
def counter(request):
    store = DeliverySettings.load()
    today_bills, today_total = _counter_today_stats()
    return render(
        request,
        "dashboard/counter.html",
        {
            "categories": Category.objects.filter(is_active=True).order_by("sort_order", "name"),
            "store": store,
            "upi_configured": bool(store.upi_id),
            "today_bills": today_bills,
            "today_total": today_total,
        },
    )


@shopkeeper_required
def counter_products(request):
    query = (request.GET.get("q") or "").strip()
    category = request.GET.get("category") or ""
    products = Product.objects.active().in_stock().select_related("category")
    if query:
        products = products.filter(
            Q(name__icontains=query)
            | Q(sku__icontains=query)
            | Q(brand__icontains=query)
            | Q(category__name__icontains=query)
        )
    if category:
        products = products.filter(category__slug=category)
    return JsonResponse(
        {
            "products": _counter_product_payload(products.order_by("name")[:60]),
            "quick": _counter_product_payload(_counter_quick_products()),
        }
    )


@shopkeeper_required
def counter_lookup(request):
    """Find a returning counter customer by the last 10 digits of their phone."""
    digits = "".join(ch for ch in (request.GET.get("phone") or "") if ch.isdigit())
    if len(digits) < 10:
        return JsonResponse({"ok": True, "found": False})
    bills = Order.objects.filter(
        channel=Order.Channel.COUNTER, ship_phone__endswith=digits[-10:]
    )
    last = bills.order_by("-placed_at").first()
    return JsonResponse(
        {
            "ok": True,
            "found": bool(last),
            "name": last.ship_full_name if last else "",
            "bills": bills.count(),
            "last_visit": timezone.localtime(last.placed_at).strftime("%d %b") if last else "",
        }
    )


@shopkeeper_required
@require_POST
def counter_checkout(request):
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "message": "Invalid request."}, status=400)

    method = payload.get("payment_method")
    if method not in {"cash", "upi"}:
        return JsonResponse({"ok": False, "message": "Choose cash or UPI."}, status=400)

    store = DeliverySettings.load()
    if method == "upi" and not store.upi_id:
        return JsonResponse(
            {
                "ok": False,
                "message": "Add your UPI ID in Store settings before accepting UPI at the counter.",
            },
            status=400,
        )

    try:
        order = place_counter_sale(
            items=payload.get("items", []),
            customer_name=payload.get("customer_name", ""),
            phone=payload.get("phone", ""),
            discount=payload.get("discount", 0),
            payment_method=Order.PaymentMethod.CASH
            if method == "cash"
            else Order.PaymentMethod.UPI,
            served_by=request.user,
        )
    except CheckoutError as exc:
        return JsonResponse({"ok": False, "message": str(exc)}, status=400)

    qr = None
    upi_uri = None
    if order.payment_method == Order.PaymentMethod.UPI and order.payment_status != Order.PaymentStatus.PAID:
        upi_uri, qr = counter_upi_qr(order.total, f"Order {order.number}", store)

    today_bills, today_total = _counter_today_stats()
    return JsonResponse(
        {
            "ok": True,
            "order_number": order.number,
            "total": str(order.total),
            "payment_method": order.get_payment_method_display(),
            "payment_status": order.get_payment_status_display(),
            "paid": order.payment_status == Order.PaymentStatus.PAID,
            "qr": qr,
            "upi_uri": upi_uri,
            "receipt_url": reverse("dashboard:counter_receipt", args=[order.number]),
            "today_bills": today_bills,
            "today_total": f"{today_total:.2f}",
        }
    )


@shopkeeper_required
def counter_receipt(request, number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items", "history"),
        number=number,
        channel=Order.Channel.COUNTER,
    )
    qr = None
    if order.payment_method == Order.PaymentMethod.UPI and order.payment_status != Order.PaymentStatus.PAID:
        _, qr = counter_upi_qr(
            order.total, f"Order {order.number}", DeliverySettings.load()
        )
    whatsapp_url = ""
    digits = "".join(ch for ch in (order.ship_phone or "") if ch.isdigit())
    if len(digits) >= 10:
        number = "91" + digits[-10:] if len(digits) == 10 else digits
        note = (
            f"MATHA STORES\nBill {order.number}\n"
            f"Total: ₹{order.total:.2f}\n{order.get_payment_status_display()}\n"
            "Thank you for shopping with us!"
        )
        whatsapp_url = f"https://wa.me/{number}?text={quote(note)}"

    return render(
        request,
        "dashboard/counter_receipt.html",
        {
            "order": order,
            "qr": qr,
            "store": DeliverySettings.load(),
            "whatsapp_url": whatsapp_url,
            "auto_print": request.GET.get("print") == "1",
        },
    )


@shopkeeper_required
@require_POST
def counter_mark_paid(request, number):
    order = get_object_or_404(Order, number=number, channel=Order.Channel.COUNTER)
    if order.payment_status == Order.PaymentStatus.PAID:
        messages.info(request, f"Order {order.number} is already marked paid.")
        return redirect("dashboard:counter_receipt", number=order.number)

    with transaction.atomic():
        order.payment_status = Order.PaymentStatus.PAID
        order.status = Order.Status.DELIVERED
        order.delivered_at = timezone.now()
        order.save(update_fields=["payment_status", "status", "delivered_at", "updated_at"])
        OrderStatusHistory.objects.create(
            order=order,
            status=Order.Status.DELIVERED,
            note="UPI payment confirmed at counter",
            changed_by=request.user,
        )
    messages.success(request, f"Payment received for {order.number}.")
    return redirect("dashboard:counter_receipt", number=order.number)
