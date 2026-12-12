from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from orders.models import Order

from .forms import ProfileForm, SignUpForm, UserDetailsForm
from .models import CustomerProfile


def signup(request):
    if request.user.is_authenticated:
        return redirect("customers:dashboard")
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="customers.backends.EmailOrUsernameBackend")
            messages.success(request, f"Welcome, {user.first_name}! Your account has been created.")
            return redirect("customers:dashboard")
    else:
        form = SignUpForm()
    return render(request, "customers/signup.html", {"form": form})


@login_required
def dashboard(request):
    return render(request, "customers/dashboard.html", {
        "orders": request.user.orders.prefetch_related("items")[:10],
        "appointments": request.user.appointments.select_related("time_slot").order_by("-appointment_date")[:10],
    })


@login_required
def order_history(request):
    return render(request, "customers/orders.html", {"orders": request.user.orders.prefetch_related("items")})


@login_required
def order_detail(request, reference):
    # Only the customer's own orders – anything else is a 404.
    order = get_object_or_404(Order.objects.prefetch_related("items"), reference=reference, user=request.user)
    return render(request, "orders/confirmation.html", {"order": order, "just_placed": False})


@login_required
def appointment_history(request):
    return render(request, "customers/appointments.html", {
        "appointments": request.user.appointments.select_related("time_slot").order_by("-appointment_date"),
    })


@login_required
def profile(request):
    profile_obj, _ = CustomerProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        user_form = UserDetailsForm(request.POST, instance=request.user)
        profile_form = ProfileForm(request.POST, instance=profile_obj)
        if user_form.is_valid() and profile_form.is_valid():
            with transaction.atomic():
                user_form.save()
                profile_form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("customers:profile")
    else:
        user_form = UserDetailsForm(instance=request.user)
        profile_form = ProfileForm(instance=profile_obj)
    return render(request, "customers/profile.html", {"user_form": user_form, "profile_form": profile_form})
