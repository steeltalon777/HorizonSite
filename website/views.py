from django.db.models import Prefetch
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from .models import Branch, Service

# Зарегистрированные печатные QR-входы (ТЗ v1.0, раздел 7.1).
QR_CAMPAIGNS = {"qr_legacy_shared", "qr_base2_roadside"}


def _home_branches():
    """Опубликованные направления с их опубликованными услугами."""
    return Branch.objects.published().ordered().prefetch_related(
        Prefetch(
            "services",
            queryset=Service.objects.published().ordered(),
            to_attr="menu_services",
        )
    )


def _qr_campaign(request) -> str:
    """Код известной QR-кампании или пустая строка.

    Компактный экран выбора показывается только для зарегистрированных
    входов: utm_source=qr + utm_medium=offline + известная кампания.
    """
    if request.GET.get("utm_source") != "qr":
        return ""
    if request.GET.get("utm_medium") != "offline":
        return ""
    campaign = request.GET.get("utm_campaign", "")
    return campaign if campaign in QR_CAMPAIGNS else ""


def home(request):
    branches = _home_branches()
    campaign = _qr_campaign(request)
    if campaign:
        return render(
            request,
            "website/home_qr.html",
            {"branches": branches, "qr_campaign": campaign},
        )
    return render(request, "website/home.html", {"branches": branches})


def branch_detail(request, branch_code: str):
    branch = get_object_or_404(Branch.objects.published(), code=branch_code)
    services = branch.services.published().ordered()
    return render(
        request,
        "website/branch.html",
        {"branch": branch, "services": services},
    )


def service_detail(request, branch_code: str, service_slug: str):
    branch = get_object_or_404(Branch.objects.published(), code=branch_code)
    service = get_object_or_404(
        Service.objects.published(),
        branch=branch,
        slug=service_slug,
    )
    services = branch.services.published().ordered()
    return render(
        request,
        "website/service.html",
        {"branch": branch, "service": service, "services": services},
    )


def contacts(request, branch_code: str):
    """Страница контактов базы — запасной вариант без JavaScript."""
    branch = get_object_or_404(Branch.objects.published(), code=branch_code)
    return render(request, "website/contacts.html", {"branch": branch})


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse("website:sitemap"))
    lines = [
        "User-agent: *",
        "Disallow: /admin/",
        "Allow: /",
        "",
        f"Sitemap: {sitemap_url}",
        "",
    ]
    return HttpResponse(
        "\n".join(lines), content_type="text/plain; charset=utf-8"
    )
