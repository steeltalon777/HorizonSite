from django.contrib import admin

from .models import Branch, Service

admin.site.site_header = "Горизонт — управление сайтом"
admin.site.site_title = "Горизонт"
admin.site.index_title = "Содержимое сайта"


class ServiceInline(admin.TabularInline):
    model = Service
    extra = 0
    fields = ("title", "slug", "order", "is_published")
    ordering = ("order", "pk")


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ("title", "code", "address", "phone_display", "is_published", "order")
    list_editable = ("is_published", "order")
    list_filter = ("is_published",)
    search_fields = ("title", "code", "address")
    inlines = (ServiceInline,)
    fieldsets = (
        (None, {"fields": ("code", "title", "heading", "card_caption", "summary")}),
        (
            "Контакты и адрес",
            {
                "fields": (
                    "address",
                    "phone",
                    "working_hours",
                    "latitude",
                    "longitude",
                    "route_url",
                )
            },
        ),
        ("SEO", {"fields": ("seo_title", "seo_description")}),
        ("Публикация", {"fields": ("is_published", "order")}),
    )

    @admin.display(description="Телефон", ordering="phone")
    def phone_display(self, obj: Branch) -> str:
        return obj.phone_display or "—"


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("title", "branch", "slug", "is_published", "order")
    list_editable = ("is_published", "order")
    list_filter = ("branch", "is_published")
    search_fields = ("title", "slug", "lead", "description")
    fieldsets = (
        (None, {"fields": ("branch", "slug", "title", "lead")}),
        ("Содержимое", {"fields": ("description", "estimate_notes")}),
        ("SEO", {"fields": ("seo_title", "seo_description")}),
        ("Публикация", {"fields": ("is_published", "order")}),
    )
