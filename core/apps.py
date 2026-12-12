from django.apps import AppConfig
from django.conf import settings
from django.core import checks


class CoreConfig(AppConfig):
    name = 'core'

    def ready(self):
        checks.register(check_recaptcha_keys, checks.Tags.security, deploy=False)


def check_recaptcha_keys(app_configs, **kwargs):
    """Warn (in `manage.py check` / runserver) if the live site has no reCAPTCHA."""
    if not settings.DEBUG and not (settings.RECAPTCHA_SITE_KEY and settings.RECAPTCHA_SECRET_KEY):
        return [checks.Warning(
            "reCAPTCHA keys are not set, so the contact form has no 'I'm not a robot' check.",
            hint="Set RECAPTCHA_SITE_KEY and RECAPTCHA_SECRET_KEY in the environment.",
            id="core.W001",
        )]
    return []
