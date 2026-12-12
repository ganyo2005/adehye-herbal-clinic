import datetime

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.views.decorators.http import require_GET

from core.validators import normalize_phone

from .forms import AppointmentForm, AppointmentStatusForm
from .models import Appointment, available_slots, upcoming_open_dates

RECENT_APPOINTMENTS_KEY = "recent_appointments"


def book(request):
    if request.method == "POST":
        form = AppointmentForm(request.POST)
        if form.is_valid():
            appointment = form.save(commit=False)
            if request.user.is_authenticated:
                appointment.user = request.user
            appointment.status = Appointment.Status.PENDING
            appointment.save()
            recent = request.session.get(RECENT_APPOINTMENTS_KEY, [])
            request.session[RECENT_APPOINTMENTS_KEY] = (recent + [appointment.reference])[-20:]
            return redirect("appointments:confirmation", reference=appointment.reference)
    else:
        initial = {}
        if request.user.is_authenticated:
            profile = getattr(request.user, "profile", None)
            initial = {"full_name": request.user.get_full_name(), "email": request.user.email,
                       "phone": getattr(profile, "phone", "")}
        if request.GET.get("date"):
            initial["appointment_date"] = request.GET["date"]
        form = AppointmentForm(initial=initial)

    return render(request, "appointments/book.html", {
        "form": form,
        "open_dates": upcoming_open_dates(14),
    })


@require_GET
def slots_for_date(request):
    """JSON list of free time slots for a date – used by the booking page."""
    try:
        date = datetime.date.fromisoformat(request.GET.get("date", ""))
    except ValueError:
        return JsonResponse({"slots": [], "message": "Choose a valid date."}, status=400)
    slots = available_slots(date)
    message = "" if slots else "No times are available on this date. Please choose another date."
    return JsonResponse({"slots": [{"id": s.pk, "label": s.label} for s in slots], "message": message})


def confirmation(request, reference):
    appointment = get_object_or_404(Appointment.objects.select_related("time_slot"), reference=reference)
    allowed = (
        reference in request.session.get(RECENT_APPOINTMENTS_KEY, [])
        or (request.user.is_authenticated and appointment.user_id == request.user.id)
    )
    if not allowed:
        messages.info(request, "Enter your appointment reference and phone number to view it.")
        return redirect("appointments:status")
    return render(request, "appointments/confirmation.html", {"appointment": appointment})


def status(request):
    appointment = None
    form = AppointmentStatusForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        candidate = Appointment.objects.select_related("time_slot").filter(reference=form.cleaned_data["reference"]).first()
        # Reference AND phone must match, so patients can't see each other's appointments.
        if candidate and normalize_phone(candidate.phone) == form.cleaned_data["phone"]:
            appointment = candidate
        else:
            form.add_error(None, "We couldn't find an appointment with that reference and phone number.")
    return render(request, "appointments/status.html", {"form": form, "appointment": appointment})
