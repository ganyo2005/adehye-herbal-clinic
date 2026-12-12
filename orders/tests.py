from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import SiteSettings
from products.models import Product
from products.tests import TEMP_MEDIA, make_product

from .models import Order

CHECKOUT_DATA = {
    "full_name": "Ama Mensah", "phone": "024 123 4567", "email": "",
    "delivery_method": "delivery", "delivery_address": "12 Palm St", "city": "Accra",
    "delivery_instructions": "", "payment_method": "pay_on_delivery",
}


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class CartAndCheckoutTests(TestCase):
    def setUp(self):
        self.cream = make_product(name="Cream", price=Decimal("50.00"), stock=10)
        self.oil = make_product(name="Oil", price=Decimal("120.50"), stock=3)
        site = SiteSettings.load()
        site.delivery_fee = Decimal("15.00")
        site.save()

    def add(self, product, qty=1):
        return self.client.post(reverse("orders:cart_add", args=[product.pk]), {"quantity": qty})

    def test_zero_stock_product_cannot_be_added(self):
        empty = make_product(name="Gone", stock=0)
        self.add(empty)
        self.assertNotIn(str(empty.pk), self.client.session.get("cart", {}))

    def test_cannot_add_more_than_stock(self):
        self.add(self.oil, 10)
        self.assertEqual(self.client.session["cart"][str(self.oil.pk)], 3)

    def test_cart_update_and_remove(self):
        self.add(self.cream, 2)
        self.client.post(reverse("orders:cart_update", args=[self.cream.pk]), {"quantity": 5})
        self.assertEqual(self.client.session["cart"][str(self.cream.pk)], 5)
        self.client.post(reverse("orders:cart_remove", args=[self.cream.pk]))
        self.assertNotIn(str(self.cream.pk), self.client.session["cart"])

    def test_order_totals_are_calculated_on_server_in_cedis(self):
        self.add(self.cream, 2)   # 100.00
        self.add(self.oil, 1)     # 120.50
        # A tampered price in the POST must be ignored.
        r = self.client.post(reverse("orders:checkout"), {**CHECKOUT_DATA, "total": "1.00", "price": "0.01"})
        order = Order.objects.get()
        self.assertRedirects(r, reverse("orders:confirmation", args=[order.reference]))
        self.assertEqual(order.subtotal, Decimal("220.50"))
        self.assertEqual(order.delivery_fee, Decimal("15.00"))
        self.assertEqual(order.total, Decimal("235.50"))
        page = self.client.get(reverse("orders:confirmation", args=[order.reference]))
        self.assertContains(page, "GH₵235.50")
        self.assertContains(page, order.reference)
        self.assertEqual(self.client.session["cart"], {})

    def test_pickup_has_no_delivery_fee(self):
        self.add(self.cream, 1)
        self.client.post(reverse("orders:checkout"), {**CHECKOUT_DATA, "delivery_method": "pickup",
                                                      "payment_method": "pay_at_clinic", "delivery_address": "", "city": ""})
        order = Order.objects.get()
        self.assertEqual(order.total, Decimal("50.00"))

    def test_stock_deducted_once_and_restored_on_cancel(self):
        self.add(self.cream, 4)
        self.client.post(reverse("orders:checkout"), CHECKOUT_DATA)
        order = Order.objects.get()
        self.cream.refresh_from_db()
        self.assertEqual(self.cream.stock, 6)
        self.assertTrue(order.stock_deducted)

        # Calling deduct again, or saving with other statuses, must not deduct twice.
        order.deduct_stock()
        order.status = Order.Status.CONFIRMED
        order.save()
        order.status = Order.Status.DELIVERED
        order.save()
        self.cream.refresh_from_db()
        self.assertEqual(self.cream.stock, 6)

        order.status = Order.Status.CANCELLED
        order.save()
        order.save()  # saving a cancelled order again must not restore twice
        self.cream.refresh_from_db()
        self.assertEqual(self.cream.stock, 10)

        order.status = Order.Status.PENDING  # re-opened
        order.save()
        self.cream.refresh_from_db()
        self.assertEqual(self.cream.stock, 6)

    def test_checkout_rechecks_stock(self):
        self.add(self.oil, 3)
        Product.objects.filter(pk=self.oil.pk).update(stock=1)  # someone else bought it meanwhile
        r = self.client.post(reverse("orders:checkout"), CHECKOUT_DATA)
        self.assertRedirects(r, reverse("orders:cart"))
        self.assertFalse(Order.objects.exists())
        self.oil.refresh_from_db()
        self.assertEqual(self.oil.stock, 1)

    def test_hidden_product_cannot_be_ordered(self):
        self.add(self.cream, 1)
        Product.objects.filter(pk=self.cream.pk).update(is_active=False)
        r = self.client.post(reverse("orders:checkout"), CHECKOUT_DATA)
        self.assertFalse(Order.objects.exists())

    def test_delivery_requires_address(self):
        self.add(self.cream, 1)
        r = self.client.post(reverse("orders:checkout"), {**CHECKOUT_DATA, "delivery_address": "", "city": ""})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Order.objects.exists())

    def test_other_people_cannot_view_order(self):
        self.add(self.cream, 1)
        self.client.post(reverse("orders:checkout"), CHECKOUT_DATA)
        order = Order.objects.get()
        stranger = self.client_class()
        r = stranger.get(reverse("orders:confirmation", args=[order.reference]))
        self.assertRedirects(r, reverse("orders:track"))
        # Wrong phone number → not shown
        r = stranger.post(reverse("orders:track"), {"reference": order.reference, "phone": "0200000000"})
        self.assertNotContains(r, "12 Palm St")
        # Correct phone (different formatting) → shown
        r = stranger.post(reverse("orders:track"), {"reference": order.reference.lower(), "phone": "+233241234567"})
        self.assertContains(r, "12 Palm St")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class OrderAdminTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("owner", "o@example.com", "pass12345!"))
        self.product = make_product(stock=5)
        self.order = Order.objects.create(full_name="Kofi", phone="0241111111", payment_method="pay_at_clinic",
                                          delivery_method="pickup", subtotal=Decimal("50"), total=Decimal("50"))
        self.order.items.create(product=self.product, product_name="Test Cream", unit_price=Decimal("50"), quantity=2)
        self.order.deduct_stock()

    def test_admin_can_update_status_and_payment(self):
        r = self.client.get(reverse("admin:orders_order_change", args=[self.order.pk]))
        self.assertContains(r, "Kofi")
        self.client.post(reverse("admin:orders_order_changelist"), {
            "action": "mark_cancelled", "_selected_action": [self.order.pk]})
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)
        self.client.post(reverse("admin:orders_order_changelist"), {
            "action": "mark_paid", "_selected_action": [self.order.pk]})
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CANCELLED)
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)

    def test_admin_search_by_reference(self):
        r = self.client.get(reverse("admin:orders_order_changelist"), {"q": self.order.reference})
        self.assertContains(r, self.order.reference)
