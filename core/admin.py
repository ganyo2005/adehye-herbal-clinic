from django.contrib import admin
from django.utils.html import format_html

from .models import Announcement, ContactMessage, SiteSettings, Testimonial


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        ("Clinic identity", {"fields": ("clinic_name", "tagline", "logo", "logo_preview", "hero_image",
                                         "clinic_description", "about_text")}),
        ("Contact details", {"fields": ("phone_number", "whatsapp_number", "email", "physical_location",
                                         "opening_hours", "google_maps_embed_url")}),
        ("Social media", {"fields": ("facebook_url", "instagram_url", "tiktok_url", "x_url", "youtube_url"),
                          "classes": ("collapse",)}),
        ("Shop", {"fields": ("delivery_fee", "health_disclaimer")}),
    )
    readonly_fields = ("logo_preview",)

    @admin.display(description="Current logo")
    def logo_preview(self, obj):
        if obj and obj.logo:
            return format_html('<img src="{}" style="max-height:80px;border-radius:6px">', obj.logo.url)
        return "No logo uploaded yet."

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        # Jump straight to the single settings form.
        from django.shortcuts import redirect
        obj = SiteSettings.load()
        return redirect("admin:core_sitesettings_change", obj.pk)


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("message", "is_active", "starts_on", "ends_on", "created_at")
    list_editable = ("is_active",)
    list_filter = ("is_active",)


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ("customer_name", "location", "rating", "is_published", "created_at")
    list_editable = ("is_published",)
    list_filter = ("is_published", "rating")
    search_fields = ("customer_name", "message")


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "phone", "email", "is_handled", "created_at")
    list_editable = ("is_handled",)
    list_filter = ("is_handled", "created_at")
    search_fields = ("name", "phone", "email", "subject", "message")
    readonly_fields = ("name", "phone", "email", "subject", "message", "created_at")

    def has_add_permission(self, request):
        return False
