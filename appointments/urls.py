from django.urls import path

from . import views

app_name = "appointments"

urlpatterns = [
    path("book/", views.book, name="book"),
    path("slots/", views.slots_for_date, name="slots"),
    path("status/", views.status, name="status"),
    path("<str:reference>/", views.confirmation, name="confirmation"),
]
