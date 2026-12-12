from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core.models import SiteSettings
from core.validators import normalize_phone
from products.models import Product

from .cart import Cart
from .forms import CheckoutForm, OrderTrackForm
from .models import Order
from .services import CheckoutError, place_order

RECENT_ORDERS_KEY = "recent_orders"


def _quantity(request, default=1):
    try:
        return max(0, min(int(request.POST.get("quantity", default)), 999))
    except (TypeError, ValueError):
        return default


def _redirect_back(request, fallback="orders:cart"):
    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(nxt)
    return redirect(fallback)


def cart_detail(request):
    cart = Cart(request)
    site = SiteSettings.load()
    return render(request, "orders/cart.html", {
        "cart": cart,
        "problems": cart.stock_problems(),
        "delivery_fee": site.delivery_fee,
        "estimated_total": cart.subtotal + site.delivery_fee,
    })


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product.objects.select_related("category"), pk=product_id)
    ok, msg = Cart(request).add(product, quantity=max(_quantity(request), 1))
    (messages.success if ok else messages.warning)(request, msg)
    return _redirect_back(request)


@require_POST
def cart_update(request, product_id):
    product = get_object_or_404(Product.objects.select_related("category"), pk=product_id)
    cart = Cart(request)
    if not product.is_active or not product.category.is_active:
        cart.remove(product)
        messages.warning(request, f"{product.name} is no longer available and was removed.")
        return redirect("orders:cart")
    ok, msg = cart.add(product, quantity=_quantity(request), replace=True)
    (messages.success if ok else messages.warning)(request, msg)
    return redirect("orders:cart")


@require_POST
def cart_remove(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    Cart(request).remove(product)
    messages.info(request, f"{product.name} removed from your cart.")
    return redirect("orders:cart")


def checkout(request):
    cart = Cart(request)
    if cart.is_empty:
        messages.info(request, "Your cart is empty. Add some products first.")
        return redirect("products:list")

    site = SiteSettings.load()
    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            try:
                order = place_order(cart, form.cleaned_data, request.user)
            except CheckoutError as exc:
                messages.error(request, str(exc))
                return redirect("orders:cart")
            recent = request.session.get(RECENT_ORDERS_KEY, [])
            request.session[RECENT_ORDERS_KEY] = (recent + [order.reference])[-20:]
            return redirect("orders:confirmation", reference=order.reference)
    else:
        initial = {}
        if request.user.is_authenticated:
            profile = getattr(request.user, "profile", None)
            initial = {
                "full_name": request.user.get_full_name(),
                "email": request.user.email,
                "phone": getattr(profile, "phone", ""),
                "delivery_address": getattr(profile, "address", ""),
                "city": getattr(profile, "city", ""),
            }
        form = CheckoutForm(initial=initial)

    return render(request, "orders/checkout.html", {
        "form": form,
        "cart": cart,
        "problems": cart.stock_problems(),
        "delivery_fee": site.delivery_fee,
        "subtotal": cart.subtotal,
        "total_with_delivery": cart.subtotal + site.delivery_fee,
    })


def _can_view_order(request, order):
    if order.reference in request.session.get(RECENT_ORDERS_KEY, []):
        return True
    if request.user.is_authenticated and order.user_id == request.user.id:
        return True
    return order.reference in request.session.get("tracked_orders", [])


def order_confirmation(request, reference):
    order = get_object_or_404(Order.objects.prefetch_related("items"), reference=reference)
    if not _can_view_order(request, order):
        messages.info(request, "Enter your order reference and phone number to view that order.")
        return redirect("orders:track")
    return render(request, "orders/confirmation.html", {"order": order, "just_placed": True})


def order_track(request):
    order = None
    form = OrderTrackForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        candidate = Order.objects.prefetch_related("items").filter(reference=form.cleaned_data["reference"]).first()
        # Both reference AND phone must match – protects customers' privacy.
        if candidate and normalize_phone(candidate.phone) == form.cleaned_data["phone"]:
            order = candidate
            tracked = request.session.get("tracked_orders", [])
            request.session["tracked_orders"] = (tracked + [order.reference])[-20:]
        else:
            form.add_error(None, "We couldn't find an order with that reference and phone number.")
    return render(request, "orders/track.html", {"form": form, "order": order})
