from django.contrib.sitemaps.views import sitemap
from django.urls import path

from . import views
from .sitemaps import SITEMAPS

app_name = "website"

urlpatterns = [
    path("", views.home, name="home"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="sitemap"),
    path(
        "<slug:branch_code>/contacts/", views.contacts, name="contacts"
    ),
    path("<slug:branch_code>/", views.branch_detail, name="branch"),
    path(
        "<slug:branch_code>/<slug:service_slug>/",
        views.service_detail,
        name="service",
    ),
]
