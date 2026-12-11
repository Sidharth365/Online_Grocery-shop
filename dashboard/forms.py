from django import forms

from orders.models import Coupon, DeliverySettings, Order
from store.models import Banner, Category, Product

DATETIME_WIDGET = forms.DateTimeInput(
    attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
)
DATETIME_INPUT_FORMATS = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "category", "name", "sku", "brand", "description", "unit",
            "price", "discount_price", "stock", "low_stock_threshold",
            "image", "is_active", "is_featured", "is_best_seller",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field.widget, (forms.CheckboxInput, forms.ClearableFileInput)):
                continue
            field.widget.attrs.setdefault("class", "form-input")

    def clean(self):
        data = super().clean()
        price = data.get("price")
        discount = data.get("discount_price")
        if price is not None and price <= 0:
            self.add_error("price", "Price must be greater than zero.")
        if discount and price and discount >= price:
            self.add_error("discount_price", "Discount price must be lower than the regular price.")
        if data.get("low_stock_threshold", 0) > 9999:
            self.add_error("low_stock_threshold", "Keep the threshold realistic.")
        return data


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "tagline", "description", "image", "is_active", "sort_order"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field.widget, (forms.CheckboxInput, forms.ClearableFileInput)):
                continue
            field.widget.attrs.setdefault("class", "form-input")


class InventoryAdjustForm(forms.Form):
    change = forms.IntegerField(
        label="Stock change",
        help_text="Use a positive number to add stock, negative to reduce.",
        widget=forms.NumberInput(attrs={"class": "form-input", "placeholder": "e.g. 24 or -3"}),
    )
    reason = forms.CharField(
        max_length=160,
        widget=forms.TextInput(attrs={"class": "form-input", "placeholder": "New delivery, damage, recount..."}),
    )


class OrderStatusForm(forms.Form):
    status = forms.ChoiceField(choices=Order.Status.choices, widget=forms.Select(attrs={"class": "form-input"}))
    note = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-input", "placeholder": "Optional note shared with the customer"}
        ),
    )


class CouponForm(forms.ModelForm):
    class Meta:
        model = Coupon
        fields = [
            "code", "description", "discount_type", "value", "min_order_value",
            "max_discount", "valid_from", "valid_to", "usage_limit",
            "per_user_limit", "is_active",
        ]
        widgets = {
            "valid_from": DATETIME_WIDGET,
            "valid_to": DATETIME_WIDGET,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["valid_from"].input_formats = DATETIME_INPUT_FORMATS
        self.fields["valid_to"].input_formats = DATETIME_INPUT_FORMATS
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                continue
            field.widget.attrs.setdefault("class", "form-input")

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()

    def clean(self):
        data = super().clean()
        valid_from, valid_to = data.get("valid_from"), data.get("valid_to")
        if valid_from and valid_to and valid_to <= valid_from:
            self.add_error("valid_to", "The expiry must be after the start date.")
        if data.get("discount_type") == Coupon.DiscountType.PERCENT and data.get("value", 0) > 100:
            self.add_error("value", "A percentage discount cannot exceed 100.")
        return data


class BannerForm(forms.ModelForm):
    class Meta:
        model = Banner
        fields = [
            "title", "subtitle", "badge", "image", "link",
            "placement", "is_active", "starts_at", "ends_at", "sort_order",
        ]
        widgets = {"starts_at": DATETIME_WIDGET, "ends_at": DATETIME_WIDGET}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["starts_at"].input_formats = DATETIME_INPUT_FORMATS
        self.fields["ends_at"].input_formats = DATETIME_INPUT_FORMATS
        for name, field in self.fields.items():
            if isinstance(field.widget, (forms.CheckboxInput, forms.ClearableFileInput)):
                continue
            field.widget.attrs.setdefault("class", "form-input")


class DeliverySettingsForm(forms.ModelForm):
    class Meta:
        model = DeliverySettings
        fields = [
            "store_name", "tagline", "address", "phone", "whatsapp_number", "email",
            "opening_hours", "delivery_charge", "free_delivery_above", "min_order_value",
            "cod_enabled", "online_payment_enabled", "cod_max_amount",
            "loyalty_enabled", "loyalty_points_per_100", "coupons_enabled",
            "whatsapp_notifications_enabled", "low_stock_alerts_enabled",
            "low_stock_threshold", "invoice_prefix", "gstin",
            "upi_id", "upi_payee_name",
        ]
        widgets = {"address": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                continue
            field.widget.attrs.setdefault("class", "form-input")

    def clean_whatsapp_number(self):
        number = self.cleaned_data["whatsapp_number"]
        digits = "".join(ch for ch in number if ch.isdigit())
        if len(digits) < 10:
            raise forms.ValidationError("Enter the number with country code, e.g. 919876543210.")
        return digits
