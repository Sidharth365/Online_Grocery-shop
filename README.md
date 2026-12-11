# MATHA STORES — premium grocery e-commerce platform

A production-shaped Django storefront and shopkeeper dashboard for **MATHA STORES**, the mini supermarket run by **Daiz Mathew** at Aruvikuzhy, near Aruvikuzhy Waterfalls, Pallikathodu, Kottayam, Kerala.

The customer site is a server-rendered Django application with a Three.js/GSAP animated homepage. The shopkeeper manages catalogue, stock, orders, coupons and reports from a separate role-protected dashboard — no source-code edits required.

> **Sample data notice:** the seeded catalogue, reviews, coupons and demo logins exist only to demonstrate the workflow. Replace them with the shop's real products, photos and prices before going live. No numbers in the seed are presented as real trading history.

---

## 1. What is included

### Customer storefront
- Animated 3D homepage (Three.js produce, mouse parallax, GSAP scroll) with an optimised CSS/image fallback for mobile and reduced-motion visitors.
- Eight categories: Vegetables; Biscuits & Bakery; Snacks; Fruits & Fresh Essentials; Beverages; Personal Care; Household Essentials; Other Grocery Products.
- Catalogue with search, live search suggestions, category filters, price range, availability filter and six sort modes.
- Product pages with discount pricing, stock indicators, quantity stepper, gallery, wishlist, reviews and ratings, related and recently viewed products.
- Session-aware cart that merges into the account cart after login; server-recalculated totals.
- Registration, login/logout, password reset by email, password change, profile, address book with default address, notifications.
- Checkout with saved addresses, delivery note, coupon codes, delivery charges, free-delivery threshold, COD limit and Razorpay online payments.
- Order history, order status timeline (Placed → Accepted → Preparing → Ready → Out for delivery → Delivered / Cancelled), cancellation with stock restoration, invoices, one-click reorder.
- Loyalty points, product reviews, offers page, newsletter and WhatsApp contact.

### Shopkeeper dashboard (`/dashboard/`)
- KPI overview: total sales, today's revenue, orders, pending/completed, customers, products, low stock, alerts; 14-day revenue chart and status doughnut (Chart.js).
- Product CRUD with image upload and gallery, pricing, discount, stock, visibility, featured/best-seller flags.
- Category CRUD with image upload.
- Inventory screen with stock adjustments, reasons and a stock-movement history; low/out filters; CSV export.
- Order management: search by order/customer/phone/email, status workflow, payment status, delivery details, history; automatic stock return on cancellation.
- Coupons, promotional banners, homepage featured flags.
- Customer list and profiles; block/unblock accounts.
- Reviews moderation, customer message inbox, notifications.
- **Counter Sale (POS)** for walk-in customers: tablet/phone screen, product search, live bill, cash or UPI QR, printable receipt and payment confirmation.
- Sales reports with date range, daily breakdown, best sellers and CSV exports.
- Store settings: address, WhatsApp number, delivery charge, free-delivery threshold, minimum order, COD limit, loyalty rate, invoice prefix/GSTIN and feature toggles.

### Security
- Custom user model with `customer` / `shopkeeper` roles, Django password hashing and validators.
- `shopkeeper_required` decorator on every dashboard view (customers receive 403).
- CSRF on all POST forms and AJAX calls; Django session auth.
- All prices, discounts, coupons, delivery charges and totals recalculated server-side inside a transaction with row locks; browser-posted totals are never trusted.
- Stock revalidated before confirming an order; stock deducted atomically; restored on cancellation.
- Order/invoice access restricted to the owning customer (or shopkeeper).
- Razorpay payments accepted only after HMAC signature verification **and** a server-side fetch confirming the captured amount; webhooks verify their own signature.
- Image uploads go through Django's `ImageField`; HTML is auto-escaped by the template engine.
- Production settings: HSTS, secure cookies, SSL redirect, no-sniff, frame denial, whitenoise static serving.

### Deliberately not faked
Online payments are unavailable (and hidden/disabled with an explanation) until real Razorpay keys are configured. No payment is ever marked paid without a verified Razorpay signature.

