from django.conf import settings

from .models import Announcement, SiteSettings


def site_context(request):
    """Makes clinic settings available in every template as {{ site }}."""
    return {
        "site": SiteSettings.load(),
        "announcements": Announcement.current()[:3],
        "CURRENCY_SYMBOL": settings.CURRENCY_SYMBOL,
        "CURRENCY_CODE": settings.CURRENCY_CODE,
    }
