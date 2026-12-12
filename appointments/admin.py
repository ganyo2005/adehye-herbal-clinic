import datetime

from django.contrib import admin, messages
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.html import format_html

from .models import Appointment, SpecialDate, TimeSlot, WeeklyAvailability

STATUS_COLOURS = {
    "pending": "#b54708", "approved": "#067647", "rescheduled": "#175cd3",
    "completed": "#475467", "cancelled": "#b42318", "rejected": "#912018",
}


class WhenFilter(admin.SimpleListFilter):
    title = "when"
    parameter_name = "when"

    def lookups(self, request, model_admin):
        return [("today", "Today"), ("upcoming", "Upcoming"), ("week", "Next 7 days"), ("past", "Past")]

    def queryset(self, request, queryset):
        today = timezone.localdate()
        if self.value() == "today":
            return queryset.filter(appointment_date=today)
        if self.value() == "upcoming":
            return queryset.filter(appointment_date__gte=today)
        if self.value() == "week":
            return queryset.filter(appointment_date__gte=today, appointment_date__lte=today + datetime.timedelta(days=7))
        if self.value() == "past":
            return queryset.filter(appointment_date__lt=today)
        return queryset


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("reference", "full_name", "phone", "appointment_date", "time_slot", "status_badge", "status", "created_at")
    list_display_links = ("reference", "full_name")
    list_editable = ("status",)
    list_filter = (WhenFilter, "status", "appointment_date", "time_slot")
    search_fields = ("reference", "full_name", "phone", "email")
    date_hierarchy = "appointment_date"
    readonly_fields = ("reference", "user", "created_at", "updated_at")
    list_select_related = ("time_slot",)
    fieldsets = (
        ("Appointment", {"fields": ("reference", "status", "appointment_date", "time_slot", "message_to_patient"),
                         "description": "To reschedule: change the date and/or time, set status to 'Rescheduled' and save."}),
        ("Patient", {"fields": ("user", "full_name", "phone", "email", "age", "gender")}),
        ("Consultation", {"fields": ("reason", "additional_info")}),
        ("Private staff notes (never shown to patients)", {"fields": ("admin_notes",)}),
        ("Record", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )
    actions = ["approve", "complete", "reject", "cancel"]

    @admin.display(description="Status")
    def status_badge(self, obj):
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:10px;font-size:11px">{}</span>',
            STATUS_COLOURS.get(obj.status, "#555"), obj.get_status_display(),
        )

    def _set_status(self, request, queryset, status):
        done = 0
        for appt in queryset.select_related("time_slot"):
            appt.status = status
            if appt.is_blocking and appt.slot_conflict():
                self.message_user(
                    request,
                    f"{appt.reference} not approved: {appt.slot_conflict().reference} already holds "
                    f"{appt.appointment_date:%d %b} at {appt.time_slot}. Reschedule it first.",
                    level=messages.ERROR,
                )
                continue
            try:
                with transaction.atomic():
                    appt.save()
                done += 1
            except IntegrityError:
                self.message_user(request, f"{appt.reference}: that time slot is already taken.", level=messages.ERROR)
        if done:
            self.message_user(request, f"{done} appointment(s) updated.")

    @admin.action(description="Approve selected appointments")
    def approve(self, request, queryset):
        self._set_status(request, queryset, Appointment.Status.APPROVED)

    @admin.action(description="Mark selected as Completed")
    def complete(self, request, queryset):
        self._set_status(request, queryset, Appointment.Status.COMPLETED)

    @admin.action(description="Reject selected appointments")
    def reject(self, request, queryset):
        self._set_status(request, queryset, Appointment.Status.REJECTED)

    @admin.action(description="Cancel selected appointments")
    def cancel(self, request, queryset):
        self._set_status(request, queryset, Appointment.Status.CANCELLED)


@admin.register(TimeSlot)
class TimeSlotAdmin(admin.ModelAdmin):
    list_display = ("label", "start_time", "end_time", "is_active")
    list_editable = ("is_active",)


@admin.register(WeeklyAvailability)
class WeeklyAvailabilityAdmin(admin.ModelAdmin):
    list_display = ("weekday", "is_open", "times")
    list_editable = ("is_open",)
    filter_horizontal = ("time_slots",)

    @admin.display(description="Times offered")
    def times(self, obj):
        slots = obj.time_slots.all()
        return ", ".join(s.label for s in slots) if slots else "All active time slots"


@admin.register(SpecialDate)
class SpecialDateAdmin(admin.ModelAdmin):
    list_display = ("date", "is_open", "note")
    list_editable = ("is_open",)
    list_filter = ("is_open",)
    filter_horizontal = ("time_slots",)
    date_hierarchy = "date"
