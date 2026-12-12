import datetime

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from orders.models import generate_reference

# How far ahead customers may book.
BOOKING_WINDOW_DAYS = 90

WEEKDAYS = [(0, "Monday"), (1, "Tuesday"), (2, "Wednesday"), (3, "Thursday"),
            (4, "Friday"), (5, "Saturday"), (6, "Sunday")]


class TimeSlot(models.Model):
    """A consultation time offered by the doctor, e.g. 9:00am."""

    start_time = models.TimeField(unique=True)
    end_time = models.TimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True, help_text="Untick to stop offering this time.")

    class Meta:
        ordering = ["start_time"]

    def __str__(self):
        return self.label

    @property
    def label(self):
        fmt = lambda t: t.strftime("%I:%M %p").lstrip("0")
        return f"{fmt(self.start_time)} – {fmt(self.end_time)}" if self.end_time else fmt(self.start_time)

    def clean(self):
        if self.end_time and self.end_time <= self.start_time:
            raise ValidationError("End time must be after the start time.")


class WeeklyAvailability(models.Model):
    """Which days of the week the doctor normally sees patients."""

    weekday = models.PositiveSmallIntegerField(choices=WEEKDAYS, unique=True)
    is_open = models.BooleanField(default=True)
    time_slots = models.ManyToManyField(TimeSlot, blank=True,
                                        help_text="Leave empty to offer every active time slot on this day.")

    class Meta:
        ordering = ["weekday"]
        verbose_name = "Weekly consultation day"
        verbose_name_plural = "Weekly consultation days"

    def __str__(self):
        return f"{self.get_weekday_display()} – {'open' if self.is_open else 'closed'}"


class SpecialDate(models.Model):
    """Overrides the weekly schedule for one date: a holiday closure or an extra clinic day."""

    date = models.DateField(unique=True)
    is_open = models.BooleanField(default=False, help_text="Tick for an extra consultation day, untick to close the clinic on this date.")
    time_slots = models.ManyToManyField(TimeSlot, blank=True,
                                        help_text="For open dates: leave empty to offer every active time slot.")
    note = models.CharField(max_length=150, blank=True, help_text="e.g. Public holiday")

    class Meta:
        ordering = ["date"]
        verbose_name = "Special date / closure"
        verbose_name_plural = "Special dates / closures"

    def __str__(self):
        return f"{self.date:%a %d %b %Y} – {'open' if self.is_open else 'closed'}"


class Appointment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        RESCHEDULED = "rescheduled", "Rescheduled"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        REJECTED = "rejected", "Rejected"

    class Gender(models.TextChoices):
        FEMALE = "female", "Female"
        MALE = "male", "Male"
        OTHER = "other", "Other"
        UNSAID = "prefer_not", "Prefer not to say"

    # These statuses hold the time slot so nobody else can be approved for it.
    BLOCKING_STATUSES = [Status.APPROVED, Status.RESCHEDULED]

    reference = models.CharField(max_length=20, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="appointments")

    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    age = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(120)])
    gender = models.CharField(max_length=20, choices=Gender.choices, blank=True)

    appointment_date = models.DateField("Appointment date")
    time_slot = models.ForeignKey(TimeSlot, on_delete=models.PROTECT, related_name="appointments",
                                  verbose_name="Appointment time")
    reason = models.TextField("Reason for consultation")
    additional_info = models.TextField("Additional information", blank=True)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    message_to_patient = models.CharField(
        max_length=255, blank=True,
        help_text="Optional short message the patient sees when checking status (e.g. 'Please arrive 10 minutes early').",
    )
    admin_notes = models.TextField("Private staff notes", blank=True, help_text="Never shown to patients.")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["appointment_date", "time_slot__start_time"]
        constraints = [
            # Database-level guarantee: one approved/rescheduled appointment per date + time.
            models.UniqueConstraint(
                fields=["appointment_date", "time_slot"],
                condition=models.Q(status__in=["approved", "rescheduled"]),
                name="unique_confirmed_appointment_slot",
                violation_error_message="Another appointment is already approved for this date and time.",
            )
        ]

    def __str__(self):
        return f"{self.reference} – {self.full_name}"

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = generate_reference("APT", Appointment)
        super().save(*args, **kwargs)

    @property
    def is_blocking(self):
        return self.status in self.BLOCKING_STATUSES

    def slot_conflict(self):
        """Another approved/rescheduled appointment on the same date and time, if any."""
        if not (self.appointment_date and self.time_slot_id):
            return None
        return (
            Appointment.objects.filter(appointment_date=self.appointment_date, time_slot_id=self.time_slot_id,
                                       status__in=self.BLOCKING_STATUSES)
            .exclude(pk=self.pk)
            .first()
        )

    def clean(self):
        if self.is_blocking and self.slot_conflict():
            raise ValidationError(
                f"Cannot {self.get_status_display().lower()} this appointment: "
                f"{self.slot_conflict().reference} is already approved for {self.appointment_date:%d %b %Y} at {self.time_slot}. "
                "Choose another date or time."
            )

    @property
    def starts_at(self):
        naive = datetime.datetime.combine(self.appointment_date, self.time_slot.start_time)
        return timezone.make_aware(naive) if settings.USE_TZ else naive


# ---------------------------------------------------------------------------
# Availability rules
# ---------------------------------------------------------------------------
def slots_offered_on(date):
    """Time slots the clinic offers on `date` (ignoring existing bookings)."""
    active = TimeSlot.objects.filter(is_active=True)
    special = SpecialDate.objects.filter(date=date).prefetch_related("time_slots").first()
    if special:
        if not special.is_open:
            return TimeSlot.objects.none()
        chosen = special.time_slots.filter(is_active=True)
        return chosen if chosen.exists() else active
    weekly = WeeklyAvailability.objects.filter(weekday=date.weekday()).first()
    if not weekly or not weekly.is_open:
        return TimeSlot.objects.none()
    chosen = weekly.time_slots.filter(is_active=True)
    return chosen if chosen.exists() else active


def available_slots(date):
    """Bookable slots on `date`: offered, not in the past, not already approved for someone."""
    today = timezone.localdate()
    if date < today or date > today + datetime.timedelta(days=BOOKING_WINDOW_DAYS):
        return []
    taken = Appointment.objects.filter(appointment_date=date, status__in=Appointment.BLOCKING_STATUSES) \
        .values_list("time_slot_id", flat=True)
    slots = slots_offered_on(date).exclude(pk__in=list(taken)).order_by("start_time")
    if date == today:
        now = timezone.localtime().time()
        slots = slots.filter(start_time__gt=now)
    return list(slots)


def upcoming_open_dates(limit=14):
    """The next dates with at least one bookable slot (for quick date buttons)."""
    today = timezone.localdate()
    dates = []
    for offset in range(BOOKING_WINDOW_DAYS + 1):
        d = today + datetime.timedelta(days=offset)
        if available_slots(d):
            dates.append(d)
            if len(dates) >= limit:
                break
    return dates
