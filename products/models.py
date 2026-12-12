from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from core.images import IMAGE_VALIDATORS, optimize_image

LOW_STOCK_LEVEL = 5


def unique_slug(instance, value, slug_field="slug"):
    """Builds a URL-friendly slug that no other row is using."""
    base = slugify(value)[:200] or "item"
    slug, n = base, 2
    model = instance.__class__
    while model.objects.filter(**{slug_field: slug}).exclude(pk=instance.pk).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True,
                            help_text="Filled in automatically from the name if left blank.")
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, help_text="Untick to hide this category and its products from the website.")
    sort_order = models.PositiveIntegerField(default=0, help_text="Lower numbers are shown first.")

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("products:list") + f"?category={self.slug}"


class ProductQuerySet(models.QuerySet):
    def visible(self):
        """Products customers are allowed to see on the website."""
        return self.filter(is_active=True, category__is_active=True)


class Product(models.Model):
    name = models.CharField("Product name", max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True,
                            help_text="Web address of the product. Filled in automatically if left blank.")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    image = models.ImageField("Main product image", upload_to="products/%Y/%m/", validators=IMAGE_VALIDATORS,
                              help_text="JPG, PNG or WEBP, up to 5 MB. Square photos look best.")
    short_description = models.CharField(max_length=255, help_text="One or two sentences shown on product cards.")
    description = models.TextField("Full description",
                                   help_text="Ingredients, how to use, size, and precautions. Avoid claims that the product cures diseases.")
    price = models.DecimalField("Price (GH₵)", max_digits=10, decimal_places=2,
                                validators=[MinValueValidator(Decimal("0.01"))])
    stock = models.PositiveIntegerField("Stock quantity", default=0)
    is_active = models.BooleanField("Show on website", default=True,
                                    help_text="Untick to hide this product from customers without deleting it.")
    is_featured = models.BooleanField("Featured on homepage", default=False)
    created_at = models.DateTimeField("Date added", auto_now_add=True)
    updated_at = models.DateTimeField("Date updated", auto_now=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["is_active", "-created_at"])]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name)
        if self.image and not getattr(self.image, "_committed", True):
            optimize_image(self.image)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("products:detail", args=[self.slug])

    @property
    def in_stock(self):
        return self.stock > 0

    @property
    def is_low_stock(self):
        return 0 < self.stock <= LOW_STOCK_LEVEL

    @property
    def availability_label(self):
        if not self.in_stock:
            return "Out of stock"
        if self.is_low_stock:
            return f"Only {self.stock} left"
        return "In stock"


class ProductImage(models.Model):
    """Optional extra photos for a product (shown on its details page)."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/extra/%Y/%m/", validators=IMAGE_VALIDATORS)
    alt_text = models.CharField("Short description of photo", max_length=150, blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Additional image"
        verbose_name_plural = "Additional images"

    def __str__(self):
        return f"Image for {self.product}"

    def save(self, *args, **kwargs):
        if self.image and not getattr(self.image, "_committed", True):
            optimize_image(self.image)
        super().save(*args, **kwargs)
