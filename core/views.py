from django.contrib import messages
from django.shortcuts import redirect, render

from products.models import Category, Product

from .forms import ContactForm
from .models import Testimonial


def home(request):
    available = Product.objects.visible().select_related("category")
    featured = available.filter(is_featured=True)[:8]
    if not featured:
        featured = available[:8]  # fall back to the newest products
    context = {
        "featured_products": featured,
        "categories": Category.objects.filter(is_active=True, products__is_active=True).distinct()[:6],
        "testimonials": Testimonial.objects.filter(is_published=True)[:6],
    }
    return render(request, "core/home.html", context)


def about(request):
    return render(request, "core/about.html")


def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Thank you! Your message has been sent. The clinic will get back to you soon.")
            return redirect("core:contact")
    else:
        form = ContactForm()
    return render(request, "core/contact.html", {"form": form})


def disclaimer(request):
    return render(request, "core/disclaimer.html")
