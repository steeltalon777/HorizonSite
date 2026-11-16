from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Branch, Service


class HomeSitemap(Sitemap):
    priority = 1.0
    changefreq = "weekly"

    def items(self):
        return ["website:home"]

    def location(self, item):
        return reverse(item)


class BranchSitemap(Sitemap):
    priority = 0.9
    changefreq = "weekly"

    def items(self):
        return Branch.objects.published().ordered()

    def location(self, obj):
        return obj.get_absolute_url()


class ContactsSitemap(Sitemap):
    priority = 0.5
    changefreq = "monthly"

    def items(self):
        return Branch.objects.published().ordered()

    def location(self, obj):
        return reverse("website:contacts", args=[obj.code])


class ServiceSitemap(Sitemap):
    priority = 0.7
    changefreq = "monthly"

    def items(self):
        return Service.objects.published().filter(branch__is_published=True).ordered()

    def location(self, obj):
        return obj.get_absolute_url()

    def lastmod(self, obj):
        return obj.updated_at


SITEMAPS = {
    "home": HomeSitemap,
    "branches": BranchSitemap,
    "contacts": ContactsSitemap,
    "services": ServiceSitemap,
}
