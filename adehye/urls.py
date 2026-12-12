from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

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

# Serve uploaded product images while developing.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