---

## 2. Tech stack

| Layer | Choice |
| --- | --- |
| Backend | Python 3.11+, Django 5.2 |
| Database | SQLite in development, PostgreSQL in production via `DATABASE_URL` |
| Templates | Django templates (server-rendered, no separate SPA) |
| Styling | Hand-written CSS (design tokens, responsive, no framework) |
| 3D / motion | Three.js 0.160 (module via CDN import map), GSAP 3.12 + ScrollTrigger |
| Charts | Chart.js 4 (dashboard only) |
| Payments | Razorpay Orders API + signature verification + webhook |
| Static files | WhiteNoise |
| Server | Gunicorn (WSGI) |

React was not used: the storefront does not need a client-side app, and server rendering keeps SEO, auth, CSRF and price calculation simple and secure.

---

## 3. Project structure

```
matha-stores/
├── manage.py
├── requirements.txt
├── .env.example
├── config/                 # settings, root URLs, WSGI/ASGI
├── core/                   # homepage, about/contact, newsletter, seed command, SVG artwork
│   ├── svgart.py           # generated sample product artwork
│   └── management/commands/seed_data.py
├── accounts/               # User (role), CustomerProfile, Address, auth/profile views
├── store/                  # Category, Product, ProductImage, Cart, CartItem, Wishlist,
│   │                       # Review, RecentlyViewed, Banner, InventoryHistory
│   ├── cart.py             # cart helpers (session merge, stock caps)
│   ├── templatetags/       # rupee formatting, rating helpers
│   └── views.py            # catalogue, search, cart, wishlist, reviews
├── orders/                 # DeliverySettings, Coupon, Order, OrderItem, history,
│   │                       # Notification + checkout/order services
│   └── services.py         # totals, transactional order placement, status changes
├── payments/               # Payment model, Razorpay order/verify/webhook views+services
├── dashboard/              # shopkeeper views, forms, URLs
├── templates/
│   ├── base.html, partials/ (header, footer, product card, messages)
│   ├── core/, accounts/, store/, orders/, payments/
│   ├── dashboard/          # dashboard base + 19 management screens
│   └── errors/
├── static/css/             # main.css, shop.css, dashboard.css
├── static/js/              # main.js (AJAX UX), hero3d.js (Three.js scene)
├── media/                  # uploaded product/category images (gitignored)
└── README.md
```

---

## 4. Local installation

Requires Python 3.11 or newer (tested on Python 3.12). Commands below use bash; on Windows use Git Bash or PowerShell equivalents.

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your local environment file
cp .env.example .env
#    Edit .env: set DJANGO_SECRET_KEY and, optionally, Razorpay keys.

# 4. Apply database migrations
python manage.py makemigrations accounts core store orders payments
python manage.py migrate

# 5. Seed the sample catalogue, coupons, banner and store settings
python manage.py seed_data --with-demo

# 6. Run the development server
python manage.py runserver
```

Open http://127.0.0.1:8000/ for the storefront and http://127.0.0.1:8000/dashboard/ for the shopkeeper dashboard.

### Demo accounts created by `--with-demo`

| Role | Username | Password |
| --- | --- | --- |
| Shopkeeper | `daiz` | `MathaStores@2026` |
| Customer | `anand` | `Customer@2026` |
| Customer | `meera` | `Customer@2026` |

These are **development-only** credentials. Never ship them to production. Use `python manage.py seed_data` (without the flag) for catalogue-only seeding.

### Creating the real shopkeeper / admin account

```bash
python manage.py createsuperuser
```
Then in the Django shell mark the account as shopkeeper (superusers are treated as shopkeepers automatically, but the explicit role is neat):

```bash
python manage.py shell -c "from accounts.models import User; u=User.objects.get(username='OWNER'); u.role='shopkeeper'; u.save()"
```

The Django admin remains available at `/django-admin/` as a technical fallback; day-to-day work happens in `/dashboard/`.

---

## 5. Environment variables

Copy `.env.example` to `.env`. Key settings:

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required in production. Long random string. |
| `DJANGO_DEBUG` | `True` locally; `False` in production. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | e.g. `https://mathastores.in` in production. |
| `DATABASE_URL` | Empty = SQLite. Use `postgres://user:pass@host:5432/mathastores` in production. |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | Enable online payments only when both are present. |
| `RAZORPAY_WEBHOOK_SECRET` | Secret configured for the Razorpay webhook. |
| `EMAIL_BACKEND`, `EMAIL_HOST`, ... | SMTP for password-reset emails. Console backend is used by default. |
| `STORE_WHATSAPP` | Store WhatsApp number used by the seed command (edit later in Settings). |
| `DEFAULT_FROM_EMAIL` | Sender for password resets. |

