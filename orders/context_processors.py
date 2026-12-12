from django.conf import settings


def cart_context(request):
    """Number of items in the cart, for the navbar badge (no DB query)."""
    cart = request.session.get(settings.CART_SESSION_ID, {}) if hasattr(request, "session") else {}
    try:
        count = sum(int(q) for q in cart.values())
    except (AttributeError, ValueError, TypeError):
        count = 0
    return {"cart_count": count}
