from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordChangeView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST

from orders.models import Notification

from .forms import AddressForm, ProfileForm, RegistrationForm, StoreLoginForm
from .models import Address, CustomerProfile


def register(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        CustomerProfile.objects.get_or_create(user=user, defaults={"phone": user.phone})
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, f"Welcome to MATHA STORES, {user.first_name or user.username}!")
        return redirect(request.GET.get("next") or reverse("core:home"))
    return render(request, "accounts/register.html", {"form": form})


class StoreLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = StoreLoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        messages.success(self.request, "Signed in successfully.")
        return super().form_valid(form)


class StoreLogoutView(LogoutView):
    next_page = reverse_lazy("core:home")

    def post(self, request, *args, **kwargs):
        messages.info(request, "You have been signed out.")
        return super().post(request, *args, **kwargs)


class StorePasswordResetView(PasswordResetView):
    template_name = "accounts/password_reset.html"
    email_template_name = "accounts/emails/password_reset_email.txt"
    subject_template_name = "accounts/emails/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password_reset_done")


class StorePasswordResetDoneView(PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class StorePasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("accounts:password_reset_complete")


class StorePasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"


class StorePasswordChangeView(PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("accounts:profile")

    def form_valid(self, form):
        messages.success(self.request, "Password updated.")
        return super().form_valid(form)


@login_required
def profile(request):
    profile_obj, _ = CustomerProfile.objects.get_or_create(
        user=request.user, defaults={"phone": request.user.phone}
    )
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        profile_obj.phone = request.user.phone
        profile_obj.save(update_fields=["phone"])
        messages.success(request, "Profile updated.")
        return redirect("accounts:profile")

    orders = request.user.orders.prefetch_related("items").all()[:5]
    return render(
        request,
        "accounts/profile.html",
        {
            "form": form,
            "profile": profile_obj,
            "recent_orders": orders,
            "addresses": request.user.addresses.all(),
        },
    )


@login_required
def address_list(request):
    return render(
        request,
        "accounts/addresses.html",
        {"addresses": request.user.addresses.all(), "form": AddressForm()},
    )


@login_required
def address_create(request):
    next_url = request.GET.get("next") or request.POST.get("next") or reverse("accounts:addresses")
    form = AddressForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        address = form.save(commit=False)
        address.user = request.user
        if not request.user.addresses.exists():
            address.is_default = True
        address.save()
        messages.success(request, "Address saved.")
        return redirect(next_url)
    return render(
        request,
        "accounts/address_form.html",
        {"form": form, "title": "Add a delivery address", "next": next_url},
    )


@login_required
def address_edit(request, pk):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    form = AddressForm(request.POST or None, instance=address)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Address updated.")
        return redirect("accounts:addresses")
    return render(
        request,
        "accounts/address_form.html",
        {"form": form, "title": "Edit address", "address": address},
    )


@login_required
@require_POST
def address_delete(request, pk):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    address.delete()
    messages.success(request, "Address removed.")
    return redirect("accounts:addresses")


@login_required
@require_POST
def address_default(request, pk):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    address.is_default = True
    address.save()
    messages.success(request, "Default delivery address updated.")
    return redirect("accounts:addresses")


@login_required
def notifications(request):
    items = request.user.notifications.all()[:60]
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return render(request, "accounts/notifications.html", {"notifications": items})
