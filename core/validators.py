import re

from django.core.exceptions import ValidationError


def validate_phone(value):
    """Accepts Ghana and international numbers: +233 24 123 4567, 0241234567, etc."""
    if not re.fullmatch(r"\+?[\d\s\-()]{9,20}", value or ""):
        raise ValidationError("Enter a valid phone number, e.g. 024 123 4567 or +233 24 123 4567.")
    digits = re.sub(r"\D", "", value)
    if not 9 <= len(digits) <= 15:
        raise ValidationError("Enter a valid phone number, e.g. 024 123 4567 or +233 24 123 4567.")


def normalize_phone(value):
    """Digits only, local 0XXXXXXXXX converted to 233XXXXXXXXX, for comparing numbers."""
    digits = re.sub(r"\D", "", value or "")
    if digits.startswith("0") and len(digits) == 10:
        digits = "233" + digits[1:]
    return digits
