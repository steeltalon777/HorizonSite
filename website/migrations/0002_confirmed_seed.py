"""Подтверждённые данные двух баз (ТЗ v1.0, разделы 2 и 5).

Часы работы, цены, координаты въездов, мессенджеры, фото и вместимость
не подтверждены — остаются пустыми и не выводятся на сайте.
"""
from django.db import migrations

BRANCHES = [
    {
        "code": "workshop",
        "title": "Мастерская и шиномонтаж",
        "heading": "Токарные и фрезерные работы",
        "card_caption": "Токарно-фрезерные работы, сварка и восстановление деталей",
        "summary": (
            "Изготовление и восстановление деталей, наплавка и расточка, "
            "сварочные работы и грузовой шиномонтаж."
        ),
        "address": "Набережная, 40",
        "phone": "+79248081838",
        "working_hours": "",
        "latitude": None,
        "longitude": None,
        "route_url": "",
        "seo_title": "Мастерская и шиномонтаж — Горизонт",
        "seo_description": (
            "Токарные и фрезерные работы, наплавка и расточка, сварка, "
            "грузовой шиномонтаж. Набережная, 40."
        ),
        "order": 1,
        "is_published": True,
    },
    {
        "code": "hotel",
        "title": "Гостиница и стоянка",
        "heading": "Отдых в пути",
        "card_caption": "Гостиница, баня, стоянка грузовиков и мелкосрочный ремонт",
        "summary": "Гостиница, баня и услуги для грузовых автомобилей.",
        "address": "Угданский проезд, 76",
        # Телефон гостиницы владельцем не предоставлен. Кнопка звонка
        # и ссылка tel: не должны выводиться (ТЗ, п. 4.3 и 11).
        "phone": "",
        "working_hours": "",
        "latitude": None,
        "longitude": None,
        "route_url": "",
        "seo_title": "Гостиница и стоянка — Горизонт",
        "seo_description": (
            "Гостиница, баня, стоянка грузовиков и мелкосрочный ремонт. "
            "Угданский проезд, 76."
        ),
        "order": 2,
        "is_published": True,
    },
]

SERVICES = [
    {
        "branch_code": "workshop",
        "slug": "machining",
        "title": "Токарные и фрезерные работы",
        "lead": "Изготовление и восстановление деталей по образцу, чертежу или размерам.",
        "description": "Токарные и фрезерные работы для изготовления и восстановления деталей.",
        "estimate_notes": (
            "Пришлите фото детали или чертёж, укажите размеры, материал "
            "и количество деталей."
        ),
        "seo_title": "Токарные и фрезерные работы — мастерская «Горизонт»",
        "seo_description": "Изготовление и восстановление деталей. Набережная, 40.",
        "order": 1,
        "is_published": True,
    },
    {
        "branch_code": "workshop",
        "slug": "boring-welding",
        "title": "Наплавка и расточка",
        "lead": "Восстановление изношенных деталей наплавкой и расточкой.",
        "description": "Наплавка и расточка изношенных деталей.",
        "estimate_notes": "Пришлите общий вид детали, укажите место износа и размеры.",
        "seo_title": "Наплавка и расточка — мастерская «Горизонт»",
        "seo_description": "Восстановление изношенных деталей. Набережная, 40.",
        "order": 2,
        "is_published": True,
    },
    {
        "branch_code": "workshop",
        "slug": "welding",
        "title": "Сварочные работы",
        "lead": "Сварочные работы по металлу.",
        "description": "Сварочные работы по металлу.",
        "estimate_notes": "Опишите задачу и пришлите фото изделия.",
        "seo_title": "Сварочные работы — мастерская «Горизонт»",
        "seo_description": "Сварочные работы по металлу. Набережная, 40.",
        "order": 3,
        "is_published": True,
    },
    {
        "branch_code": "workshop",
        "slug": "truck-tires",
        "title": "Грузовой шиномонтаж",
        "lead": "Шиномонтаж для грузовых автомобилей.",
        "description": "Грузовой шиномонтаж.",
        "estimate_notes": "Укажите тип автомобиля, размер колёс и необходимые работы.",
        "seo_title": "Грузовой шиномонтаж — мастерская «Горизонт»",
        "seo_description": "Шиномонтаж для грузовых автомобилей. Набережная, 40.",
        "order": 4,
        "is_published": True,
    },
    {
        # Черновик: публикуется только после подтверждения перечня работ
        # (ТЗ, п. 5.1). Используется для проверки скрытия черновиков.
        "branch_code": "workshop",
        "slug": "surface-grinding",
        "title": "Плоскошлифовальные работы",
        "lead": "Перечень работ уточняется.",
        "description": "",
        "estimate_notes": "",
        "seo_title": "",
        "seo_description": "",
        "order": 5,
        "is_published": False,
    },
    {
        "branch_code": "hotel",
        "slug": "rooms",
        "title": "Гостиница",
        "lead": "Размещение в гостинице.",
        "description": "",
        "estimate_notes": "Уточнить наличие мест, время заезда и условия размещения.",
        "seo_title": "Гостиница — «Горизонт»",
        "seo_description": "Размещение в гостинице. Угданский проезд, 76.",
        "order": 1,
        "is_published": True,
    },
    {
        "branch_code": "hotel",
        "slug": "bath",
        "title": "Баня",
        "lead": "Баня на территории.",
        "description": "",
        "estimate_notes": "Согласовать время посещения и условия.",
        "seo_title": "Баня — «Горизонт»",
        "seo_description": "Баня на территории. Угданский проезд, 76.",
        "order": 2,
        "is_published": True,
    },
    {
        "branch_code": "hotel",
        "slug": "truck-parking",
        "title": "Стоянка грузовиков",
        "lead": "Стоянка для грузовых автомобилей.",
        "description": "",
        "estimate_notes": (
            "Уточнить условия стоянки, принимаемые автомобили и порядок заезда."
        ),
        "seo_title": "Стоянка грузовиков — «Горизонт»",
        "seo_description": "Стоянка для грузовых автомобилей. Угданский проезд, 76.",
        "order": 3,
        "is_published": True,
    },
    {
        "branch_code": "hotel",
        "slug": "repairs",
        "title": "Мелкосрочный ремонт",
        "lead": "Мелкосрочный ремонт.",
        "description": "",
        "estimate_notes": "Уточнить виды работ и способ согласования.",
        "seo_title": "Мелкосрочный ремонт — «Горизонт»",
        "seo_description": "Мелкосрочный ремонт. Угданский проезд, 76.",
        "order": 4,
        "is_published": True,
    },
]


def seed_confirmed_data(apps, schema_editor):
    Branch = apps.get_model("website", "Branch")
    Service = apps.get_model("website", "Service")

    for branch_data in BRANCHES:
        Branch.objects.update_or_create(
            code=branch_data["code"], defaults=branch_data
        )

    for service_data in SERVICES:
        branch = Branch.objects.get(code=service_data["branch_code"])
        defaults = {
            key: value
            for key, value in service_data.items()
            if key not in {"branch_code", "slug"}
        }
        Service.objects.update_or_create(
            branch=branch, slug=service_data["slug"], defaults=defaults
        )


def unseed_confirmed_data(apps, schema_editor):
    Branch = apps.get_model("website", "Branch")
    Service = apps.get_model("website", "Service")

    Service.objects.filter(
        branch__code__in=[branch["code"] for branch in BRANCHES]
    ).delete()
    Branch.objects.filter(code__in=[branch["code"] for branch in BRANCHES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_confirmed_data, unseed_confirmed_data),
    ]
