from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from .models import Branch, Service


def home(request):
    branches = Branch.objects.published().ordered()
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
