from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models

PHONE_VALIDATOR = RegexValidator(
    r"^[0-9+\- ]{7,15}$", "Enter a valid phone number (digits, spaces, + or -)."
)
PINCODE_VALIDATOR = RegexValidator(r"^\d{6}$", "Enter a valid 6-digit PIN code.")


class User(AbstractUser):
    """Custom user carrying the role used for access control."""

    class Role(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        SHOPKEEPER = "shopkeeper", "Shopkeeper"

    email = models.EmailField("email address", unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    phone = models.CharField(max_length=15, blank=True, validators=[PHONE_VALIDATOR])

    REQUIRED_FIELDS = ["email"]

    @property
    def is_shopkeeper(self) -> bool:
        return self.role == self.Role.SHOPKEEPER or self.is_superuser

    @property
    def display_name(self) -> str:
        return self.get_full_name() or self.username

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.SHOPKEEPER
        super().save(*args, **kwargs)


class CustomerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    phone = models.CharField(max_length=15, blank=True, validators=[PHONE_VALIDATOR])
    loyalty_points = models.PositiveIntegerField(default=0)
    newsletter_opt_in = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile - {self.user.display_name}"

    def add_loyalty_points(self, points: int):
        if points <= 0:
            return
        self.loyalty_points = models.F("loyalty_points") + points
        self.save(update_fields=["loyalty_points"])
        self.refresh_from_db(fields=["loyalty_points"])


class Address(models.Model):
    class Label(models.TextChoices):
        HOME = "home", "Home"
        WORK = "work", "Work"
        OTHER = "other", "Other"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    label = models.CharField(max_length=10, choices=Label.choices, default=Label.HOME)
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15, validators=[PHONE_VALIDATOR])
    line1 = models.CharField("House / building, street", max_length=200)
    line2 = models.CharField("Area / landmark", max_length=200, blank=True)
    city = models.CharField(max_length=80, default="Aruvikuzhy")
    district = models.CharField(max_length=80, default="Kottayam")
    state = models.CharField(max_length=80, default="Kerala")
    pincode = models.CharField(max_length=6, validators=[PINCODE_VALIDATOR])
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_default", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"], condition=models.Q(is_default=True),
                name="one_default_address_per_user",
            )
        ]

    def __str__(self):
        return f"{self.full_name}, {self.line1}, {self.city}"

    @property
    def one_line(self) -> str:
        parts = [self.line1, self.line2, self.city, self.district, self.state, self.pincode]
        return ", ".join(p for p in parts if p)

    def save(self, *args, **kwargs):
        # Clear the previous default first so the conditional unique constraint
        # (one default address per user) is never violated mid-write.
        if self.is_default and self.user_id:
            Address.objects.filter(user_id=self.user_id).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)