---

## 6. Payments (Razorpay)

1. Create a Razorpay account and generate API keys (test keys first).
2. Put `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` in `.env` (never in source control or client code).
3. Restart the server. Checkout will now offer "Pay online"; the amount is created server-side with Razorpay's Orders API.
4. Add a webhook in the Razorpay dashboard pointing to `https://your-domain/payments/webhook/` with events `payment.captured` and `payment.failed`, and put its secret in `RAZORPAY_WEBHOOK_SECRET`.
5. Test with Razorpay test cards. A payment is only marked `paid` after:
   - the browser signature verifies against your key secret, and
   - the server fetches the payment from Razorpay and confirms the captured amount equals the order total.
6. Switch to live keys when ready and re-test a small real order.

If keys are absent, online payment is hidden/disabled and the API refuses to create orders — nothing is simulated.

## 7. In-store counter sale (POS)

A walk-in mode for the shop counter, designed for a tablet or phone on the counter:

1. Sign in as the shopkeeper and open **Dashboard → Counter sale** (`/dashboard/counter/`).
2. Tap products (or search by name/brand/SKU — a barcode scanner that types the SKU and presses Enter works too). The live bill is on the right; quantities can be adjusted or removed.
3. Optionally type the customer's name/phone for the receipt.
4. Choose **Cash** or **UPI QR** and press **Complete sale**.
5. **Cash:** the order is saved as paid and delivered, and stock is deducted immediately.
6. **UPI:** the order is saved as *pending*, a QR for the exact total is shown on screen and on the printable receipt. The customer scans it with any UPI app (GPay, PhonePe, Paytm, bank app). When the money arrives, the shopkeeper presses **Payment received** on the receipt — the order becomes paid and delivered.

Nothing is auto-marked as paid: the shopkeeper confirms every UPI payment. Counter sales appear in **Orders** labelled *Counter*, in sales reports, and in stock history; each has a printable receipt.

### Enable UPI at the counter
**Dashboard → Store settings → Counter UPI payments**:
- **UPI ID / VPA** — the shop's actual UPI ID, e.g. `mathastores@okhdfcbank` (from the bank, GPay Business or PhonePe Business account).
- **Payee name** — shown in the customer's UPI app (defaults to the store name).

Cash sales work without any configuration. If no UPI ID is set, the UPI button stays disabled with a link to settings, and the API refuses UPI sales rather than showing a broken QR. The generated QR uses the standard `upi://pay` intent with the amount locked to the order total server-side — it is a real payment request, not a placeholder.

> Use the shop's genuine VPA here. A wrong UPI ID means customers cannot complete the transfer.

## 8. WhatsApp notifications

The platform ships with link-based WhatsApp support that needs no paid API:
- Header/footer/order pages open a pre-filled `wa.me` chat with the shop.
- Order details include a WhatsApp action for the customer.
- The shop receives in-dashboard notifications for new orders, low stock, cancellations and payment updates.
- `whatsapp_notifications_enabled` in Settings toggles the related messaging surfaces.

For automated outbound WhatsApp messages (Cloud API / Twilio), add the provider credentials and a small service that posts to their API from `orders/services.py` notification hooks. That requires a verified WhatsApp Business account; it is intentionally not faked here.

---

## 9. Testing

```bash
python manage.py check
python manage.py test
```

