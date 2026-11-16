import xml.etree.ElementTree as ET

from django.contrib import admin as django_admin
from django.test import TestCase
from django.urls import reverse

from .models import Branch, Service

EXPECTED_SERVICE_URLS = {
    ("workshop", "machining"): "/workshop/machining/",
    ("workshop", "boring-welding"): "/workshop/boring-welding/",
    ("workshop", "welding"): "/workshop/welding/",
    ("workshop", "truck-tires"): "/workshop/truck-tires/",
    ("hotel", "rooms"): "/hotel/rooms/",
    ("hotel", "bath"): "/hotel/bath/",
    ("hotel", "truck-parking"): "/hotel/truck-parking/",
    ("hotel", "repairs"): "/hotel/repairs/",
}


class ConfirmedDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.workshop = Branch.objects.get(code="workshop")
        cls.hotel = Branch.objects.get(code="hotel")

    def test_two_branches_are_seeded_and_published(self):
        self.assertEqual(Branch.objects.published().count(), 2)
        self.assertEqual(self.workshop.address, "Набережная, 40")
        self.assertEqual(self.hotel.address, "Угданский проезд, 76")

    def test_workshop_phone_is_normalized_and_readable(self):
        self.assertEqual(self.workshop.phone, "+79248081838")
        self.assertEqual(self.workshop.phone_display, "+7 924 808-18-38")
        self.assertEqual(self.workshop.phone_href, "tel:+79248081838")
        self.assertTrue(self.workshop.has_phone)

    def test_hotel_has_no_confirmed_phone(self):
        self.assertEqual(self.hotel.phone, "")
        self.assertEqual(self.hotel.phone_href, "")
        self.assertFalse(self.hotel.has_phone)
        # Незаполненные данные не выдумываются.
        self.assertEqual(self.hotel.working_hours, "")
        self.assertIsNone(self.hotel.latitude)
        self.assertIsNone(self.hotel.longitude)

    def test_eight_published_services_and_one_draft(self):
        self.assertEqual(Service.objects.published().count(), 8)
        draft = Service.objects.get(branch=self.workshop, slug="surface-grinding")
        self.assertFalse(draft.is_published)


class PublicPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.workshop = Branch.objects.get(code="workshop")
        cls.hotel = Branch.objects.get(code="hotel")
        cls.published_services = list(
            Service.objects.published().select_related("branch")
        )

    def test_home_shows_two_clickable_cards_with_addresses(self):
        response = self.client.get(reverse("website:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Чем можем помочь?")
        self.assertContains(response, "Мастерская и шиномонтаж")
        self.assertContains(response, "Гостиница и стоянка")
        self.assertContains(response, "Набережная, 40")
        self.assertContains(response, "Угданский проезд, 76")
        self.assertContains(response, 'href="/workshop/"')
        self.assertContains(response, 'href="/hotel/"')
        # На экране выбора нет общего телефона двух баз.
        self.assertNotContains(response, "tel:")
        self.assertNotContains(response, "+7 924")

    def test_branch_pages_open_directly(self):
        workshop_response = self.client.get("/workshop/")
        self.assertEqual(workshop_response.status_code, 200)
        self.assertContains(workshop_response, "Токарные и фрезерные работы")
        self.assertContains(workshop_response, "Набережная, 40")

        hotel_response = self.client.get("/hotel/")
        self.assertEqual(hotel_response.status_code, 200)
        self.assertContains(hotel_response, "Отдых в пути")
        self.assertContains(hotel_response, "Угданский проезд, 76")

    def test_published_services_have_addresses_from_spec_and_open_directly(self):
        self.assertEqual(
            len(EXPECTED_SERVICE_URLS), len(self.published_services)
        )
        for service in self.published_services:
            key = (service.branch.code, service.slug)
            self.assertIn(key, EXPECTED_SERVICE_URLS)
            url = service.get_absolute_url()
            self.assertEqual(url, EXPECTED_SERVICE_URLS[key])
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, service.title)
                self.assertContains(response, service.branch.address)

    def test_branch_page_shows_only_published_services(self):
        response = self.client.get("/workshop/")
        self.assertContains(response, reverse("website:service", args=["workshop", "machining"]))
        self.assertNotContains(response, "Плоскошлифовальные работы")
        self.assertNotContains(response, "/workshop/surface-grinding/")

    def test_draft_service_is_hidden_and_returns_404(self):
        draft = Service.objects.get(branch=self.workshop, slug="surface-grinding")
        self.assertFalse(draft.is_published)
        response = self.client.get("/workshop/surface-grinding/")
        self.assertEqual(response.status_code, 404)

    def test_service_cannot_be_opened_under_other_branch(self):
        self.assertEqual(self.client.get("/hotel/machining/").status_code, 404)
        self.assertEqual(self.client.get("/workshop/rooms/").status_code, 404)
        self.assertEqual(self.client.get("/workshop/machining/").status_code, 200)
        self.assertEqual(self.client.get("/hotel/rooms/").status_code, 200)

    def test_workshop_pages_have_tel_link_and_workshop_contacts(self):
        for url in ("/workshop/", "/workshop/machining/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, 'href="tel:+79248081838"')
                self.assertContains(response, "+7 924 808-18-38")
                self.assertContains(response, "Набережная, 40")
                self.assertNotContains(response, "Угданский проезд, 76")

    def test_hotel_pages_have_no_tel_link_and_no_foreign_phone(self):
        for url in ("/hotel/", "/hotel/rooms/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Угданский проезд, 76")
                self.assertNotContains(response, "tel:")
                self.assertNotContains(response, "Позвонить")
                self.assertNotContains(response, "+7 924")
                self.assertNotContains(response, "Набережная, 40")

    def test_unknown_branch_returns_404(self):
        self.assertEqual(self.client.get("/unknown/").status_code, 404)

    def test_titles_and_h1_are_present(self):
        response = self.client.get("/hotel/")
        self.assertContains(response, "<title>", html=False)
        self.assertContains(response, "<h1", html=False)
        self.assertContains(response, "Угданский проезд, 76")


class AdminTests(TestCase):
    def test_branch_and_service_are_registered_in_admin(self):
        self.assertIn(Branch, django_admin.site._registry)
        self.assertIn(Service, django_admin.site._registry)

    def test_admin_login_page_is_available(self):
        response = self.client.get("/admin/login/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Горизонт")

class ContactsPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.workshop = Branch.objects.get(code="workshop")
        cls.hotel = Branch.objects.get(code="hotel")

    def test_contacts_pages_open_directly(self):
        for code, address in (
            ("workshop", "Набережная, 40"),
            ("hotel", "Угданский проезд, 76"),
        ):
            with self.subTest(code=code):
                response = self.client.get(
                    reverse("website:contacts", args=[code])
                )
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, address)

    def test_workshop_contacts_page_has_workshop_phone(self):
        response = self.client.get("/workshop/contacts/")
        self.assertContains(response, 'href="tel:+79248081838"')
        self.assertContains(response, "+7 924 808-18-38")
        self.assertNotContains(response, "Угданский проезд, 76")

    def test_hotel_contacts_page_has_no_tel_link(self):
        response = self.client.get("/hotel/contacts/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Угданский проезд, 76")
        self.assertNotContains(response, "tel:")
        self.assertNotContains(response, "Позвонить")
        self.assertNotContains(response, "+7 924")
        self.assertNotContains(response, "Набережная, 40")

    def test_branch_page_links_to_contacts_page(self):
        response = self.client.get("/workshop/")
        self.assertContains(response, 'href="/workshop/contacts/"')

    def test_unknown_branch_contacts_returns_404(self):
        self.assertEqual(self.client.get("/unknown/contacts/").status_code, 404)


class RobotsAndSitemapTests(TestCase):
    def test_robots_txt(self):
        response = self.client.get("/robots.txt")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/plain"))
        body = response.content.decode("utf-8")
        self.assertIn("User-agent: *", body)
        self.assertIn("Disallow: /admin/", body)
        self.assertIn("Sitemap: http://testserver/sitemap.xml", body)

    def test_sitemap_lists_only_published_canonical_pages(self):
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        self.assertIn("application/xml", response["Content-Type"])
        root = ET.fromstring(response.content)
        namespace = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locations = {
            element.text for element in root.findall(".//sm:loc", namespace)
        }

        expected = {
            "http://testserver/",
            "http://testserver/workshop/",
            "http://testserver/hotel/",
            "http://testserver/workshop/contacts/",
            "http://testserver/hotel/contacts/",
        }
        for service in Service.objects.published():
            expected.add(f"http://testserver{service.get_absolute_url()}")

        self.assertEqual(locations, expected)
        self.assertEqual(len(locations), 13)
        self.assertNotIn(
            "http://testserver/workshop/surface-grinding/", locations
        )

    def test_robots_uses_current_host_for_sitemap(self):
        response = self.client.get("/robots.txt", HTTP_HOST="192.168.1.225")
        body = response.content.decode("utf-8")
        self.assertIn(
            "Sitemap: http://192.168.1.225/sitemap.xml", body
        )
