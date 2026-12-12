from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views
from .forms import LoginForm

app_name = "customers"

urlpatterns = [
    path("signup/", views.signup, name="signup"),
    path("login/", auth_views.LoginView.as_view(template_name="customers/login.html", authentication_form=LoginForm,
                                                redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("password/", auth_views.PasswordChangeView.as_view(template_name="customers/password_change.html",
                                                           success_url=reverse_lazy("customers:profile")),
         name="password_change"),
    path("", views.dashboard, name="dashboard"),
    path("orders/", views.order_history, name="orders"),
    path("orders/<str:reference>/", views.order_detail, name="order_detail"),
    path("appointments/", views.appointment_history, name="appointments"),
    path("profile/", views.profile, name="profile"),
]