The suite covers:
- cart totals, stock caps and quantity removal,
- storefront smoke tests (home, shop, category, product, search JSON, cart),
- customer 403 on the dashboard,
- server-side order totals, free-delivery threshold, coupon maths, expired coupons,
- stock deduction and restoration on cancellation,
- cross-customer order access protection,
- Razorpay signature and webhook verification.

---

## 10. Production deployment (PostgreSQL + Gunicorn)

1. Provision PostgreSQL and set `DATABASE_URL`.
2. Set `DJANGO_DEBUG=False`, a strong `DJANGO_SECRET_KEY`, real `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain`.
3. Configure SMTP for password-reset emails.
4. Install dependencies and run:
   ```bash
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py seed_data          # optional: sample catalogue only
   python manage.py createsuperuser    # create the real shopkeeper
   ```
5. Serve with Gunicorn:
   ```bash
   gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3
   ```
6. Put Nginx (or the platform proxy) in front, terminating TLS and forwarding to Gunicorn. Serve `/media/` from Nginx or object storage; WhiteNoise handles `/static/`.
7. Set up database and media backups, plus uptime monitoring.
8. Point the Razorpay webhook at the production domain and re-test payments.

Checklist before handover:
- Replace seed products/photos/prices with the shop's real catalogue.
- Set the real WhatsApp number, phone, email, address and opening hours in **Dashboard → Store settings**.
- Delete demo accounts (`daiz`, `anand`, `meera`, `joseph`) or change their passwords.
- Create the owner's account with a strong password.
- Configure SMTP and test a password reset.
- Run through one COD order and one Razorpay test order end to end.

---

## 11. Data model summary

- **User** (custom, role customer/shopkeeper) → **CustomerProfile** (loyalty points) → **Address** (one default per user, enforced by a conditional unique constraint).
- **Category** → **Product** → **ProductImage**; products carry price, discount, stock, low-stock threshold, visibility and merchandising flags.
- **Cart** (user or session) → **CartItem**; **Wishlist**, **Review** (unique per customer/product), **RecentlyViewed**, **Banner**.
- **Order** (status + payment status, address snapshot, totals, coupon) → **OrderItem** (price/name snapshot) and **OrderStatusHistory**.
- **Coupon** (percent/flat, minimum, cap, validity, usage limits), **DeliverySettings** (singleton), **Notification**, **InventoryHistory**.
- **Payment** (Razorpay order/payment IDs, signature, amount, status, raw response).

Order totals are always recomputed from current database prices; order items retain snapshots so historical invoices stay accurate if a product changes later.

---

## 12. Feature configuration for the shopkeeper

Everything below is controlled in **Dashboard → Store settings**, no code edits:

- Delivery charge, free-delivery threshold, minimum order value.
- Cash on Delivery on/off and its maximum order value.
- Online payment on/off (requires server keys).
- Coupons on/off, loyalty points on/off and points per ₹100.
- Low-stock alerts and default threshold.
- WhatsApp notification surfaces.
- Invoice prefix and GSTIN.

---

## 13. Known limitations / next steps

- Seeded images are generated SVG illustrations; real product photography should be uploaded from the dashboard.
- WhatsApp integration is deep-link/notification based; automated outbound messaging needs a WhatsApp Business API provider.
- Counter UPI payments require the shop's real UPI ID and a manual confirmation by staff; automatic UPI settlement notifications would need a PSP webhook (e.g. Razorpay Smart Collect).
- The counter screen keeps the current bill in memory only — refreshing the page clears an unfinished bill (completed sales are always saved).
- Order status updates are dashboard-driven (no courier API integration) — appropriate for a local delivery route.
- A production deployment should add scheduled backups, error monitoring (e.g. Sentry) and a CDN for media if traffic grows.
- Phase roadmap: the customer experience, catalogue, auth, cart/checkout, dashboard, order workflow and payment verification are implemented. Future work could add delivery-slot selection, SMS OTP login and a courier hand-off screen.

---

© MATHA STORES · Daiz Mathew · Aruvikuzhy, Pallikathodu, Kottayam, Kerala
