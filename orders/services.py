"""Order placement – all money and stock checks happen here, on the server."""
from decimal import Decimal

from django.db import transaction

from core.models import SiteSettings
from products.models import Product

from .models import InsufficientStock, Order, OrderItem


class CheckoutError(Exception):
    pass


def place_order(cart, data, user=None):
    """
    Creates an Order from the cart using current database prices,
    re-validates stock, and deducts stock exactly once.
    `data` is CheckoutForm.cleaned_data.
    """
    items = list(cart)
    if not items:
        raise CheckoutError("Your cart is empty.")

    with transaction.atomic():
        ids = [i.product.pk for i in items]
        # Lock the product rows while we check stock (row locks on PostgreSQL;
        # SQLite serialises writes, and the conditional UPDATE in deduct_stock is the final guard).
        products = {p.pk: p for p in Product.objects.select_for_update().visible().filter(pk__in=ids)}

        subtotal = Decimal("0.00")
        lines = []
        for item in items:
            product = products.get(item.product.pk)
            if product is None:
                raise CheckoutError(f"{item.product.name} is no longer available. Please remove it from your cart.")
            if product.stock < item.quantity:
                if product.stock == 0:
                    raise CheckoutError(f"{product.name} is out of stock. Please remove it from your cart.")
                raise CheckoutError(f"Only {product.stock} of {product.name} left. Please reduce the quantity.")
            line_total = product.price * item.quantity
            subtotal += line_total
            lines.append((product, item.quantity))

        is_delivery = data["delivery_method"] == Order.DeliveryMethod.DELIVERY
        delivery_fee = SiteSettings.load().delivery_fee if is_delivery else Decimal("0.00")

        order = Order.objects.create(
            user=user if user and user.is_authenticated else None,
            full_name=data["full_name"],
            phone=data["phone"],
            email=data.get("email", ""),
            delivery_method=data["delivery_method"],
            delivery_address=data.get("delivery_address", "") if is_delivery else "",
            city=data.get("city", "") if is_delivery else "",
            delivery_instructions=data.get("delivery_instructions", ""),
            payment_method=data["payment_method"],
            subtotal=subtotal.quantize(Decimal("0.01")),
            delivery_fee=delivery_fee,
            total=(subtotal + delivery_fee).quantize(Decimal("0.01")),
        )
        OrderItem.objects.bulk_create([
            OrderItem(order=order, product=p, product_name=p.name, unit_price=p.price, quantity=q)
            for p, q in lines
        ])
        try:
            order.deduct_stock()
        except InsufficientStock as exc:
            # Rolls back the whole order.
            raise CheckoutError(str(exc) + " Please review your cart.")

    cart.clear()
    return order
