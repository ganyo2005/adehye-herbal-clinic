import datetime

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Appointment, SpecialDate, TimeSlot, WeeklyAvailability, available_slots


def next_weekday(start=None):
    d = (start or timezone.localdate()) + datetime.timedelta(days=1)
    while d.weekday() >= 5:
        d += datetime.timedelta(days=1)
    return d


class AppointmentBookingTests(TestCase):
    """Uses the default schedule created by migration 0002 (Mon–Fri, 9am–4pm)."""

    def setUp(self):
        self.date = next_weekday()
        self.slot = TimeSlot.objects.order_by("start_time").first()

    def form_data(self, **kw):
        data = {"full_name": "Efua Owusu", "phone": "0551234567", "email": "", "age": "34", "gender": "",
                "appointment_date": self.date.isoformat(), "time_slot": self.slot.pk,
                "reason": "Skin consultation", "additional_info": "", "agree": "on"}
        data.update(kw)
        return data

    def test_customer_can_book(self):
        r = self.client.post(reverse("appointments:book"), self.form_data())
        appt = Appointment.objects.get()
        self.assertRedirects(r, reverse("appointments:confirmation", args=[appt.reference]))
        self.assertEqual(appt.status, Appointment.Status.PENDING)
        self.assertTrue(appt.reference.startswith("APT-"))
        self.assertContains(self.client.get(reverse("appointments:confirmation", args=[appt.reference])), appt.reference)

    def test_past_dates_rejected(self):
        past = timezone.localdate() - datetime.timedelta(days=1)
        r = self.client.post(reverse("appointments:book"), self.form_data(appointment_date=past.isoformat()))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Appointment.objects.exists())

    def test_closed_day_rejected(self):
        d = timezone.localdate() + datetime.timedelta(days=1)
        while d.weekday() != 6:
            d += datetime.timedelta(days=1)
        r = self.client.post(reverse("appointments:book"), self.form_data(appointment_date=d.isoformat()))
        self.assertFalse(Appointment.objects.exists())
        SpecialDate.objects.create(date=self.date, is_open=False, note="Holiday")
        self.assertEqual(available_slots(self.date), [])

    def test_approved_slot_cannot_be_booked_again(self):
        self.client.post(reverse("appointments:book"), self.form_data())
        first = Appointment.objects.get()
        first.status = Appointment.Status.APPROVED
        first.save()
        self.assertNotIn(self.slot, available_slots(self.date))
        r = self.client.post(reverse("appointments:book"), self.form_data(full_name="Someone Else"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Appointment.objects.count(), 1)
        # JSON endpoint no longer offers the slot
        data = self.client.get(reverse("appointments:slots"), {"date": self.date.isoformat()}).json()
        self.assertNotIn(self.slot.pk, [s["id"] for s in data["slots"]])

    def test_database_blocks_double_approval(self):
        a = Appointment.objects.create(full_name="A", phone="0241", age=30, appointment_date=self.date,
                                       time_slot=self.slot, reason="x", status="approved")
        b = Appointment(full_name="B", phone="0242", age=30, appointment_date=self.date, time_slot=self.slot,
                        reason="x", status="approved")
        with self.assertRaises(ValidationError):
            b.full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            b.save()

    def test_status_lookup_needs_matching_phone_and_hides_notes(self):
        appt = Appointment.objects.create(full_name="Private Patient", phone="0551234567", age=40,
                                          appointment_date=self.date, time_slot=self.slot, reason="x",
                                          admin_notes="SECRET NOTE")
        r = self.client.post(reverse("appointments:status"), {"reference": appt.reference, "phone": "0200000000"})
        self.assertNotContains(r, "Private Patient")
        r = self.client.post(reverse("appointments:status"), {"reference": appt.reference, "phone": "+233 55 123 4567"})
        self.assertContains(r, "Private Patient")
        self.assertNotContains(r, "SECRET NOTE")
        # A stranger cannot open the confirmation page directly
        self.assertRedirects(self.client_class().get(reverse("appointments:confirmation", args=[appt.reference])),
                             reverse("appointments:status"))


class AppointmentAdminTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("doc", "d@example.com", "pass12345!"))
        self.date = next_weekday()
        self.slot = TimeSlot.objects.first()
        kw = dict(phone="0241", age=30, appointment_date=self.date, time_slot=self.slot, reason="x")
        self.a = Appointment.objects.create(full_name="A", **kw)
        self.b = Appointment.objects.create(full_name="B", **kw)

    def test_approve_action_prevents_conflicts(self):
        url = reverse("admin:appointments_appointment_changelist")
        self.client.post(url, {"action": "approve", "_selected_action": [self.a.pk, self.b.pk]})
        statuses = sorted(Appointment.objects.values_list("status", flat=True))
        self.assertEqual(statuses, ["approved", "pending"])

    def test_admin_can_reschedule_and_complete(self):
        new_slot = TimeSlot.objects.order_by("-start_time").first()
        url = reverse("admin:appointments_appointment_change", args=[self.a.pk])
        r = self.client.post(url, {
            "status": "rescheduled", "appointment_date": self.date.isoformat(), "time_slot": new_slot.pk,
            "message_to_patient": "Moved to afternoon", "full_name": "A", "phone": "0241", "email": "",
            "age": 30, "gender": "", "reason": "x", "additional_info": "", "admin_notes": "private",
        })
        self.assertEqual(r.status_code, 302)
        self.a.refresh_from_db()
        self.assertEqual((self.a.status, self.a.time_slot), ("rescheduled", new_slot))
        self.client.post(reverse("admin:appointments_appointment_changelist"),
                         {"action": "complete", "_selected_action": [self.a.pk]})
        self.a.refresh_from_db()
        self.assertEqual(self.a.status, "completed")

    def test_upcoming_filter(self):
        r = self.client.get(reverse("admin:appointments_appointment_changelist"), {"when": "upcoming"})
        self.assertEqual(r.status_code, 200)
