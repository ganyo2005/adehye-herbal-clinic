from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class CustomerAccountTests(TestCase):
    def test_signup_login_with_email_and_dashboard(self):
        r = self.client.post(reverse("customers:signup"), {
            "first_name": "Akua", "last_name": "Boateng", "username": "akua", "email": "akua@example.com",
            "phone": "0244444444", "password1": "Herbal-Pass-2026", "password2": "Herbal-Pass-2026",
        })
        self.assertRedirects(r, reverse("customers:dashboard"))
        user = get_user_model().objects.get(username="akua")
        self.assertEqual(user.profile.phone, "0244444444")
        self.client.post(reverse("customers:logout"))
        r = self.client.post(reverse("customers:login"), {"username": "akua@example.com", "password": "Herbal-Pass-2026"})
        self.assertRedirects(r, reverse("customers:dashboard"))
        self.assertContains(self.client.get(reverse("customers:dashboard")), "Akua")

    def test_dashboard_requires_login(self):
        r = self.client.get(reverse("customers:dashboard"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("customers:login"), r.url)

    def test_user_cannot_see_another_users_order(self):
        from decimal import Decimal
        from orders.models import Order
        User = get_user_model()
        owner = User.objects.create_user("owner", password="x-Pass-12345")
        other = User.objects.create_user("other", password="x-Pass-12345")
        order = Order.objects.create(user=owner, full_name="Owner", phone="0241", payment_method="pay_at_clinic",
                                     total=Decimal("10"))
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("customers:order_detail", args=[order.reference])).status_code, 404)
