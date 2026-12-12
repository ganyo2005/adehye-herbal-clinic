"""
Google reCAPTCHA v2 ("I'm not a robot" checkbox).

How it works:
1. The page loads Google's script, which draws the checkbox inside
   <div class="g-recaptcha" data-sitekey="...">.
2. When the visitor ticks it, Google puts a one-time token into a hidden
   form field called "g-recaptcha-response".
3. When the form is posted, the server sends that token plus our SECRET key
   to Google, and Google answers {"success": true} or {"success": false}.

Only step 3 makes it safe: a bot can skip the checkbox, but it cannot
make up a token that Google will accept.
"""
import json
import logging
import urllib.error
import urllib.parse
import urllib.request

from django import forms
from django.conf import settings
from django.utils.html import format_html

logger = logging.getLogger(__name__)

VERIFY_URL = "https://www.google.com/recaptcha/api/siteverify"


def recaptcha_enabled():
    return bool(settings.RECAPTCHA_SITE_KEY and settings.RECAPTCHA_SECRET_KEY)


def verify_token(token, remote_ip=None):
    """Ask Google whether the token is genuine. Returns True or False."""
    if not token:
        return False
    payload = {"secret": settings.RECAPTCHA_SECRET_KEY, "response": token}
    if remote_ip:
        payload["remoteip"] = remote_ip
    data = urllib.parse.urlencode(payload).encode()
    try:
        with urllib.request.urlopen(VERIFY_URL, data=data, timeout=5) as resp:
            result = json.load(resp)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        # Google could not be reached: refuse rather than let possible spam through.
        logger.warning("reCAPTCHA verification failed to reach Google: %s", exc)
        return False
    if not result.get("success"):
        logger.info("reCAPTCHA rejected a token: %s", result.get("error-codes"))
    return bool(result.get("success"))


class ReCaptchaWidget(forms.Widget):
    """Draws the checkbox and reads Google's token back out of the POST data."""

    def render(self, name, value, attrs=None, renderer=None):
        return format_html('<div class="g-recaptcha" data-sitekey="{}"></div>', settings.RECAPTCHA_SITE_KEY)

    def value_from_datadict(self, data, files, name):
        # Google's script always names its hidden field "g-recaptcha-response",
        # whatever our form field is called.
        return data.get("g-recaptcha-response")

    def value_omitted_from_data(self, data, files, name):
        return "g-recaptcha-response" not in data


class ReCaptchaField(forms.Field):
    """Add to any form: `captcha = ReCaptchaField()`. Validation calls Google."""

    widget = ReCaptchaWidget
    default_error_messages = {
        "required": "Please tick the “I'm not a robot” box.",
        "invalid": "We couldn't confirm you're not a robot. Please tick the box again.",
    }

    def __init__(self, **kwargs):
        kwargs.setdefault("label", "")
        super().__init__(**kwargs)

    def validate(self, value):
        super().validate(value)  # raises "required" when the box wasn't ticked
        if not verify_token(value):
            raise forms.ValidationError(self.error_messages["invalid"], code="invalid")
