from django.urls import path

from . import views

app_name = "scraper"

urlpatterns = [
    path("", views.home, name="home"),
    path("download/<int:job_id>/", views.download_excel, name="download_excel"),
]

