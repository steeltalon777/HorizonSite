from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse

PHONE_VALIDATOR = RegexValidator(
    regex=r"^\+\d{10,15}$",
    message="Укажите номер в международном формате, например +79248081838.",
)


class BranchQuerySet(models.QuerySet):
    def published(self):
        return self.filter(is_published=True)

    def ordered(self):
        return self.order_by("order", "pk")


class Branch(models.Model):
    """Направление сайта: мастерская или гостиница со стоянкой."""

    class Code(models.TextChoices):
        WORKSHOP = "workshop", "Мастерская и шиномонтаж"
        HOTEL = "hotel", "Гостиница и стоянка"

    code = models.SlugField(
        "Постоянный код",
        max_length=32,
        unique=True,
        choices=Code.choices,
        help_text="Используется в адресах страниц и не меняется без решения о перенаправлении.",
    )
    title = models.CharField("Название", max_length=120)
    heading = models.CharField("Заголовок", max_length=200)
    card_caption = models.CharField("Подпись на карточке", max_length=200, blank=True)
    summary = models.TextField("Описание", blank=True)
    address = models.CharField("Адрес", max_length=200)
    phone = models.CharField(
        "Телефон",
        max_length=20,
        blank=True,
        validators=[PHONE_VALIDATOR],
        help_text=(
            "Нормализованный вид, например +79248081838. "
            "Пустое значение означает, что кнопка звонка не показывается."
        ),
    )
    working_hours = models.CharField(
        "График работы",
        max_length=200,
        blank=True,
        help_text="Заполняется только после подтверждения. Пустое значение скрывает блок.",
    )
    latitude = models.DecimalField(
        "Широта", max_digits=9, decimal_places=6, null=True, blank=True
    )
    longitude = models.DecimalField(
        "Долгота", max_digits=9, decimal_places=6, null=True, blank=True
    )
    route_url = models.URLField(
        "Ссылка на маршрут",
        max_length=500,
        blank=True,
        help_text="Проверенная ссылка на нужный въезд. Пустое значение скрывает кнопку.",
    )
    seo_title = models.CharField("SEO title", max_length=200, blank=True)
    seo_description = models.TextField("SEO description", blank=True)
    order = models.PositiveSmallIntegerField("Порядок", default=0)
    is_published = models.BooleanField(
        "Опубликовано",
        default=False,
        help_text="Черновик не виден на публичном сайте.",
    )

    objects = BranchQuerySet.as_manager()

    class Meta:
        verbose_name = "Направление"
        verbose_name_plural = "Направления"
        ordering = ("order", "pk")

    def __str__(self) -> str:
        return self.title

    def get_absolute_url(self) -> str:
        return reverse("website:branch", args=[self.code])

    @property
    def has_phone(self) -> bool:
        return bool(self.phone)

    @property
    def phone_display(self) -> str:
        if not self.phone:
            return ""
        digits = self.phone.removeprefix("+")
        if len(digits) == 11 and digits.startswith("7"):
            return (
                f"+7 {digits[1:4]} {digits[4:7]}-{digits[7:9]}-{digits[9:11]}"
            )
        return self.phone

    @property
    def phone_href(self) -> str:
        return f"tel:{self.phone}" if self.phone else ""


class ServiceQuerySet(models.QuerySet):
    def published(self):
        return self.filter(is_published=True)

    def ordered(self):
        return self.order_by("order", "pk")


class Service(models.Model):
    """Услуга внутри направления."""

    branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        related_name="services",
        verbose_name="Направление",
    )
    slug = models.SlugField(
        "Постоянный slug",
        max_length=64,
        help_text=(
            "Последняя часть адреса услуги, например machining. "
            "Меняется только вместе с решением о перенаправлении."
        ),
    )
    title = models.CharField("Название", max_length=200)
    lead = models.TextField("Анонс", blank=True)
    description = models.TextField("Описание", blank=True)
    estimate_notes = models.TextField(
        "Сведения для согласования",
        blank=True,
        help_text="Что попросить прислать или уточнить, чтобы оценить работу.",
    )
    order = models.PositiveSmallIntegerField("Порядок", default=0)
    seo_title = models.CharField("SEO title", max_length=200, blank=True)
    seo_description = models.TextField("SEO description", blank=True)
    is_published = models.BooleanField(
        "Опубликовано",
        default=False,
        help_text="Черновик не виден на публичном сайте и не попадает в навигацию.",
    )
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    objects = ServiceQuerySet.as_manager()

    class Meta:
        verbose_name = "Услуга"
        verbose_name_plural = "Услуги"
        ordering = ("order", "pk")
        constraints = [
            models.UniqueConstraint(
                fields=("branch", "slug"), name="unique_service_branch_slug"
            )
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.branch.title})"

    def get_absolute_url(self) -> str:
        return reverse(
            "website:service", args=[self.branch.code, self.slug]
        )
