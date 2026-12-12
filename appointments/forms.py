import datetime

from django import forms
from django.utils import timezone

from core.validators import normalize_phone, validate_phone

from .models import BOOKING_WINDOW_DAYS, Appointment, TimeSlot, available_slots


class AppointmentForm(forms.ModelForm):
    phone = forms.CharField(max_length=30, validators=[validate_phone],
                            widget=forms.TextInput(attrs={"type": "tel", "inputmode": "tel", "autocomplete": "tel", "placeholder": "024 123 4567"}))
    time_slot = forms.ModelChoiceField(queryset=TimeSlot.objects.filter(is_active=True), label="Preferred time",
                                       empty_label="Select a date first")
    agree = forms.BooleanField(
        label="I understand this is a request. The clinic will confirm my appointment.", required=True,
    )

    class Meta:
        model = Appointment
        fields = ["full_name", "phone", "email", "age", "gender", "appointment_date", "time_slot", "reason", "additional_info"]
        labels = {
            "appointment_date": "Preferred date",
            "email": "Email address (optional)",
            "gender": "Gender (optional)",
            "additional_info": "Additional information (optional)",
        }
        widgets = {
            "full_name": forms.TextInput(attrs={"autocomplete": "name", "placeholder": "Your full name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "you@example.com"}),
            "age": forms.NumberInput(attrs={"inputmode": "numeric", "min": 1, "max": 120, "placeholder": "e.g. 34"}),
            "appointment_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "reason": forms.Textarea(attrs={"rows": 4, "placeholder": "Briefly describe why you would like to see the doctor"}),
            "additional_info": forms.Textarea(attrs={"rows": 3, "placeholder": "Allergies, current medication, anything else we should know"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        self.fields["appointment_date"].widget.attrs.update({
            "min": today.isoformat(),
            "max": (today + datetime.timedelta(days=BOOKING_WINDOW_DAYS)).isoformat(),
        })
        self.fields["gender"].choices = [("", "—")] + list(Appointment.Gender.choices)

    def clean_appointment_date(self):
        date = self.cleaned_data["appointment_date"]
        today = timezone.localdate()
        if date < today:
            raise forms.ValidationError("Please choose today or a future date.")
        if date > today + datetime.timedelta(days=BOOKING_WINDOW_DAYS):
            raise forms.ValidationError(f"Appointments can be booked up to {BOOKING_WINDOW_DAYS} days ahead.")
        return date

    def clean(self):
        data = super().clean()
        date, slot = data.get("appointment_date"), data.get("time_slot")
        if date and slot:
            open_slots = available_slots(date)
            if not open_slots:
                self.add_error("appointment_date", "The doctor is not available on this date. Please choose another date.")
            elif slot not in open_slots:
                self.add_error("time_slot", "This time is not available. Please choose another time.")
        return data


class AppointmentStatusForm(forms.Form):
    reference = forms.CharField(max_length=20, label="Appointment reference",
                                widget=forms.TextInput(attrs={"placeholder": "APT-XXXXXXXX", "autocapitalize": "characters"}))
    phone = forms.CharField(max_length=30, label="Phone number used when booking",
                            widget=forms.TextInput(attrs={"type": "tel", "inputmode": "tel", "placeholder": "024 123 4567"}))

    def clean_reference(self):
        return self.cleaned_data["reference"].strip().upper()

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"])
