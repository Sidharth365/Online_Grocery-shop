from django import forms


class CouponForm(forms.Form):
    code = forms.CharField(
        max_length=30,
        widget=forms.TextInput(
            attrs={"placeholder": "Coupon code", "class": "coupon-input", "autocomplete": "off"}
        ),
    )

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()
