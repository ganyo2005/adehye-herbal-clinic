"""
Session-based shopping cart that works for guests.

Only product IDs and quantities are stored in the session. Prices are ALWAYS
read fresh from the database, so a customer can never change what they pay.
"""
from decimal import Decimal

from django.conf import settings

from products.models import Product


class CartItem:
    def __init__(self, product, quantity):
        self.product = product
        self.quantity = quantity
        self.unit_price = product.price  # Decimal from the database
        self.subtotal = (self.unit_price * quantity).quantize(Decimal("0.01"))


class Cart:
    def __init__(self, request):
        self.session = request.session
        cart = self.session.get(settings.CART_SESSION_ID)
        if not isinstance(cart, dict):
            cart = self.session[settings.CART_SESSION_ID] = {}
        self.cart = cart
        self._items = None

    # ---- changing the cart -------------------------------------------------
    def add(self, product, quantity=1, replace=False):
        """
        Add `quantity` of a product (or set it exactly when replace=True).
        Returns (ok, message). Quantity is capped at the available stock.
        """
        key = str(product.pk)
        if not product.is_active or not product.category.is_active:
            return False, "Sorry, this product is no longer available."
        if not product.in_stock:
            return False, f"Sorry, {product.name} is out of stock."
        current = self.cart.get(key, 0)
        wanted = quantity if replace else current + quantity
        if wanted < 1:
            self.remove(product)
            return True, f"{product.name} removed from your cart."
        if wanted > product.stock:
            self.cart[key] = product.stock
            self.save()
            return False, f"Only {product.stock} of {product.name} available. Your cart has been updated to {product.stock}."
        self.cart[key] = wanted
        self.save()
        return True, f"{product.name} {'updated' if replace else 'added to your cart'}."

    def remove(self, product):
        if self.cart.pop(str(product.pk), None) is not None:
            self.save()

    def clear(self):
        self.session[settings.CART_SESSION_ID] = {}
        self.cart = self.session[settings.CART_SESSION_ID]
        self.save()

    def save(self):
        self._items = None
        self.session.modified = True

    # ---- reading the cart --------------------------------------------------
    def _load(self):
        if self._items is None:
            ids = [int(k) for k in self.cart.keys() if str(k).isdigit()]
            products = Product.objects.visible().select_related("category").in_bulk(ids)
            items = []
            for key, qty in list(self.cart.items()):
                product = products.get(int(key)) if str(key).isdigit() else None
                if product is None:
                    # Product was deleted or hidden by the admin – drop it quietly.
                    self.cart.pop(key, None)
                    self.session.modified = True
                    continue
                items.append(CartItem(product, int(qty)))
            self._items = items
        return self._items

    def __iter__(self):
        return iter(self._load())

    def __len__(self):
        return sum(item.quantity for item in self._load())

    @property
    def is_empty(self):
        return len(self._load()) == 0

    @property
    def subtotal(self):
        return sum((item.subtotal for item in self._load()), Decimal("0.00"))

    def stock_problems(self):
        """List of human-readable problems (out of stock / too many requested)."""
        problems = []
        for item in self._load():
            if item.product.stock == 0:
                problems.append(f"{item.product.name} is now out of stock. Please remove it from your cart.")
            elif item.quantity > item.product.stock:
                problems.append(f"Only {item.product.stock} of {item.product.name} available – please reduce the quantity.")
        return problems
