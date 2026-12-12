import secrets
import string
from decimal import Decimal

from django.conf import settings
from django.db import models, transaction
from django.db.models import F

from products.models import Product

REF_ALPHABET = "".join(c for c in string.ascii_uppercase + string.digits if c not in "O0I1L")


def generate_reference(prefix, model, field="reference"):
    while True:
        ref = f"{prefix}-" + "".join(secrets.choice(REF_ALPHABET) for _ in range(8))
        if not model.objects.filter(**{field: ref}).exists():
            return ref


class InsufficientStock(Exception):
    pass


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready for Delivery"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentMethod(models.TextChoices):
        ON_DELIVERY = "pay_on_delivery", "Pay on delivery"
        AT_CLINIC = "pay_at_clinic", "Pay at the clinic"
        WHATSAPP = "whatsapp", "Arrange payment via WhatsApp"
        # Future: "paystack" / "hubtel" for MTN MoMo, Telecel Cash and cards –
        # add them only once the gateway is integrated and tested (see orders/payments.py).

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PAID = "paid", "Paid"
        REFUNDED = "refunded", "Refunded"

    class DeliveryMethod(models.TextChoices):
        DELIVERY = "delivery", "Home / office delivery"
        PICKUP = "pickup", "Pick up at the clinic"

    reference = models.CharField(max_length=20, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="orders", help_text="Empty for guest orders.")

    # Customer details
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    delivery_method = models.CharField(max_length=20, choices=DeliveryMethod.choices, default=DeliveryMethod.DELIVERY)
    delivery_address = models.CharField(max_length=255, blank=True)
    city = models.CharField("City / town", max_length=100, blank=True)
    delivery_instructions = models.TextField(blank=True)

    # Money – always Ghana Cedis, always calculated on the server.
    subtotal = models.DecimalField("Subtotal (GH₵)", max_digits=12, decimal_places=2, default=Decimal("0.00"))
    delivery_fee = models.DecimalField("Delivery fee (GH₵)", max_digits=10, decimal_places=2, default=Decimal("0.00"))
    total = models.DecimalField("Total (GH₵)", max_digits=12, decimal_places=2, default=Decimal("0.00"))

    # Payment
    payment_method = models.CharField(max_length=30, choices=PaymentMethod.choices)
    payment_status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    payment_reference = models.CharField(max_length=100, blank=True,
                                         help_text="Gateway / MoMo transaction ID, when one exists.")

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    stock_deducted = models.BooleanField(default=False, editable=False,
                                         help_text="Set automatically. Prevents stock being deducted twice.")
    admin_notes = models.TextField("Private staff notes", blank=True, help_text="Never shown to customers.")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.reference

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = generate_reference("ADH", Order)
        with transaction.atomic():
            previous_status = None
            if self.pk:
                previous_status = Order.objects.filter(pk=self.pk).values_list("status", flat=True).first()
            super().save(*args, **kwargs)
            # Cancelling an order puts its items back into stock (exactly once).
            if self.status == self.Status.CANCELLED and self.stock_deducted:
                self.restore_stock()
            # Re-opening a cancelled order takes the stock again.
            elif (previous_status == self.Status.CANCELLED and self.status != self.Status.CANCELLED
                  and not self.stock_deducted):
                self.deduct_stock()

    # ---- stock handling ----------------------------------------------------
    def deduct_stock(self):
        """
        Removes ordered quantities from stock. Safe against double deduction:
        the stock_deducted flag is checked and set inside one transaction,
        and each UPDATE only succeeds if enough stock is still there.
        """
        with transaction.atomic():
            fresh = Order.objects.select_for_update().get(pk=self.pk)
            if fresh.stock_deducted:
                self.stock_deducted = True
                return
            for item in self.items.exclude(product=None):
                updated = Product.objects.filter(pk=item.product_id, stock__gte=item.quantity).update(
                    stock=F("stock") - item.quantity
                )
                if not updated:
                    raise InsufficientStock(f"Not enough stock for {item.product_name}.")
            Order.objects.filter(pk=self.pk).update(stock_deducted=True)
            self.stock_deducted = True

    def restore_stock(self):
        with transaction.atomic():
            fresh = Order.objects.select_for_update().get(pk=self.pk)
            if not fresh.stock_deducted:
                self.stock_deducted = False
                return
            for item in self.items.exclude(product=None):
                Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)
            Order.objects.filter(pk=self.pk).update(stock_deducted=False)
            self.stock_deducted = False

    def recalculate_totals(self):
        self.subtotal = sum((i.line_total for i in self.items.all()), Decimal("0.00"))
        self.total = self.subtotal + self.delivery_fee

    @property
    def item_count(self):
        return sum(i.quantity for i in self.items.all())

    @property
    def progress_step(self):
        """Position in the normal flow, for the tracking progress bar."""
        flow = [self.Status.PENDING, self.Status.CONFIRMED, self.Status.PROCESSING, self.Status.READY, self.Status.DELIVERED]
        return flow.index(self.status) if self.status in flow else -1


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, null=True, on_delete=models.SET_NULL, related_name="order_items")
    # Copies taken at purchase time, so later price changes don't alter old orders.
    product_name = models.CharField(max_length=200)
    unit_price = models.DecimalField("Unit price (GH₵)", max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.quantity} × {self.product_name}"

    @property
    def line_total(self):
        return (self.unit_price * self.quantity).quantize(Decimal("0.01"))
