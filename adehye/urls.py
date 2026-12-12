from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

admin.site.site_header = "Adehye Herbal Clinic – Management"
admin.site.site_title = "Adehye Herbal Clinic Admin"
admin.site.index_title = "Clinic dashboard"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("products/", include("products.urls")),
    path("cart/", include("orders.urls")),
    path("appointments/", include("appointments.urls")),
    path("account/", include("customers.urls")),
    path("", include("core.urls")),
]

# Serve uploaded product images. cPanel's Python apps don't serve /media/
# themselves; set DJANGO_SERVE_MEDIA=False if your web server does it instead.
if settings.SERVE_MEDIA:
    media_prefix = settings.MEDIA_URL.lstrip("/")
    urlpatterns += [
        re_path(rf"^{media_prefix}(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    ]
