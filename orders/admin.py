from django import forms
from django.contrib import admin, messages
from django.utils.html import format_html

from core.templatetags.currency import format_ghs

from .models import InsufficientStock, Order, OrderItem

STATUS_COLOURS = {
    "pending": "#b54708", "confirmed": "#175cd3", "processing": "#6941c6",
    "ready": "#0e7090", "delivered": "#067647", "cancelled": "#b42318",
}


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    fields = ("product_name", "product", "unit_price_display", "quantity", "line_total_display")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False  # items come from the customer's checkout

    @admin.display(description="Unit price")
    def unit_price_display(self, obj):
        return format_ghs(obj.unit_price)

    @admin.display(description="Line total")
    def line_total_display(self, obj):
        return format_ghs(obj.line_total)


class OrderAdminForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = "__all__"

    def clean(self):
        data = super().clean()
        inst = self.instance
        # Re-opening a cancelled order needs the stock to still be available.
        if inst.pk and not inst.stock_deducted and data.get("status") != Order.Status.CANCELLED:
            for item in inst.items.exclude(product=None).select_related("product"):
                if item.product.stock < item.quantity:
                    raise forms.ValidationError(
                        f"Cannot re-open this order: only {item.product.stock} of {item.product_name} in stock."
                    )
        return data


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    form = OrderAdminForm
    list_display = ("reference", "full_name", "phone", "total_display", "payment_method", "payment_status",
                    "status_badge", "status", "created_at")
    list_display_links = ("reference", "full_name")
    list_editable = ("status", "payment_status")
    list_filter = ("status", "payment_status", "payment_method", "delivery_method", "created_at")
    search_fields = ("reference", "full_name", "phone", "email")
    date_hierarchy = "created_at"
    inlines = [OrderItemInline]
    readonly_fields = ("reference", "user", "subtotal_display", "delivery_fee_display", "total_display",
                       "stock_deducted", "created_at", "updated_at")
    fieldsets = (
        ("Order", {"fields": ("reference", "status", "created_at", "updated_at", "stock_deducted")}),
        ("Customer", {"fields": ("user", "full_name", "phone", "email")}),
        ("Delivery", {"fields": ("delivery_method", "delivery_address", "city", "delivery_instructions")}),
        ("Payment (GH₵)", {"fields": ("payment_method", "payment_status", "payment_reference",
                                      "subtotal_display", "delivery_fee_display", "total_display")}),
        ("Private staff notes", {"fields": ("admin_notes",)}),
    )
    actions = ["mark_confirmed", "mark_processing", "mark_ready", "mark_delivered", "mark_paid", "mark_cancelled"]

    @admin.display(description="Status")
    def status_badge(self, obj):
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:10px;font-size:11px">{}</span>',
            STATUS_COLOURS.get(obj.status, "#555"), obj.get_status_display(),
        )

    @admin.display(description="Subtotal")
    def subtotal_display(self, obj):
        return format_ghs(obj.subtotal)

    @admin.display(description="Delivery fee")
    def delivery_fee_display(self, obj):
        return format_ghs(obj.delivery_fee)

    @admin.display(description="Total", ordering="total")
    def total_display(self, obj):
        return format_ghs(obj.total)

    def save_model(self, request, obj, form, change):
        try:
            super().save_model(request, obj, form, change)
        except InsufficientStock as exc:
            # The whole save was rolled back, so the order keeps its old status.
            self.message_user(request, f"{obj.reference} was not changed: {exc}", level=messages.ERROR)

    def _set_status(self, request, queryset, status):
        changed, failed = 0, []
        for order in queryset:
            order.status = status
            try:
                order.save()  # save() handles stock restore / re-deduction
                changed += 1
            except InsufficientStock as exc:
                failed.append(f"{order.reference}: {exc}")
        self.message_user(request, f"{changed} order(s) updated.")
        for f in failed:
            self.message_user(request, f, level=messages.ERROR)

    @admin.action(description="Mark as Confirmed")
    def mark_confirmed(self, request, queryset):
        self._set_status(request, queryset, Order.Status.CONFIRMED)

    @admin.action(description="Mark as Processing")
    def mark_processing(self, request, queryset):
        self._set_status(request, queryset, Order.Status.PROCESSING)

    @admin.action(description="Mark as Ready for Delivery")
    def mark_ready(self, request, queryset):
        self._set_status(request, queryset, Order.Status.READY)

    @admin.action(description="Mark as Delivered")
    def mark_delivered(self, request, queryset):
        self._set_status(request, queryset, Order.Status.DELIVERED)

    @admin.action(description="Mark as Cancelled (returns items to stock)")
    def mark_cancelled(self, request, queryset):
        self._set_status(request, queryset, Order.Status.CANCELLED)

    @admin.action(description="Mark payment as Paid")
    def mark_paid(self, request, queryset):
        self.message_user(request, f"{queryset.update(payment_status=Order.PaymentStatus.PAID)} order(s) marked paid.")
