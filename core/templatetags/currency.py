"""
Money display helpers. Usage in templates:

    {% load currency %}
    {{ product.price|ghs }}      →  GH₵1,250.00
"""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from urllib.parse import quote

from django import template
from django.conf import settings

register = template.Library()


def format_ghs(value):
    try:
        amount = Decimal(str(value if value is not None else 0))
    except (InvalidOperation, ValueError):
        return value
    amount = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if amount < 0 else ""
    return f"{sign}{settings.CURRENCY_SYMBOL}{abs(amount):,.2f}"


@register.filter
def ghs(value):
    return format_ghs(value)


@register.filter
def urlencode_text(value):
    return quote(str(value or ""))
