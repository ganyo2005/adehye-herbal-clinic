from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import Category, Product

import tempfile

TEMP_MEDIA = tempfile.mkdtemp()


def image_file(name="p.jpg", size=(50, 50)):
    buf = BytesIO()
    Image.new("RGB", size, "green").save(buf, format="JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


def make_product(**kw):
    cat = kw.pop("category", None) or Category.objects.get_or_create(name="Creams")[0]
    defaults = dict(name="Test Cream", category=cat, short_description="Short", description="Long",
                    price=Decimal("50.00"), stock=10, image=image_file())
    defaults.update(kw)
    return Product.objects.create(**defaults)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class ProductVisibilityTests(TestCase):
    def test_new_product_appears_on_products_page(self):
        product = make_product(name="Shea Butter Cream")
        response = self.client.get(reverse("products:list"))
        self.assertContains(response, "Shea Butter Cream")
        self.assertContains(response, "GH₵50.00")

    def test_price_change_shows_on_detail_page(self):
        product = make_product()
        product.price = Decimal("120.00")
        product.save()
        response = self.client.get(product.get_absolute_url())
        self.assertContains(response, "GH₵120.00")
        self.assertNotContains(response, "GH₵50.00")

    def test_inactive_products_are_hidden(self):
        product = make_product(name="Hidden Balm", is_active=False)
        self.assertNotContains(self.client.get(reverse("products:list")), "Hidden Balm")
        self.assertEqual(self.client.get(product.get_absolute_url()).status_code, 404)

    def test_products_in_hidden_category_are_hidden(self):
        cat = Category.objects.create(name="Old range", is_active=False)
        make_product(name="Old Soap", category=cat)
        self.assertNotContains(self.client.get(reverse("products:list")), "Old Soap")

    def test_out_of_stock_product_shows_label_and_no_add_button(self):
        product = make_product(stock=0)
        response = self.client.get(product.get_absolute_url())
        self.assertContains(response, "Out of stock")
        self.assertNotContains(response, reverse("orders:cart_add", args=[product.pk]))

    def test_search_and_category_filter(self):
        soaps = Category.objects.create(name="Soaps")
        make_product(name="Black Soap", category=soaps)
        make_product(name="Neem Cream")
        r = self.client.get(reverse("products:list"), {"q": "soap"})
        self.assertContains(r, "Black Soap")
        self.assertNotContains(r, "Neem Cream")
        r = self.client.get(reverse("products:list"), {"category": soaps.slug})
        self.assertContains(r, "Black Soap")
        self.assertNotContains(r, "Neem Cream")

    def test_slug_is_unique(self):
        a = make_product(name="Same Name")
        b = make_product(name="Same Name")
        self.assertNotEqual(a.slug, b.slug)

    def test_homepage_uses_database_products(self):
        make_product(name="Featured Oil", is_featured=True)
        self.assertContains(self.client.get(reverse("core:home")), "Featured Oil")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class ProductAdminTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser("owner", "owner@example.com", "pass12345!")
        self.client.force_login(self.admin)
        self.category = Category.objects.create(name="Creams")

    def test_admin_can_add_product_and_it_appears_on_site(self):
        response = self.client.post(reverse("admin:products_product_add"), {
            "name": "New Arrival Cream", "slug": "", "category": self.category.pk,
            "image": image_file(), "short_description": "Fresh stock", "description": "Details",
            "price": "75.50", "stock": "12", "is_active": "on",
            "images-TOTAL_FORMS": "0", "images-INITIAL_FORMS": "0",
            "images-MIN_NUM_FORMS": "0", "images-MAX_NUM_FORMS": "1000",
        })
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["adminform"].form.errors)
        self.assertContains(self.client.get(reverse("products:list")), "New Arrival Cream")
        self.assertContains(self.client.get(reverse("products:list")), "GH₵75.50")

    def test_admin_rejects_non_image_upload(self):
        bad = SimpleUploadedFile("evil.jpg", b"not really an image", content_type="image/jpeg")
        response = self.client.post(reverse("admin:products_product_add"), {
            "name": "Bad", "category": self.category.pk, "image": bad, "short_description": "x",
            "description": "x", "price": "10", "stock": "1",
            "images-TOTAL_FORMS": "0", "images-INITIAL_FORMS": "0",
            "images-MIN_NUM_FORMS": "0", "images-MAX_NUM_FORMS": "1000",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Product.objects.filter(name="Bad").exists())

    def test_admin_pages_load(self):
        make_product()
        for name in ["admin:products_product_changelist", "admin:orders_order_changelist",
                     "admin:appointments_appointment_changelist", "admin:core_contactmessage_changelist",
                     "admin:appointments_weeklyavailability_changelist", "admin:products_category_changelist"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        # Website settings redirects straight to the single settings form
        r = self.client.get(reverse("admin:core_sitesettings_changelist"), follow=True)
        self.assertEqual(r.status_code, 200)

    def test_large_image_is_resized(self):
        p = make_product(image=image_file(size=(3000, 2000)))
        p.refresh_from_db()
        with Image.open(p.image.path) as img:
            self.assertLessEqual(max(img.size), 1400)
