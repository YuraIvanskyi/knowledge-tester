from django.urls import path

from . import theme, views

app_name = "core"

urlpatterns = [
    path("", views.landing, name="landing"),
    path("teach/", views.dashboard, name="dashboard"),
    path("teach/help/", views.help_page, name="help"),
    path("healthz", views.healthz, name="healthz"),
    path("theme/", theme.set_theme, name="set_theme"),
]
