from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import CustomerProfile

User = get_user_model()


class CustomerProfileInline(admin.StackedInline):
    model = CustomerProfile
    can_delete = False
    verbose_name_plural = "Customer details"


class UserAdmin(BaseUserAdmin):
    inlines = [CustomerProfileInline]
    list_display = ("username", "email", "first_name", "last_name", "phone", "is_staff", "date_joined")

    @admin.display(description="Phone")
    def phone(self, obj):
        return getattr(getattr(obj, "profile", None), "phone", "")


admin.site.unregister(User)
admin.site.register(User, UserAdmin)


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ("__str__", "user", "phone", "city", "created_at")
    search_fields = ("user__username", "user__first_name", "user__last_name", "user__email", "phone")
    readonly_fields = ("user", "created_at")
