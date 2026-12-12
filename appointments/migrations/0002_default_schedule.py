"""
Creates a sensible starting schedule so bookings work immediately:
Monday–Friday open, Saturday & Sunday closed, hourly slots 9:00am–4:00pm.
The clinic can change all of this in Django Admin → Appointments.
"""
import datetime

from django.db import migrations


def create_defaults(apps, schema_editor):
    TimeSlot = apps.get_model("appointments", "TimeSlot")
    WeeklyAvailability = apps.get_model("appointments", "WeeklyAvailability")
    for hour in range(9, 17):
        if hour == 13:
            continue  # lunch break
        TimeSlot.objects.get_or_create(start_time=datetime.time(hour, 0),
                                       defaults={"end_time": datetime.time(hour, 45)})
    for weekday in range(7):
        WeeklyAvailability.objects.get_or_create(weekday=weekday, defaults={"is_open": weekday < 5})


def remove_defaults(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [("appointments", "0001_initial")]
    operations = [migrations.RunPython(create_defaults, remove_defaults)]
