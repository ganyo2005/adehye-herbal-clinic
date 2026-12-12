import re
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from .images import IMAGE_VALIDATORS


class SiteSettings(models.Model):
    """
    One single row holding every editable piece of clinic information.
    Edit it in Django Admin → Core → Website settings.
    """

    clinic_name = models.CharField(max_length=120, default="Adehye Herbal Clinic")
    tagline = models.CharField(max_length=200, default="Natural care, professionally guided.")
    logo = models.ImageField(upload_to="site/", blank=True, validators=IMAGE_VALIDATORS,
                             help_text="Optional. A square or wide logo (PNG with transparent background works best).")
    hero_image = models.ImageField(upload_to="site/", blank=True, validators=IMAGE_VALIDATORS,
                                   help_text="Optional large botanical photo for the top of the homepage (at least 1600px wide).")
    clinic_description = models.TextField(
        default=(
            "Adehye Herbal Clinic provides carefully prepared herbal skin-care and wellness products, "
            "together with personal consultations with our clinic doctor."
        )
    )
    about_text = models.TextField(
        blank=True,
        help_text="Longer story shown on the About page. Leave blank to use the clinic description.",
    )

    # Contact details – placeholders until the owner supplies real ones.
    phone_number = models.CharField(max_length=30, blank=True, help_text="e.g. +233 24 000 0000")
    whatsapp_number = models.CharField(max_length=30, blank=True,
                                       help_text="International format, e.g. +233240000000. Used by the WhatsApp buttons.")
    email = models.EmailField(blank=True)
    physical_location = models.CharField(max_length=255, blank=True, help_text="Street, area, town / city")
    opening_hours = models.TextField(blank=True, help_text="One line per day group, e.g. 'Mon – Fri: 8:00am – 5:00pm'")
    google_maps_embed_url = models.URLField(
        blank=True, max_length=1000,
        help_text="Google Maps → Share → Embed a map → copy only the URL inside src=\"...\".",
    )

    # Social media
    facebook_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    tiktok_url = models.URLField(blank=True)
    x_url = models.URLField("X (Twitter) URL", blank=True)
    youtube_url = models.URLField(blank=True)

    # Shop settings
    delivery_fee = models.DecimalField(
        "Delivery fee (GH₵)", max_digits=10, decimal_places=2, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Flat delivery charge added to delivery orders. Set 0.00 for free delivery.",
    )
    health_disclaimer = models.TextField(
        default=(
            "Our herbal products are traditional wellness and skin-care products. They are not intended to "
            "diagnose, treat, cure or prevent any disease. Results vary between individuals. Please consult a "
            "qualified healthcare professional before use, especially if you are pregnant, breastfeeding, "
            "taking medication or have a medical condition."
        )
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Website settings"
        verbose_name_plural = "Website settings"

    def __str__(self):
        return "Website settings"

    def save(self, *args, **kwargs):
        self.pk = 1  # always a single row
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        pass  # settings can't be deleted

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def whatsapp_digits(self):
        """Digits only, as required by wa.me links (e.g. 233240000000)."""
        digits = re.sub(r"\D", "", self.whatsapp_number or "")
        if digits.startswith("0") and len(digits) == 10:  # local Ghana format 024xxxxxxx
            digits = "233" + digits[1:]
        return digits

    @property
    def opening_hours_lines(self):
        return [line.strip() for line in (self.opening_hours or "").splitlines() if line.strip()]


class Announcement(models.Model):
    """Short banner messages shown at the top of the website."""

    message = models.CharField(max_length=255)
    link = models.CharField(max_length=255, blank=True, help_text="Optional link, e.g. /products/ or a full URL.")
    is_active = models.BooleanField(default=True)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.message

    @classmethod
    def current(cls):
        today = timezone.localdate()
        return (
            cls.objects.filter(is_active=True)
            .filter(models.Q(starts_on__isnull=True) | models.Q(starts_on__lte=today))
            .filter(models.Q(ends_on__isnull=True) | models.Q(ends_on__gte=today))
        )


class Testimonial(models.Model):
    """Real customer feedback, added by the owner (with the customer's permission)."""

    customer_name = models.CharField(max_length=100)
    location = models.CharField(max_length=100, blank=True)
    message = models.TextField()
    rating = models.PositiveSmallIntegerField(default=5, choices=[(i, f"{i} star{'s' if i > 1 else ''}") for i in range(1, 6)])
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.customer_name} ({self.rating}★)"


class ContactMessage(models.Model):
    """Messages sent from the website's Contact Us form."""

    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    subject = models.CharField(max_length=150)
    message = models.TextField()
    is_handled = models.BooleanField("Handled", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.subject} – {self.name}"
