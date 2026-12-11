from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import Address, CustomerProfile

User = get_user_model()

INPUT = "form-input"


class RegistrationForm(UserCreationForm):
    first_name = forms.CharField(max_length=60, widget=forms.TextInput(attrs={"placeholder": "Anand"}))
    last_name = forms.CharField(max_length=60, required=False, widget=forms.TextInput(attrs={"placeholder": "Mathew"}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={"placeholder": "you@example.com"}))
    phone = forms.CharField(max_length=15, widget=forms.TextInput(attrs={"placeholder": "98765 43210"}))

    class Meta:
        model = User
        fields = ["first_name", "last_name", "username", "email", "phone", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", INPUT)
        self.fields["username"].widget.attrs["placeholder"] = "Choose a username"
        self.fields["username"].help_text = "Letters, digits and @/./+/-/_ only."
        self.fields["password1"].widget.attrs["placeholder"] = "At least 8 characters"
        self.fields["password2"].widget.attrs["placeholder"] = "Repeat your password"

    def clean_email(self):
        email = self.cleaned_data["email"].lower().strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = "".join(ch for ch in phone if ch.isdigit())
        if len(digits) < 10:
            raise forms.ValidationError("Enter a valid 10-digit mobile number.")
        return phone

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.phone = self.cleaned_data["phone"]
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        if commit:
            user.save()
            CustomerProfile.objects.get_or_create(user=user, defaults={"phone": user.phone})
        return user


class StoreLoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Email or username",
        widget=forms.TextInput(attrs={"placeholder": "you@example.com", "autocomplete": "username"}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"placeholder": "Your password", "autocomplete": "current-password"})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", INPUT)


class ProfileForm(forms.ModelForm):
    first_name = forms.CharField(max_length=60)
    last_name = forms.CharField(max_length=60, required=False)
    email = forms.EmailField()
    phone = forms.CharField(max_length=15, required=False)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", INPUT)

    def clean_email(self):
        email = self.cleaned_data["email"].lower().strip()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("That email is already in use.")
        return email

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            CustomerProfile.objects.get_or_create(user=user)
        return user


class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = [
            "label", "full_name", "phone", "line1", "line2",
            "city", "district", "state", "pincode", "is_default",
        ]
        widgets = {
            "line1": forms.TextInput(attrs={"placeholder": "House name, street"}),
            "line2": forms.TextInput(attrs={"placeholder": "Near Aruvikuzhy Waterfalls"}),
            "city": forms.TextInput(attrs={"placeholder": "Aruvikuzhy"}),
            "district": forms.TextInput(attrs={"placeholder": "Kottayam"}),
            "state": forms.TextInput(attrs={"placeholder": "Kerala"}),
            "pincode": forms.TextInput(attrs={"placeholder": "686574", "inputmode": "numeric", "maxlength": "6"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name in {"label", "is_default"}:
                continue
            field.widget.attrs.setdefault("class", INPUT)

    def clean_pincode(self):
        pincode = self.cleaned_data["pincode"].strip()
        if not pincode.isdigit() or len(pincode) != 6:
            raise forms.ValidationError("PIN code must be exactly 6 digits.")
        return pincode
