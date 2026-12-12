from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html

from core.templatetags.currency import format_ghs

from .models import LOW_STOCK_LEVEL, Category, Product, ProductImage


def thumb(url, size=60):
    return format_html(
        '<img src="{}" style="width:{}px;height:{}px;object-fit:cover;border-radius:8px;border:1px solid #ddd">',
        url, size, size,
    )


class StockLevelFilter(admin.SimpleListFilter):
    title = "stock level"
    parameter_name = "stock_level"

    def lookups(self, request, model_admin):
        return [("out", "Out of stock"), ("low", f"Low stock (≤ {LOW_STOCK_LEVEL})"), ("in", "In stock")]

    def queryset(self, request, queryset):
        if self.value() == "out":
            return queryset.filter(stock=0)
        if self.value() == "low":
            return queryset.filter(stock__gt=0, stock__lte=LOW_STOCK_LEVEL)
        if self.value() == "in":
            return queryset.filter(stock__gt=0)
        return queryset


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    fields = ("preview", "image", "alt_text", "sort_order")
    readonly_fields = ("preview",)

    @admin.display(description="Preview")
    def preview(self, obj):
        return thumb(obj.image.url) if obj.pk and obj.image else "—"


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "product_count", "is_active", "sort_order")
    list_editable = ("is_active", "sort_order")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_count=Count("products"))

    @admin.display(description="Products", ordering="_count")
    def product_count(self, obj):
        return obj._count


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("image_preview", "name", "category", "price", "price_display", "stock", "stock_status",
                    "is_active", "is_featured", "created_at")
    list_display_links = ("image_preview", "name")
    # Change price, stock and visibility straight from the product list.
    list_editable = ("price", "stock", "is_active", "is_featured")
    list_filter = ("category", "is_active", StockLevelFilter, "is_featured", "created_at")
    search_fields = ("name", "short_description")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("main_image_preview", "created_at", "updated_at")
    date_hierarchy = "created_at"
    list_per_page = 25
    save_on_top = True
    inlines = [ProductImageInline]
    actions = ["make_visible", "make_hidden", "mark_out_of_stock"]
    fieldsets = (
        ("Product", {"fields": ("name", "slug", "category")}),
        ("Photos", {"fields": ("image", "main_image_preview"),
                    "description": "Upload the main photo here. Add more photos in 'Additional images' below."}),
        ("Description", {"fields": ("short_description", "description")}),
        ("Price & stock", {"fields": ("price", "stock")}),
        ("Visibility", {"fields": ("is_active", "is_featured")}),
        ("Record", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )

    @admin.display(description="Photo")
    def image_preview(self, obj):
        return thumb(obj.image.url) if obj.image else "—"

    @admin.display(description="Current photo")
    def main_image_preview(self, obj):
        return thumb(obj.image.url, 180) if obj and obj.image else "No photo uploaded yet."

    @admin.display(description="Price shown", ordering="price")
    def price_display(self, obj):
        return format_ghs(obj.price)

    @admin.display(description="Availability")
    def stock_status(self, obj):
        colour = "#b42318" if not obj.in_stock else ("#b54708" if obj.is_low_stock else "#067647")
        return format_html('<strong style="color:{}">{}</strong>', colour, obj.availability_label)

    @admin.action(description="Show selected products on the website")
    def make_visible(self, request, queryset):
        self.message_user(request, f"{queryset.update(is_active=True)} product(s) are now visible.")

    @admin.action(description="Hide selected products from the website")
    def make_hidden(self, request, queryset):
        self.message_user(request, f"{queryset.update(is_active=False)} product(s) are now hidden.")

    @admin.action(description="Set stock to 0 (out of stock)")
    def mark_out_of_stock(self, request, queryset):
        self.message_user(request, f"{queryset.update(stock=0)} product(s) marked out of stock.")
