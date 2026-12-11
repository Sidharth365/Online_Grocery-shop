from django import forms

from .models import ContactMessage, NewsletterSubscriber


class NewsletterForm(forms.ModelForm):
    class Meta:
        model = NewsletterSubscriber
        fields = ["email"]
        widgets = {
            "email": forms.EmailInput(
                attrs={"placeholder": "Enter your email address", "class": "newsletter-input", "required": True}
            )
        }


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ["name", "email", "phone", "message"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-input", "placeholder": "Your name"}),
            "email": forms.EmailInput(attrs={"class": "form-input", "placeholder": "you@example.com"}),
            "phone": forms.TextInput(attrs={"class": "form-input", "placeholder": "Phone (optional)"}),
            "message": forms.Textarea(attrs={"class": "form-input", "rows": 4, "placeholder": "How can we help?"}),
        }
