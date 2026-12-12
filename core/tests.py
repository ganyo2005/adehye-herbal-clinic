from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from .models import ContactMessage, SiteSettings
from .templatetags.currency import format_ghs


class CoreTests(TestCase):
    def test_currency_format(self):
        self.assertEqual(format_ghs(Decimal("50")), "GH₵50.00")
        self.assertEqual(format_ghs(Decimal("1250.5")), "GH₵1,250.50")
        self.assertEqual(format_ghs(None), "GH₵0.00")

    def test_public_pages_load(self):
        for name in ["core:home", "core:about", "core:contact", "core:disclaimer", "products:list",
                     "orders:cart", "orders:track", "appointments:book", "appointments:status",
                     "customers:login", "customers:signup"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_settings_are_editable_and_used(self):
        s = SiteSettings.load()
        s.whatsapp_number = "024 000 1111"
        s.phone_number = "+233 30 000 0000"
        s.save()
        r = self.client.get(reverse("core:contact"))
        self.assertContains(r, "https://wa.me/233240001111")
        self.assertContains(r, "+233 30 000 0000")
        self.assertEqual(SiteSettings.objects.count(), 1)

    CONTACT_DATA = {"name": "Yaw", "phone": "0241234567", "email": "",
                    "subject": "Hello", "message": "Question", "website": ""}

    # Tests never call Google: verify_token is replaced with a fake answer.
    @patch("core.recaptcha.verify_token", return_value=True)
    def test_contact_form_saves_message(self, mock_verify):
        r = self.client.post(reverse("core:contact"), {**self.CONTACT_DATA, "g-recaptcha-response": "good-token"})
        self.assertRedirects(r, reverse("core:contact"))
        self.assertEqual(ContactMessage.objects.count(), 1)
        mock_verify.assert_called_once_with("good-token")

    def test_contact_page_shows_recaptcha(self):
        r = self.client.get(reverse("core:contact"))
        self.assertContains(r, 'class="g-recaptcha"')
        self.assertContains(r, "https://www.google.com/recaptcha/api.js")

    @patch("core.recaptcha.verify_token")
    def test_contact_form_requires_ticked_box(self, mock_verify):
        r = self.client.post(reverse("core:contact"), self.CONTACT_DATA)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Please tick the")
        self.assertEqual(ContactMessage.objects.count(), 0)
        mock_verify.assert_not_called()  # no token, so no need to ask Google

    @patch("core.recaptcha.verify_token", return_value=False)
    def test_contact_form_rejects_bad_token(self, mock_verify):
        r = self.client.post(reverse("core:contact"), {**self.CONTACT_DATA, "g-recaptcha-response": "fake"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "couldn&#x27;t confirm you&#x27;re not a robot")
        self.assertEqual(ContactMessage.objects.count(), 0)

    @override_settings(RECAPTCHA_SITE_KEY="", RECAPTCHA_SECRET_KEY="")
    def test_contact_form_works_without_keys(self):
        self.assertNotContains(self.client.get(reverse("core:contact")), "g-recaptcha")
        r = self.client.post(reverse("core:contact"), self.CONTACT_DATA)
        self.assertRedirects(r, reverse("core:contact"))

    def test_no_foreign_currency_in_templates(self):
        import pathlib
        from django.conf import settings
        for path in pathlib.Path(settings.BASE_DIR, "templates").rglob("*.html"):
            text = path.read_text(encoding="utf-8")
            for bad in ("USD", "$", "£", "€"):
                self.assertNotIn(bad, text, f"{bad} found in {path}")
