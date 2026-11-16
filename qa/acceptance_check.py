#!/usr/bin/env python3
"""Независимая приёмка первого среза сайта «Горизонт» (DevStand).

Скрипт проверяет развёрнутую dev-БД db.sqlite3 после миграций и HTTP-ответы
через django.test.Client. Сервер не запускается, база только читается,
файлы проекта не изменяются.

Запуск:
    .venv/bin/python qa/acceptance_check.py
    .venv/bin/python qa/acceptance_check.py --strict   # WARN тоже валит прогон
    .venv/bin/python qa/acceptance_check.py --live http://192.168.1.225:8088

Коды выхода: 0 — все жёсткие проверки PASS; 1 — есть FAIL (или WARN при
--strict), либо проект/БД не готовы к проверке.

Контракт среза (проверяется независимо от реализации):
  - URL-имена website:home («/»), website:branch («/<code>/»),
    website:service («/<code>/<slug>/»);
  - базы workshop («Набережная, 40», +7 924 808-18-38) и hotel
    («Угданский проезд, 76», телефона нет);
  - 8 опубликованных услуг и 1 черновик workshop/surface-grinding;
  - гостиница без выдуманных часов, цен и мессенджеров;
  - контакты двух баз не смешиваются;
  - серверные адреса /<code>/contacts/, /robots.txt, /sitemap.xml;
  - sitemap содержит 13 опубликованных канонических адресов и не содержит черновик.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import os
import re
import sys
import traceback
from collections import Counter
from html import unescape
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Контракт (ТЗ v1.0, разделы 2-5, и согласованный контракт среза)
# ---------------------------------------------------------------------------
CONTRACT_BRANCHES = {
    "workshop": {
        "title": "Мастерская и шиномонтаж",
        "heading": "Токарные и фрезерные работы",
        "address": "Набережная, 40",
        "services": ["machining", "boring-welding", "welding", "truck-tires"],
        "has_phone": True,
    },
    "hotel": {
        "title": "Гостиница и стоянка",
        "heading": "Отдых в пути",
        "address": "Угданский проезд, 76",
        "services": ["rooms", "bath", "truck-parking", "repairs"],
        "has_phone": False,
    },
}
SPEC_SERVICE_TITLES = {
    ("workshop", "machining"): "Токарные и фрезерные работы",
    ("workshop", "boring-welding"): "Наплавка и расточка",
    ("workshop", "welding"): "Сварочные работы",
    ("workshop", "truck-tires"): "Грузовой шиномонтаж",
    ("hotel", "rooms"): "Гостиница",
    ("hotel", "bath"): "Баня",
    ("hotel", "truck-parking"): "Стоянка грузовиков",
    ("hotel", "repairs"): "Мелкосрочный ремонт",
}
# Точные формулировки, закреплённые ТЗ: «Мелкосрочный ремонт» (п. 2)
# и «Стоянка грузовиков» до уточнения (п. 2).
EXACT_TITLE_REQUIRED = {"repairs", "truck-parking"}
DRAFT_BRANCH = "workshop"
DRAFT_SLUG = "surface-grinding"
DRAFT_TITLE = "Плоскошлифовальные работы"
WORKSHOP_PHONE = "+79248081838"
WORKSHOP_PHONE_DIGITS = "79248081838"
PHONE_DIGIT_VARIANTS = (WORKSHOP_PHONE_DIGITS, "8" + WORKSHOP_PHONE_DIGITS[1:])

# ---------------------------------------------------------------------------
# Шаблоны поиска в HTML/тексте
# ---------------------------------------------------------------------------
TEL_WORKSHOP_RE = re.compile(
    r"tel:\+?7[\s\-()]*924[\s\-()]*808[\s\-()]*18[\s\-()]*38", re.IGNORECASE
)
TEL_ANY_RE = re.compile(r"tel:", re.IGNORECASE)
NON_DIGITS_RE = re.compile(r"\D")
TIME_RE = re.compile(r"(?<![0-9])\d{1,2}[:.]\d{2}(?![0-9])")
WEEKDAY_RE = re.compile(
    r"(?<![a-zа-яё])(пн|вт|ср|чт|пт|сб|вс)(?![a-zа-яё])", re.IGNORECASE
)
ROUND_CLOCK_RE = re.compile(r"круглосуточн|24\s*/\s*7", re.IGNORECASE)
PRICE_RE = re.compile(
    r"(?:цена|цены|цену|ценой|стоимость|стоимости|руб\w*|₽)", re.IGNORECASE
)
NEGOTIATION_RE = re.compile(r"уточня\w*|уточнить|согласу\w*", re.IGNORECASE)
MESSENGER_RE = re.compile(
    r"whatsapp|wa\.me|telegram|t\.me/|viber|max\.ru|мессенджер", re.IGNORECASE
)
AMENITY_RE = re.compile(
    r"wi[- ]?fi|вай-?фай|\bдуш\b|\bохрана\b|охраняем|\bотзыв\w*|"
    r"\bзвёзд\w*|\bсертификат\w*|\bгаранти\w*|\bпитание\b|\bзавтрак\w*",
    re.IGNORECASE,
)
STUB_RE = re.compile(
    r"TODO|FIXME|Lorem ipsum|цены скоро|номер добавить|заглушк", re.IGNORECASE
)
H1_RE = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.IGNORECASE | re.DOTALL)
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
LANG_RE = re.compile(r"<html\b[^>]*\blang=\"([^\"]+)\"", re.IGNORECASE)

CONTACT_PATHS = {
    code: "/{0}/contacts/".format(code) for code in CONTRACT_BRANCHES
}
ROBOTS_PATH = "/robots.txt"
SITEMAP_PATH = "/sitemap.xml"
ADMIN_LOGIN_PATH = "/admin/login/"
TEST_HOST = "192.168.1.225:8088"
DRAFT_URL = "/{0}/{1}/".format(DRAFT_BRANCH, DRAFT_SLUG)

HOTEL_PAGES = (
    ["/hotel/", CONTACT_PATHS["hotel"]]
    + ["/hotel/{0}/".format(slug) for slug in CONTRACT_BRANCHES["hotel"]["services"]]
)
WORKSHOP_PAGES = (
    ["/workshop/", CONTACT_PATHS["workshop"]]
    + ["/workshop/{0}/".format(slug) for slug in CONTRACT_BRANCHES["workshop"]["services"]]
)
ALL_PUBLIC_PAGES = (
    ["/", "/workshop/", "/hotel/"]
    + list(CONTACT_PATHS.values())
    + [
        "/{0}/{1}/".format(code, slug)
        for code, branch in CONTRACT_BRANCHES.items()
        for slug in branch["services"]
    ]
)
EXPECTED_SITEMAP_PATHS = sorted(
    ["/", "/workshop/", "/hotel/"]
    + list(CONTACT_PATHS.values())
    + [
        "/{0}/{1}/".format(code, slug)
        for code, branch in CONTRACT_BRANCHES.items()
        for slug in branch["services"]
    ]
)
ALL_WRONG_BRANCH_COMBOS = [
    "/{0}/{1}/".format(code, slug)
    for code in CONTRACT_BRANCHES
    for other_code, other_branch in CONTRACT_BRANCHES.items()
    if other_code != code
    for slug in other_branch["services"]
]


# ---------------------------------------------------------------------------
# Отчёт
# ---------------------------------------------------------------------------
class Reporter:
    def __init__(self, strict: bool = False) -> None:
        self.strict = strict
        self.rows: list[dict[str, str]] = []

    def _emit(self, status: str, cid: str, area: str, desc: str, detail: str = "") -> None:
        detail = re.sub(r"\s+", " ", str(detail)).strip()
        if len(detail) > 240:
            detail = detail[:237] + "..."
        self.rows.append(
            {"status": status, "id": cid, "area": area, "desc": desc, "detail": detail}
        )
        line = "[{0:<4}] {1:<20} {2}: {3}".format(status, cid, area, desc)
        if detail and status != "PASS":
            line += " — " + detail
        print(line)

    def ok(self, cid: str, area: str, desc: str, detail: str = "") -> None:
        self._emit("PASS", cid, area, desc, detail)

    def fail(self, cid: str, area: str, desc: str, detail: str = "") -> None:
        self._emit("FAIL", cid, area, desc, detail)

    def warn(self, cid: str, area: str, desc: str, detail: str = "") -> None:
        self._emit("WARN", cid, area, desc, detail)

    def expect(self, cid: str, area: str, desc: str, condition: bool,
               detail: str = "", level: str = "hard") -> bool:
        if condition:
            self.ok(cid, area, desc, detail)
            return True
        if level == "warn":
            self.warn(cid, area, desc, detail)
        else:
            self.fail(cid, area, desc, detail)
        return False

    def summary(self) -> int:
        counts = Counter(row["status"] for row in self.rows)
        fails = [row for row in self.rows if row["status"] == "FAIL"]
        warns = [row for row in self.rows if row["status"] == "WARN"]
        print()
        print("=" * 78)
        print(
            "ИТОГО проверок: {0} | PASS={1} FAIL={2} WARN={3}".format(
                len(self.rows), counts.get("PASS", 0), len(fails), len(warns)
            )
        )
        if fails:
            print("\nПРОВАЛЫ:")
            for row in fails:
                print("  - {0} ({1}): {2}".format(row["id"], row["area"], row["desc"]))
                if row["detail"]:
                    print("    " + row["detail"])
        if warns:
            print("\nПРЕДУПРЕЖДЕНИЯ (не влияют на код выхода без --strict):")
            for row in warns:
                print("  - {0} ({1}): {2}".format(row["id"], row["area"], row["desc"]))
                if row["detail"]:
                    print("    " + row["detail"])
        effective_fail = bool(fails) or (self.strict and bool(warns))
        print()
        print("РЕЗУЛЬТАТ: " + ("FAIL" if effective_fail else "PASS"))
        return 1 if effective_fail else 0


# ---------------------------------------------------------------------------
# HTML-утилиты
# ---------------------------------------------------------------------------
def normalize_ws(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("\xa0", " ")).strip()


def visible_text(html: str) -> str:
    return normalize_ws(unescape(TAG_RE.sub(" ", html)))


def contains_text(html: str, needle: str) -> bool:
    return normalize_ws(needle) in visible_text(html)


def has_any_workshop_phone(html: str) -> bool:
    """Номер мастерской в любом написании: tel:, текст, цифры."""
    if TEL_WORKSHOP_RE.search(html):
        return True
    digits = NON_DIGITS_RE.sub("", html)
    return any(variant in digits for variant in PHONE_DIGIT_VARIANTS)


def price_violations(text: str) -> list[str]:
    hits: list[str] = []
    for match in PRICE_RE.finditer(text):
        context = text[max(0, match.start() - 40): match.end() + 60]
        if NEGOTIATION_RE.search(context):
            continue
        hits.append(normalize_ws(context))
    return hits


def anchor_inner(html: str, href: str) -> str | None:
    pattern = re.compile(
        r"<a\b[^>]*\bhref=\"" + re.escape(href) + r"\"[^>]*>(.*?)</a>",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(html)
    return match.group(1) if match else None


class Page:
    def __init__(self, client, path: str) -> None:
        self.path = path
        self.response = client.get(path)
        self.status = self.response.status_code
        self.content_type = self.response.headers.get("Content-Type", "")
        self.charset = getattr(self.response, "charset", "") or ""
        self.html = self.response.content.decode("utf-8", "replace")
        self.text = visible_text(self.html)
        self.h1 = [visible_text(item) for item in H1_RE.findall(self.html)]
        title_match = TITLE_RE.search(self.html)
        self.title = visible_text(title_match.group(1)) if title_match else ""

    @property
    def h1_ok(self) -> bool:
        return len(self.h1) == 1 and bool(self.h1[0])


# ---------------------------------------------------------------------------
# Обнаружение настроек и django.setup()
# ---------------------------------------------------------------------------
def detect_settings_module() -> str | None:
    manage_py = BASE_DIR / "manage.py"
    if manage_py.is_file():
        text = manage_py.read_text(encoding="utf-8", errors="replace")
        match = re.search(
            r"DJANGO_SETTINGS_MODULE[^\"'\n]*[\"']([\w.]+)[\"']", text
        )
        if match:
            return match.group(1)
    candidates = sorted(
        path for path in BASE_DIR.glob("*/settings.py")
        if ".venv" not in path.parts
    )
    if len(candidates) == 1:
        return candidates[0].parent.name + ".settings"
    candidates = sorted(
        path for path in BASE_DIR.glob("*/settings/__init__.py")
        if ".venv" not in path.parts
    )
    if len(candidates) == 1:
        return candidates[0].parent.parent.name + ".settings"
    return None


def preflight(rep: Reporter):
    """Возвращает (готово_ли_продолжать, settings, django)."""
    if not (BASE_DIR / "manage.py").is_file():
        rep.fail("PRE-01", "PROJECT", "manage.py найден", "нет файла " + str(BASE_DIR / "manage.py"))
        return False, None, None
    rep.ok("PRE-01", "PROJECT", "manage.py найден", str(BASE_DIR / "manage.py"))

    settings_module = detect_settings_module()
    if not settings_module:
        rep.fail("PRE-02", "PROJECT", "DJANGO_SETTINGS_MODULE определяется",
                 "manage.py без DJANGO_SETTINGS_MODULE и нет */settings.py")
        return False, None, None
    sys.path.insert(0, str(BASE_DIR))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", settings_module)
    try:
        import django
        from django.conf import settings

        django.setup()
        import logging

        logging.disable(logging.CRITICAL)
    except Exception as exc:  # noqa: BLE001
        rep.fail("PRE-02", "PROJECT", "django.setup() выполняется",
                 type(exc).__name__ + ": " + str(exc))
        return False, None, None
    rep.ok("PRE-02", "PROJECT", "django.setup() выполняется",
           "{0}, Django {1}, Python {2}".format(
               settings_module, django.get_version(), sys.version.split()[0]))
    return True, settings, django


# ---------------------------------------------------------------------------
# Проверки
# ---------------------------------------------------------------------------
def check_requirements(rep: Reporter) -> None:
    req_file = BASE_DIR / "requirements.txt"
    if not req_file.is_file():
        rep.fail("PRE-07", "DEPS", "requirements.txt зафиксирован", "файл не найден")
        return
    rep.ok("PRE-07", "DEPS", "requirements.txt зафиксирован", str(req_file))

    mismatches: list[str] = []
    missing: list[str] = []
    unpinned: list[str] = []
    for line in req_file.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "==" not in line:
            unpinned.append(line)
            continue
        name, pinned = (part.strip() for part in line.split("==", 1))
        try:
            installed = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            missing.append(name)
            continue
        if installed != pinned:
            mismatches.append("{0}: pinned {1}, installed {2}".format(name, pinned, installed))
    detail = "; ".join(mismatches + ["не установлено: " + name for name in missing])
    rep.expect("PRE-08", "DEPS", "Установленные версии совпадают с requirements.txt",
               not mismatches and not missing, detail or "все совпадают")
    rep.expect("PRE-09", "DEPS", "Все зависимости зафиксированы точной версией",
               not unpinned, "; ".join(unpinned), level="warn")

    rep.expect("PRE-10", "SECRETS", "Файл .env отсутствует в рабочем каталоге",
               not (BASE_DIR / ".env").exists(), str(BASE_DIR / ".env"))
    rep.expect("PRE-11", "SECRETS", ".env.example присутствует как образец",
               (BASE_DIR / ".env.example").is_file(), str(BASE_DIR / ".env.example"))


def check_secrets(rep: Reporter, settings) -> None:
    secret = str(getattr(settings, "SECRET_KEY", "") or "")
    rep.expect("SEC-01", "SECRETS", "SECRET_KEY непустой", bool(secret), "пустой SECRET_KEY")
    lowered = secret.lower()
    dev_default = ("insecure" in lowered) or ("change-me" in lowered)
    rep.expect("SEC-02", "SECRETS", "Для production SECRET_KEY берётся из окружения",
               not dev_default,
               "DevStand использует dev-заглушку; для production задать DJANGO_SECRET_KEY",
               level="warn")
    gitignore = BASE_DIR / ".gitignore"
    ignored = gitignore.is_file() and any(
        line.strip() == ".env" for line in gitignore.read_text(
            encoding="utf-8", errors="replace").splitlines()
    )
    rep.expect("SEC-03", "SECRETS", ".gitignore исключает .env",
               ignored, "нет правила .env", level="warn")


def check_db_preflight(rep: Reporter, settings) -> bool:
    from django.db import connection

    engine = settings.DATABASES["default"]["ENGINE"]
    name = Path(str(settings.DATABASES["default"]["NAME"]))
    file_exists = name.is_file()
    rep.expect("PRE-03", "DB", "dev-БД db.sqlite3 развёрнута",
               engine.endswith("sqlite3") and name.name == "db.sqlite3" and file_exists
               and file_exists and name.stat().st_size > 0,
               "engine={0}, path={1}, size={2}".format(
                   engine, name, name.stat().st_size if file_exists else "нет файла"))
    try:
        connection.ensure_connection()
        tables = connection.introspection.table_names()
    except Exception as exc:  # noqa: BLE001
        rep.fail("PRE-04", "DB", "БД принимает подключение",
                 type(exc).__name__ + ": " + str(exc))
        return False
    rep.expect("PRE-04", "DB", "БД содержит таблицу django_migrations",
               "django_migrations" in tables, "таблиц: {0}".format(len(tables)))
    if "django_migrations" not in tables:
        return False

    from django.db.migrations.executor import MigrationExecutor

    try:
        executor = MigrationExecutor(connection)
        targets = executor.loader.graph.leaf_nodes()
        plan = executor.migration_plan(targets)
        unapplied = [
            "{0}.{1}".format(migration.app_label, migration.name)
            for migration, backwards in plan
            if not backwards
        ]
    except Exception as exc:  # noqa: BLE001
        rep.fail("PRE-05", "DB", "История миграций согласована",
                 type(exc).__name__ + ": " + str(exc))
        return False
    rep.expect("PRE-05", "DB", "Все миграции применены", not unapplied,
               "неприменённых: {0}".format(len(unapplied))
               + (" (" + ", ".join(unapplied) + ")" if unapplied else ""))

    from django.core.management import call_command

    try:
        call_command("makemigrations", "website", "--check", "--dry-run", verbosity=0)
        models_synced, detail = True, "изменений нет"
    except SystemExit as exc:
        models_synced = not exc.code
        detail = "SystemExit({0}): модели изменены без миграции".format(exc.code)
    except Exception as exc:  # noqa: BLE001
        models_synced, detail = False, type(exc).__name__ + ": " + str(exc)
    rep.expect("PRE-06", "DB", "Модели и миграции согласованы (makemigrations --check)",
               models_synced, detail)

    migration_dir = BASE_DIR / "website" / "migrations"
    files = sorted(migration_dir.glob("[0-9][0-9][0-9][0-9]_*.py"))
    rep.expect("PRE-12", "DB", "Миграции приложения website лежат на диске",
               bool(files), "файлов: {0}".format(len(files)))
    rep.expect("PRE-13", "DB", "Есть initial-миграция и миграция данных",
               len(files) >= 2, "файлы: {0}".format([f.name for f in files]), level="warn")
    return True


def check_urls(rep: Reporter) -> None:
    from django.urls import NoReverseMatch, resolve, reverse

    cases = [
        ("URL-01", "reverse website:home == /", lambda: reverse("website:home"), "/"),
        ("URL-02", "reverse website:branch(workshop) == /workshop/",
         lambda: reverse("website:branch", args=["workshop"]), "/workshop/"),
        ("URL-03", "reverse website:branch(hotel) == /hotel/",
         lambda: reverse("website:branch", args=["hotel"]), "/hotel/"),
        ("URL-04", "reverse website:service(machining)",
         lambda: reverse("website:service", args=["workshop", "machining"]),
         "/workshop/machining/"),
        ("URL-05", "reverse website:service(rooms)",
         lambda: reverse("website:service", args=["hotel", "rooms"]), "/hotel/rooms/"),
        ("URL-06", "reverse website:branch по kwargs branch_code",
         lambda: reverse("website:branch", kwargs={"branch_code": "workshop"}),
         "/workshop/"),
        ("URL-07", "reverse website:service по kwargs branch_code/service_slug",
         lambda: reverse("website:service",
                         kwargs={"branch_code": "hotel", "service_slug": "rooms"}),
         "/hotel/rooms/"),
    ]
    for cid, desc, func, expected in cases:
        try:
            actual = func()
        except NoReverseMatch as exc:
            rep.fail(cid, "URL", desc, "NoReverseMatch: " + str(exc))
            continue
        rep.expect(cid, "URL", desc, actual == expected, "получено {0!r}".format(actual))

    for code, spec in CONTRACT_BRANCHES.items():
        for slug in spec["services"]:
            cid = "URL-S-{0}-{1}".format(code, slug)
            expected = "/{0}/{1}/".format(code, slug)
            try:
                actual = reverse("website:service",
                                 kwargs={"branch_code": code, "service_slug": slug})
            except NoReverseMatch as exc:
                rep.fail(cid, "URL", "reverse услуги {0}".format(expected),
                         "NoReverseMatch: " + str(exc))
                continue
            rep.expect(cid, "URL", "reverse услуги {0}".format(expected),
                       actual == expected, "получено {0!r}".format(actual))

    try:
        match = resolve("/")
        home_name = (match.namespace, match.url_name)
    except Exception as exc:  # noqa: BLE001
        home_name = (None, None)
        rep.fail("URL-08", "URL", "resolve('/') -> website:home",
                 type(exc).__name__ + ": " + str(exc))
    else:
        rep.expect("URL-08", "URL", "resolve('/') -> website:home",
                   home_name == ("website", "home"), "получено {0}".format(home_name))
    try:
        match = resolve("/workshop/machining/")
        service_name = (match.namespace, match.url_name)
    except Exception as exc:  # noqa: BLE001
        service_name = (None, None)
        rep.fail("URL-09", "URL", "resolve('/workshop/machining/') -> website:service",
                 type(exc).__name__ + ": " + str(exc))
    else:
        rep.expect("URL-09", "URL", "resolve('/workshop/machining/') -> website:service",
                   service_name == ("website", "service"),
                   "получено {0}".format(service_name))

    for code in CONTRACT_BRANCHES:
        cid = "URL-C-{0}".format(code)
        expected = CONTACT_PATHS[code]
        try:
            actual = reverse("website:contacts", args=[code])
        except NoReverseMatch as exc:
            rep.fail(cid, "URL", "reverse website:contacts({0})".format(code),
                     "NoReverseMatch: " + str(exc))
        else:
            rep.expect(cid, "URL",
                       "reverse website:contacts({0}) == {1}".format(code, expected),
                       actual == expected, "получено {0!r}".format(actual))
    for cid, name, expected in (
        ("URL-10", "website:robots", ROBOTS_PATH),
        ("URL-11", "website:sitemap", SITEMAP_PATH),
    ):
        try:
            actual = reverse(name)
        except NoReverseMatch as exc:
            rep.fail(cid, "URL", "reverse " + name, "NoReverseMatch: " + str(exc))
        else:
            rep.expect(cid, "URL", "reverse {0} == {1}".format(name, expected),
                       actual == expected, "получено {0!r}".format(actual))
    for expected_name, path in (
        ("contacts", CONTACT_PATHS["workshop"]),
        ("contacts", CONTACT_PATHS["hotel"]),
        ("robots", ROBOTS_PATH),
        ("sitemap", SITEMAP_PATH),
    ):
        cid = "URL-R-{0}-{1}".format(expected_name, path.strip("/").replace("/", "-"))
        try:
            match = resolve(path)
            actual_name = match.url_name
        except Exception as exc:  # noqa: BLE001
            rep.fail(cid, "URL", "resolve({0}) -> {1}".format(path, expected_name),
                     type(exc).__name__ + ": " + str(exc))
        else:
            rep.expect(cid, "URL", "resolve({0}) -> {1}".format(path, expected_name),
                       actual_name == expected_name, "получено {0}".format(actual_name))


def check_db_data(rep: Reporter) -> None:
    from website.models import Branch, Service  # noqa: PLC0415

    branch_fields = {
        "code", "title", "heading", "card_caption", "summary", "address", "phone",
        "working_hours", "latitude", "longitude", "route_url", "seo_title",
        "seo_description", "order", "is_published",
    }
    service_fields = {
        "branch", "slug", "title", "lead", "description", "estimate_notes",
        "order", "seo_title", "seo_description", "is_published",
    }
    actual_branch_fields = {field.name for field in Branch._meta.get_fields()}
    actual_service_fields = {field.name for field in Service._meta.get_fields()}
    rep.expect("DB-01", "MODEL", "website.Branch содержит поля контракта",
               branch_fields <= actual_branch_fields,
               "нет: {0}".format(sorted(branch_fields - actual_branch_fields)))
    rep.expect("DB-02", "MODEL", "website.Service содержит поля контракта",
               service_fields <= actual_service_fields,
               "нет: {0}".format(sorted(service_fields - actual_service_fields)))
    app_ok = True
    try:
        from django.apps import apps  # noqa: PLC0415

        app_ok = apps.is_installed("website")
    except Exception:  # noqa: BLE001
        app_ok = False
    rep.expect("DB-03", "MODEL", "Приложение website зарегистрировано",
               app_ok, "website в INSTALLED_APPS")

    branches = list(Branch.objects.all())
    by_code = {branch.code: branch for branch in branches}
    rep.expect("DB-04", "DATA", "Ровно 2 направления с кодами workshop/hotel",
               len(branches) == 2 and set(by_code) == {"workshop", "hotel"},
               "кодов: {0}".format(sorted(by_code)))
    for code, spec in CONTRACT_BRANCHES.items():
        branch = by_code.get(code)
        if branch is None:
            rep.fail("DB-05-" + code, "DATA", "Направление " + code + " существует",
                     "нет записи")
            continue
        rep.expect("DB-05-" + code, "DATA",
                   "{0}: адрес «{1}»".format(code, spec["address"]),
                   normalize_ws(branch.address) == spec["address"],
                   "в БД: {0!r}".format(branch.address))
        rep.expect("DB-06-" + code, "DATA",
                   "{0}: название «{1}»".format(code, spec["title"]),
                   normalize_ws(branch.title) == spec["title"],
                   "в БД: {0!r}".format(branch.title), level="warn")
        rep.expect("DB-07-" + code, "DATA",
                   "{0}: H1-заголовок «{1}»".format(code, spec["heading"]),
                   normalize_ws(branch.heading) == spec["heading"],
                   "в БД: {0!r}".format(branch.heading), level="warn")
        rep.expect("DB-08-" + code, "DATA",
                   "{0}: подпись на карточке заполнена".format(code),
                   bool(normalize_ws(branch.card_caption)),
                   "в БД: {0!r}".format(branch.card_caption))
        hours = normalize_ws(branch.working_hours or "")
        invented_hours = bool(hours) and bool(
            TIME_RE.search(hours) or WEEKDAY_RE.search(hours) or ROUND_CLOCK_RE.search(hours)
        )
        rep.expect("DB-09-" + code, "DATA",
                   "{0}: в БД нет вымышленных часов работы".format(code),
                   not invented_hours, "working_hours={0!r}".format(branch.working_hours))
        rep.expect("DB-10-" + code, "DATA", "{0}: опубликовано".format(code),
                   branch.is_published is True,
                   "is_published={0}".format(branch.is_published))
        if code == "workshop":
            phone = str(branch.phone or "")
            rep.expect("DB-11", "DATA", "workshop: телефон хранится нормализованно",
                       phone == WORKSHOP_PHONE,
                       "phone={0!r}, ожидалось {1!r}".format(phone, WORKSHOP_PHONE))
        else:
            rep.expect("DB-12", "DATA", "hotel: телефон не заполнен",
                       not str(branch.phone or "").strip(),
                       "phone={0!r}".format(branch.phone))

    services = list(Service.objects.select_related("branch"))
    published = [service for service in services if service.is_published]
    unpublished = [service for service in services if not service.is_published]
    rep.expect("DB-13", "DATA", "8 опубликованных услуг", len(published) == 8,
               "опубликовано: {0}".format(len(published)))

    mapping_ok = True
    mapping_detail: list[str] = []
    for service in services:
        if not service.is_published:
            continue
        expected_branch = None
        for code, spec in CONTRACT_BRANCHES.items():
            if service.slug in spec["services"]:
                expected_branch = code
                break
        if expected_branch is None:
            mapping_ok = False
            mapping_detail.append(
                "лишняя опубликованная услуга {0}/{1}".format(
                    service.branch.code, service.slug))
        elif service.branch.code != expected_branch:
            mapping_ok = False
            mapping_detail.append(
                "{0}: привязана к {1}, ожидалось {2}".format(
                    service.slug, service.branch.code, expected_branch))
    for code, spec in CONTRACT_BRANCHES.items():
        for slug in spec["services"]:
            service = next(
                (item for item in services
                 if item.slug == slug and item.branch.code == code), None)
            if service is None:
                mapping_ok = False
                mapping_detail.append("нет услуги {0}/{1}".format(code, slug))
            elif not service.is_published:
                mapping_ok = False
                mapping_detail.append("услуга {0}/{1} не опубликована".format(code, slug))
    rep.expect("DB-14", "DATA",
               "Все 8 услуг принадлежат правильной базе и опубликованы",
               mapping_ok, "; ".join(mapping_detail))

    for code, spec in CONTRACT_BRANCHES.items():
        for slug in spec["services"]:
            service = next(
                (item for item in services
                 if item.slug == slug and item.branch.code == code), None)
            if service is None:
                continue
            expected_title = SPEC_SERVICE_TITLES[(code, slug)]
            level = "hard" if slug in EXACT_TITLE_REQUIRED else "warn"
            rep.expect("DB-15-{0}-{1}".format(code, slug), "DATA",
                       "{0}/{1}: название «{2}»".format(code, slug, expected_title),
                       normalize_ws(service.title) == expected_title,
                       "в БД: {0!r}".format(service.title), level=level)
            content_ok = bool(normalize_ws(service.lead or "")) or bool(
                normalize_ws(service.description or ""))
            rep.expect("DB-16-{0}-{1}".format(code, slug), "DATA",
                       "{0}/{1}: анонс/описание заполнены".format(code, slug),
                       content_ok, "lead и description пусты", level="warn")

    draft = next(
        (item for item in services
         if item.slug == DRAFT_SLUG and item.branch.code == DRAFT_BRANCH), None)
    rep.expect("DB-17", "DATA", "Черновик workshop/surface-grinding существует",
               draft is not None and not draft.is_published,
               "найден" if draft and not draft.is_published else "не найден или опубликован")
    if draft is not None:
        rep.expect("DB-18", "DATA",
                   "Черновик называется «{0}»".format(DRAFT_TITLE),
                   normalize_ws(draft.title) == DRAFT_TITLE,
                   "в БД: {0!r}".format(draft.title))
        rep.expect("DB-19", "DATA", "Черновик привязан к workshop",
                   draft.branch.code == DRAFT_BRANCH,
                   "branch={0}".format(draft.branch.code))
    extra_drafts = [
        "{0}/{1}".format(item.branch.code, item.slug) for item in unpublished
        if not (item.slug == DRAFT_SLUG and item.branch.code == DRAFT_BRANCH)
    ]
    rep.expect("DB-20", "DATA", "Лишних черновиков сверх surface-grinding нет",
               not extra_drafts, "ещё черновики: {0}".format(extra_drafts), level="warn")

    geo = [
        code for code, branch in by_code.items()
        if branch.latitude is not None or branch.longitude is not None
        or (branch.route_url or "").strip()
    ]
    rep.expect("DB-21", "DATA", "Неподтверждённые координаты/маршрут не опубликованы",
               not geo, "заполнены у: {0}".format(geo), level="warn")
    seo_empty = [
        branch.code for branch in branches
        if not normalize_ws(branch.seo_title or "")
    ]
    rep.expect("DB-22", "DATA", "SEO-title направлений заполнены",
               not seo_empty, "пустые: {0}".format(seo_empty), level="warn")


def check_pages(rep: Reporter, pages: dict[str, Page]) -> None:
    for path in ALL_PUBLIC_PAGES:
        page = pages[path]
        rep.expect("HTTP-" + path, "HTTP", "{0}: ответ 200".format(path),
                   page.status == 200, "status={0}".format(page.status))
        rep.expect("CT-" + path, "HTTP", "{0}: Content-Type text/html".format(path),
                   "text/html" in page.content_type, page.content_type)
        rep.expect("CHARSET-" + path, "HTTP", "{0}: charset=utf-8".format(path),
                   page.charset.lower() == "utf-8", "charset={0}".format(page.charset))
        rep.expect("TITLE-" + path, "SEO", "{0}: <title> заполнен".format(path),
                   bool(page.title), "title={0!r}".format(page.title))
        rep.expect("H1-" + path, "SEO", "{0}: ровно один непустой <h1>".format(path),
                   page.h1_ok, "h1={0}".format(page.h1))
        stub = STUB_RE.search(page.text)
        rep.expect("STUB-" + path, "CONTENT", "{0}: нет служебных заглушек".format(path),
                   stub is None, "найдено: {0}".format(stub.group(0) if stub else ""))
        round_clock = ROUND_CLOCK_RE.search(page.text)
        rep.expect("ROUNDCLOCK-" + path, "CONTENT",
                   "{0}: нет «круглосуточно»/24/7".format(path),
                   round_clock is None,
                   "найдено: {0}".format(round_clock.group(0) if round_clock else ""))
        lang_match = LANG_RE.search(page.html)
        rep.expect("LANG-" + path, "SEO", "{0}: html lang=ru".format(path),
                   bool(lang_match) and lang_match.group(1).lower().startswith("ru"),
                   "lang={0}".format(lang_match.group(1) if lang_match else "нет"),
                   level="warn")

    unknown = Page(CLIENT, "/unknown/")
    rep.expect("HTTP-unknown", "HTTP", "Неизвестный адрес отдаёт 404",
               unknown.status == 404, "status={0}".format(unknown.status))


def check_home(rep: Reporter, page: Page) -> None:
    h1_matches = bool(page.h1) and "чем можем помочь" in page.h1[0].lower()
    rep.expect("HOME-01", "HOME", "Главная: H1 «Чем можем помочь?»",
               h1_matches, "h1={0}".format(page.h1))
    for code, spec in CONTRACT_BRANCHES.items():
        rep.expect("HOME-02-" + code, "HOME",
                   "Главная: адрес «{0}»".format(spec["address"]),
                   contains_text(page.html, spec["address"]),
                   "нет «{0}»".format(spec["address"]))
        href = "/{0}/".format(code)
        inner = anchor_inner(page.html, href)
        card_ok = (
            inner is not None
            and contains_text(inner, spec["address"])
            and contains_text(inner, spec["title"])
        )
        card_text = "" if inner is None else normalize_ws(visible_text(inner))[:120]
        rep.expect("HOME-03-" + code, "HOME",
                   "Главная: карточка {0} целиком является ссылкой {1}".format(code, href),
                   card_ok, "anchor: " + (card_text or "нет"))
        link_count = page.html.count('href="' + href + '"')
        rep.expect("HOME-04-" + code, "HOME",
                   "Главная: ровно одна карточка-ссылка на {0}".format(href),
                   link_count == 1, "вхождений: {0}".format(link_count))
    rep.expect("HOME-05", "HOME",
               "Главная: нет общего телефона (tel: и номер мастерской)",
               not TEL_ANY_RE.search(page.html) and not has_any_workshop_phone(page.html),
               "найден телефон" if has_any_workshop_phone(page.html) else "")
    rep.expect("HOME-06", "HOME", "Главная: карточки ведут в оба раздела",
               'href="/workshop/"' in page.html and 'href="/hotel/"' in page.html)


def check_branch_pages(rep: Reporter, pages: dict[str, Page]) -> None:
    for code, spec in CONTRACT_BRANCHES.items():
        path = "/{0}/".format(code)
        page = pages[path]
        prefix = "BR-" + code
        rep.expect(prefix + "-01", "BRANCH",
                   "{0}: H1 — заголовок направления".format(path),
                   page.h1_ok and contains_text(page.h1[0], spec["heading"]),
                   "h1={0}, ожидалось «{1}»".format(page.h1, spec["heading"]))
        rep.expect(prefix + "-02", "BRANCH",
                   "{0}: адрес «{1}»".format(path, spec["address"]),
                   contains_text(page.html, spec["address"]),
                   "нет «{0}»".format(spec["address"]))
        for slug in spec["services"]:
            href = "/{0}/{1}/".format(code, slug)
            link_count = page.html.count('href="' + href + '"')
            rep.expect(prefix + "-03-" + slug, "BRANCH",
                       "{0}: ссылка на опубликованную услугу {1}".format(path, href),
                       link_count >= 1, "вхождений: {0}".format(link_count))
        other_code = "hotel" if code == "workshop" else "workshop"
        foreign = CONTRACT_BRANCHES[other_code]["address"]
        rep.expect(prefix + "-04", "BRANCH", "{0}: нет адреса чужой базы".format(path),
                   not contains_text(page.html, foreign), "найден «{0}»".format(foreign))
        rep.expect(prefix + "-05", "BRANCH",
                   "{0}: ссылка «Сменить раздел» на /".format(path),
                   "Сменить раздел" in page.text and 'href="/"' in page.html,
                   "нет ссылки")
        contacts_href = CONTACT_PATHS[code]
        rep.expect(prefix + "-15", "BRANCH",
                   "{0}: ссылка на страницу контактов {1}".format(path, contacts_href),
                   'href="{0}"'.format(contacts_href) in page.html,
                   "нет ссылки на контакты")

        if spec["has_phone"]:
            rep.expect(prefix + "-06", "BRANCH",
                       "{0}: tel:+79248081838".format(path),
                       bool(TEL_WORKSHOP_RE.search(page.html)), "tel-ссылки нет")
            rep.expect(prefix + "-07", "BRANCH",
                       "{0}: читаемый номер в тексте".format(path),
                       contains_text(page.html, "+7 924 808-18-38"),
                       "нет «+7 924 808-18-38»", level="warn")
        else:
            rep.expect(prefix + "-08", "BRANCH",
                       "{0}: нет tel: (у гостиницы нет номера)".format(path),
                       not TEL_ANY_RE.search(page.html), "найдена tel-ссылка")
            rep.expect(prefix + "-09", "BRANCH",
                       "{0}: нет номера мастерской".format(path),
                       not has_any_workshop_phone(page.html),
                       "найден номер мастерской")
            rep.expect(prefix + "-10", "BRANCH",
                       "{0}: нет кнопки «Позвонить»".format(path),
                       not re.search(r"\bпозвонить\b", page.text, re.IGNORECASE),
                       "найдена подпись «Позвонить»")
            rep.expect(prefix + "-11", "BRANCH",
                       "{0}: нет кнопки «Как проехать» без ссылки".format(path),
                       not re.search(r"как проехать", page.text, re.IGNORECASE),
                       "найдена подпись «Как проехать»")
            rep.expect(prefix + "-12", "CONTENT",
                       "{0}: формулировка «Стоянка грузовиков»".format(path),
                       contains_text(page.html, "Стоянка грузовиков"),
                       "нет «Стоянка грузовиков»")
            rep.expect(prefix + "-13", "CONTENT",
                       "{0}: формулировка «Мелкосрочный ремонт»".format(path),
                       contains_text(page.html, "Мелкосрочный ремонт"),
                       "нет «Мелкосрочный ремонт»")
            rep.expect(prefix + "-14", "CONTENT",
                       "{0}: нет «тёплой стоянки»".format(path),
                       not re.search(r"т[её]пл\w*\s+стоян|стоян\w*\s+т[её]пл",
                                     page.text, re.IGNORECASE),
                       "найдена «тёплая стоянка»")


def check_hotel_honesty(rep: Reporter, pages: dict[str, Page]) -> None:
    for path in HOTEL_PAGES:
        page = pages[path]
        cid = "HOTEL-" + path
        time_hit = TIME_RE.search(page.text) or WEEKDAY_RE.search(page.text)
        rep.expect(cid + "-hours", "HOTEL",
                   "{0}: нет вымышленных часов работы".format(path),
                   time_hit is None,
                   "найдено: {0}".format(time_hit.group(0) if time_hit else ""))
        violations = price_violations(page.text)
        rep.expect(cid + "-price", "HOTEL",
                   "{0}: нет вымышленных цен".format(path),
                   not violations, "; ".join(violations[:2]))
        messenger = MESSENGER_RE.search(page.html)
        rep.expect(cid + "-msgr", "HOTEL",
                   "{0}: нет мессенджеров".format(path),
                   messenger is None,
                   "найдено: {0}".format(messenger.group(0) if messenger else ""))
        amenity = AMENITY_RE.search(page.text)
        rep.expect(cid + "-amenity", "HOTEL",
                   "{0}: нет выдуманных удобств/гарантий/отзывов".format(path),
                   amenity is None,
                   "найдено: {0}".format(amenity.group(0) if amenity else ""))
        rep.expect(cid + "-addr", "HOTEL",
                   "{0}: адрес «Угданский проезд, 76»".format(path),
                   contains_text(page.html, CONTRACT_BRANCHES["hotel"]["address"]),
                   "нет адреса гостиницы")
        rep.expect(cid + "-foreign", "HOTEL",
                   "{0}: нет адреса мастерской".format(path),
                   not contains_text(page.html, CONTRACT_BRANCHES["workshop"]["address"]),
                   "найден адрес мастерской")
        rep.expect(cid + "-tel", "HOTEL",
                   "{0}: нет tel: и номера мастерской".format(path),
                   not TEL_ANY_RE.search(page.html)
                   and not has_any_workshop_phone(page.html),
                   "найден телефон")


def check_service_pages(rep: Reporter, pages: dict[str, Page]) -> None:
    from website.models import Service  # noqa: PLC0415

    for code, spec in CONTRACT_BRANCHES.items():
        for slug in spec["services"]:
            path = "/{0}/{1}/".format(code, slug)
            page = pages[path]
            cid = "SVC-{0}-{1}".format(code, slug)
            service = Service.objects.filter(branch__code=code, slug=slug).first()
            expected_title = service.title if service else SPEC_SERVICE_TITLES[(code, slug)]
            rep.expect(cid + "-h1", "SERVICE",
                       "{0}: H1 содержит название услуги".format(path),
                       page.h1_ok and contains_text(page.h1[0], expected_title),
                       "h1={0}, title={1!r}".format(page.h1, expected_title))
            rep.expect(cid + "-addr", "SERVICE",
                       "{0}: адрес своей базы «{1}»".format(path, spec["address"]),
                       contains_text(page.html, spec["address"]),
                       "нет адреса базы")
            other_code = "hotel" if code == "workshop" else "workshop"
            foreign = CONTRACT_BRANCHES[other_code]["address"]
            rep.expect(cid + "-foreign", "SERVICE",
                       "{0}: нет адреса чужой базы".format(path),
                       not contains_text(page.html, foreign),
                       "найден «{0}»".format(foreign))
            rep.expect(cid + "-back", "SERVICE",
                       "{0}: ссылка назад в раздел /{1}/".format(path, code),
                       'href="/{0}/"'.format(code) in page.html,
                       "нет ссылки на раздел", level="warn")
            if spec["has_phone"]:
                rep.expect(cid + "-tel", "SERVICE",
                           "{0}: tel:+79248081838".format(path),
                           bool(TEL_WORKSHOP_RE.search(page.html)), "tel-ссылки нет")
            else:
                rep.expect(cid + "-tel", "SERVICE",
                           "{0}: нет tel: и номера мастерской".format(path),
                           not TEL_ANY_RE.search(page.html)
                           and not has_any_workshop_phone(page.html),
                           "найден телефон")
                rep.expect(cid + "-call", "SERVICE",
                           "{0}: нет кнопки «Позвонить»".format(path),
                           not re.search(r"\bпозвонить\b", page.text, re.IGNORECASE),
                           "найдена подпись «Позвонить»")


def check_workshop_honesty(rep: Reporter, pages: dict[str, Page]) -> None:
    for path in WORKSHOP_PAGES:
        page = pages[path]
        cid = "WKS-" + path
        time_hit = TIME_RE.search(page.text) or WEEKDAY_RE.search(page.text)
        rep.expect(cid + "-hours", "WORKSHOP",
                   "{0}: нет вымышленных часов работы".format(path),
                   time_hit is None,
                   "найдено: {0}".format(time_hit.group(0) if time_hit else ""),
                   level="warn")
        violations = price_violations(page.text)
        rep.expect(cid + "-price", "WORKSHOP",
                   "{0}: нет вымышленных цен".format(path),
                   not violations, "; ".join(violations[:2]), level="warn")
        messenger = MESSENGER_RE.search(page.html)
        rep.expect(cid + "-msgr", "WORKSHOP",
                   "{0}: нет мессенджеров".format(path),
                   messenger is None,
                   "найдено: {0}".format(messenger.group(0) if messenger else ""),
                   level="warn")
        rep.expect(cid + "-route", "WORKSHOP",
                   "{0}: нет кнопки «Как проехать» без ссылки".format(path),
                   not re.search(r"как проехать", page.text, re.IGNORECASE),
                   "найдена подпись «Как проехать»", level="warn")


def check_drafts(rep: Reporter, pages: dict[str, Page]) -> None:
    from website.models import Service  # noqa: PLC0415

    draft_url = DRAFT_URL
    draft_page = Page(CLIENT, draft_url)
    rep.expect("DRF-01", "DRAFT",
               "Прямой URL черновика {0} отдаёт 404".format(draft_url),
               draft_page.status == 404, "status={0}".format(draft_page.status))
    workshop_page = pages["/workshop/"]
    rep.expect("DRF-02", "DRAFT",
               "Черновик отсутствует в HTML /workshop/ (slug)",
               DRAFT_SLUG not in workshop_page.html, "найден slug черновика")
    rep.expect("DRF-03", "DRAFT",
               "Черновик отсутствует в списке услуг /workshop/ (название)",
               not contains_text(workshop_page.html, DRAFT_TITLE),
               "найдено название черновика")
    leaked = [path for path, page in pages.items() if DRAFT_SLUG in page.html]
    rep.expect("DRF-04", "DRAFT",
               "Черновик не упоминается ни на одной публичной странице",
               not leaked, "утечка на: {0}".format(leaked))

    unpublished = list(Service.objects.filter(is_published=False))
    rep.expect("DRF-05", "DRAFT", "В БД есть хотя бы один черновик для проверки",
               bool(unpublished), "черновиков нет", level="warn")
    for service in unpublished:
        url = "/{0}/{1}/".format(service.branch.code, service.slug)
        status = Page(CLIENT, url).status
        rep.expect("DRF-06-{0}-{1}".format(service.branch.code, service.slug),
                   "DRAFT", "Черновик {0} отдаёт 404".format(url),
                   status == 404, "status={0}".format(status))


def check_cross_branch(rep: Reporter) -> None:
    mach = Page(CLIENT, "/hotel/machining/")
    rep.expect("X-01", "ROUTING", "/hotel/machining/ отдаёт 404",
               mach.status == 404, "status={0}".format(mach.status))
    rooms = Page(CLIENT, "/workshop/rooms/")
    rep.expect("X-02", "ROUTING", "/workshop/rooms/ отдаёт 404",
               rooms.status == 404, "status={0}".format(rooms.status))
    bad = []
    for path in ALL_WRONG_BRANCH_COMBOS:
        if Page(CLIENT, path).status != 404:
            bad.append(path)
    rep.expect("X-03", "ROUTING", "Услуга чужой базы нигде не открывается",
               not bad, "открываются: {0}".format(bad))


def fetch_with_host(path: str):
    return CLIENT.get(path, headers={"host": TEST_HOST})


def check_contacts(rep: Reporter, pages: dict[str, Page]) -> None:
    for code, spec in CONTRACT_BRANCHES.items():
        path = CONTACT_PATHS[code]
        page = pages[path]
        cid = "CONTACTS-" + code
        rep.expect(cid + "-01", "CONTACTS", "{0}: ответ 200".format(path),
                   page.status == 200, "status={0}".format(page.status))
        rep.expect(cid + "-02", "CONTACTS",
                   "{0}: адрес «{1}»".format(path, spec["address"]),
                   contains_text(page.html, spec["address"]), "нет адреса")
        rep.expect(cid + "-03", "CONTACTS",
                   "{0}: ссылка назад в раздел /{1}/".format(path, code),
                   'href="/{0}/"'.format(code) in page.html, "нет ссылки в раздел")
        other_code = "hotel" if code == "workshop" else "workshop"
        foreign = CONTRACT_BRANCHES[other_code]["address"]
        rep.expect(cid + "-04", "CONTACTS",
                   "{0}: нет адреса чужой базы".format(path),
                   not contains_text(page.html, foreign),
                   "найден «{0}»".format(foreign))
        if spec["has_phone"]:
            rep.expect(cid + "-05", "CONTACTS",
                       "{0}: tel:+79248081838".format(path),
                       bool(TEL_WORKSHOP_RE.search(page.html)), "tel-ссылки нет")
            rep.expect(cid + "-06", "CONTACTS",
                       "{0}: читаемый номер в тексте".format(path),
                       contains_text(page.html, "+7 924 808-18-38"),
                       "нет «+7 924 808-18-38»", level="warn")
        else:
            rep.expect(cid + "-07", "CONTACTS",
                       "{0}: нет tel:".format(path),
                       not TEL_ANY_RE.search(page.html), "найдена tel-ссылка")
            rep.expect(cid + "-08", "CONTACTS",
                       "{0}: нет номера мастерской".format(path),
                       not has_any_workshop_phone(page.html),
                       "найден номер мастерской")
            rep.expect(cid + "-09", "CONTACTS",
                       "{0}: нет кнопки «Позвонить»".format(path),
                       not re.search(r"\bпозвонить\b", page.text, re.IGNORECASE),
                       "найдена подпись «Позвонить»")
    unknown = Page(CLIENT, "/unknown/contacts/")
    rep.expect("CONTACTS-10", "CONTACTS", "/unknown/contacts/ отдаёт 404",
               unknown.status == 404, "status={0}".format(unknown.status))


def check_robots_sitemap(rep: Reporter) -> None:
    import xml.etree.ElementTree as ET  # noqa: PLC0415

    robots = fetch_with_host(ROBOTS_PATH)
    robots_body = robots.content.decode("utf-8", "replace")
    robots_ctype = robots.headers.get("Content-Type", "")
    rep.expect("ROBOTS-01", "ROBOTS", "GET /robots.txt -> 200",
               robots.status_code == 200, "status={0}".format(robots.status_code))
    rep.expect("ROBOTS-02", "ROBOTS", "/robots.txt: Content-Type text/plain",
               robots_ctype.lower().startswith("text/plain"), robots_ctype)
    lines = [line.strip() for line in robots_body.splitlines() if line.strip()]
    rep.expect("ROBOTS-03", "ROBOTS", "/robots.txt: User-agent: *",
               "User-agent: *" in lines, "нет строки User-agent")
    disallow = sorted(line for line in lines if line.lower().startswith("disallow:"))
    rep.expect("ROBOTS-04", "ROBOTS", "/robots.txt: закрыт только /admin/",
               disallow == ["Disallow: /admin/"], "строки: {0}".format(disallow))
    sitemap_lines = [line for line in lines if line.lower().startswith("sitemap:")]
    expected_sitemap = "http://" + TEST_HOST + SITEMAP_PATH
    rep.expect("ROBOTS-05", "ROBOTS",
               "/robots.txt: Sitemap абсолютный с хостом и портом 8088",
               sitemap_lines == ["Sitemap: " + expected_sitemap],
               "строки: {0}".format(sitemap_lines))

    sitemap = fetch_with_host(SITEMAP_PATH)
    sitemap_body = sitemap.content.decode("utf-8", "replace")
    sitemap_ctype = sitemap.headers.get("Content-Type", "")
    rep.expect("SITEMAP-01", "SITEMAP", "GET /sitemap.xml -> 200",
               sitemap.status_code == 200, "status={0}".format(sitemap.status_code))
    rep.expect("SITEMAP-02", "SITEMAP", "/sitemap.xml: Content-Type XML",
               "xml" in sitemap_ctype.lower(), sitemap_ctype)
    try:
        root = ET.fromstring(sitemap_body.encode("utf-8"))
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [loc.text.strip() for loc in root.findall("sm:url/sm:loc", ns) if loc.text]
    except Exception as exc:  # noqa: BLE001
        rep.fail("SITEMAP-03", "SITEMAP", "sitemap.xml разбирается как XML",
                 type(exc).__name__ + ": " + str(exc))
        return
    expected = {"http://" + TEST_HOST + path for path in EXPECTED_SITEMAP_PATHS}
    rep.expect("SITEMAP-03", "SITEMAP", "sitemap.xml: ровно 13 <loc>",
               len(locs) == 13, "loc={0}".format(len(locs)))
    rep.expect("SITEMAP-04", "SITEMAP",
               "sitemap.xml: ожидаемый набор опубликованных адресов",
               set(locs) == expected,
               "отличия: {0}".format(sorted(set(locs) ^ expected)))
    rep.expect("SITEMAP-05", "SITEMAP",
               "sitemap.xml: нет черновика surface-grinding",
               DRAFT_SLUG not in sitemap_body, "черновик в sitemap")
    rep.expect("SITEMAP-06", "SITEMAP",
               "sitemap.xml: все loc абсолютные с хостом и портом 8088",
               all(loc.startswith("http://" + TEST_HOST + "/") for loc in locs),
               "не все loc абсолютные")
    rep.expect("SITEMAP-07", "SITEMAP", "sitemap.xml: адреса не дублируются",
               len(locs) == len(set(locs)), "дубликаты есть")
    unpublished_leaks = []
    try:
        from website.models import Service  # noqa: PLC0415

        unpublished_leaks = [
            "/{0}/{1}/".format(service.branch.code, service.slug)
            for service in Service.objects.filter(is_published=False)
            if "/{0}/{1}/".format(service.branch.code, service.slug) in sitemap_body
        ]
    except Exception:  # noqa: BLE001
        unpublished_leaks = []
    rep.expect("SITEMAP-08", "SITEMAP",
               "sitemap.xml: ни один черновик из БД не попал в карту",
               not unpublished_leaks, "утечка: {0}".format(unpublished_leaks))


def _live_fetch(url: str):
    import urllib.error  # noqa: PLC0415
    import urllib.request  # noqa: PLC0415

    request = urllib.request.Request(url, headers={"User-Agent": "horizon-qa/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, response.headers.get("Content-Type", ""), response.read().decode(
                "utf-8", "replace")
    except urllib.error.HTTPError as exc:
        content_type = exc.headers.get("Content-Type", "") if exc.headers else ""
        return exc.code, content_type, exc.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return 0, "", "{0}: {1}".format(type(exc).__name__, exc)


def check_live(rep: Reporter, base: str) -> None:
    import xml.etree.ElementTree as ET  # noqa: PLC0415

    base = base.rstrip("/")
    rep.ok("LIVE-00", "LIVE", "Базовый URL живой проверки", base)
    for path in ALL_PUBLIC_PAGES + [ROBOTS_PATH, SITEMAP_PATH, ADMIN_LOGIN_PATH]:
        status, content_type, body = _live_fetch(base + path)
        rep.expect("LIVE-HTTP-" + path, "LIVE",
                   "{0}{1}: 200".format(base, path), status == 200,
                   "status={0}".format(status))
    wrong_pages = sorted(
        set([DRAFT_URL, "/hotel/machining/", "/workshop/rooms/"] + ALL_WRONG_BRANCH_COMBOS))
    for path in wrong_pages:
        status, content_type, body = _live_fetch(base + path)
        rep.expect("LIVE-404-" + path, "LIVE",
                   "{0}{1}: 404".format(base, path), status == 404,
                   "status={0}".format(status))

    for code, spec in CONTRACT_BRANCHES.items():
        path = CONTACT_PATHS[code]
        status, content_type, body = _live_fetch(base + path)
        text = visible_text(body)
        cid = "LIVE-CONTACTS-" + code
        rep.expect(cid + "-01", "LIVE", "{0}: ответ 200".format(path),
                   status == 200, "status={0}".format(status))
        rep.expect(cid + "-02", "LIVE",
                   "{0}: адрес «{1}»".format(path, spec["address"]),
                   normalize_ws(spec["address"]) in text, "нет адреса")
        other_code = "hotel" if code == "workshop" else "workshop"
        foreign = CONTRACT_BRANCHES[other_code]["address"]
        rep.expect(cid + "-03", "LIVE", "{0}: нет адреса чужой базы".format(path),
                   normalize_ws(foreign) not in text, "найден чужой адрес")
        if spec["has_phone"]:
            rep.expect(cid + "-04", "LIVE", "{0}: tel:+79248081838".format(path),
                       bool(TEL_WORKSHOP_RE.search(body)), "tel-ссылки нет")
        else:
            rep.expect(cid + "-05", "LIVE",
                       "{0}: нет tel: и номера мастерской".format(path),
                       not TEL_ANY_RE.search(body) and not has_any_workshop_phone(body),
                       "найден телефон")

    status, content_type, body = _live_fetch(base + ROBOTS_PATH)
    rep.expect("LIVE-ROBOTS-01", "LIVE", "live robots.txt: text/plain",
               content_type.lower().startswith("text/plain"), content_type)
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    rep.expect("LIVE-ROBOTS-02", "LIVE", "live robots.txt: Disallow: /admin/",
               "Disallow: /admin/" in lines, "нет строки Disallow")
    expected_sitemap = base + SITEMAP_PATH
    rep.expect("LIVE-ROBOTS-03", "LIVE",
               "live robots.txt: Sitemap = " + expected_sitemap,
               "Sitemap: " + expected_sitemap in lines,
               "строки: {0}".format([line for line in lines
                                     if line.lower().startswith("sitemap:")]))

    status, content_type, body = _live_fetch(base + SITEMAP_PATH)
    rep.expect("LIVE-SITEMAP-01", "LIVE", "live sitemap.xml: XML",
               "xml" in content_type.lower(), content_type)
    try:
        root = ET.fromstring(body.encode("utf-8"))
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [loc.text.strip() for loc in root.findall("sm:url/sm:loc", ns) if loc.text]
    except Exception as exc:  # noqa: BLE001
        rep.fail("LIVE-SITEMAP-02", "LIVE", "live sitemap.xml разбирается как XML",
                 type(exc).__name__ + ": " + str(exc))
        return
    expected = {base + path for path in EXPECTED_SITEMAP_PATHS}
    rep.expect("LIVE-SITEMAP-02", "LIVE", "live sitemap.xml: ровно 13 <loc>",
               len(locs) == 13, "loc={0}".format(len(locs)))
    rep.expect("LIVE-SITEMAP-03", "LIVE", "live sitemap.xml: ожидаемый набор адресов",
               set(locs) == expected,
               "отличия: {0}".format(sorted(set(locs) ^ expected)))
    rep.expect("LIVE-SITEMAP-04", "LIVE", "live sitemap.xml: нет черновика",
               DRAFT_SLUG not in body, "черновик в sitemap")

    status, content_type, home = _live_fetch(base + "/")
    rep.expect("LIVE-HOME-01", "LIVE", "live /: две карточки с адресами",
               "Набережная, 40" in visible_text(home)
               and "Угданский проезд, 76" in visible_text(home)
               and 'href="/workshop/"' in home and 'href="/hotel/"' in home,
               "карточки/адреса не найдены")
    workshop_page = _live_fetch(base + "/workshop/")[2]
    rep.expect("LIVE-WORKSHOP-TEL", "LIVE", "live /workshop/: tel:+79248081838",
               bool(TEL_WORKSHOP_RE.search(workshop_page)), "tel-ссылки нет")
    hotel_page = _live_fetch(base + "/hotel/")[2]
    rep.expect("LIVE-HOTEL-TEL", "LIVE", "live /hotel/: нет tel:",
               not TEL_ANY_RE.search(hotel_page), "найдена tel-ссылка")


def check_admin(rep: Reporter) -> None:
    from django.contrib import admin
    from django.urls import reverse

    from website.models import Branch, Service  # noqa: PLC0415

    rep.expect("ADM-01", "ADMIN", "Branch зарегистрирован в админке",
               Branch in admin.site._registry, "не зарегистрирован")
    rep.expect("ADM-02", "ADMIN", "Service зарегистрирован в админке",
               Service in admin.site._registry, "не зарегистрирован")
    for cid, name in (
        ("ADM-03", "admin:website_branch_changelist"),
        ("ADM-04", "admin:website_service_changelist"),
    ):
        try:
            url = reverse(name)
            ok = True
            detail = url
        except Exception as exc:  # noqa: BLE001
            ok = False
            detail = type(exc).__name__ + ": " + str(exc)
        rep.expect(cid, "ADMIN", "{0} резолвится".format(name), ok, detail)

    login = Page(CLIENT, "/admin/login/")
    rep.expect("ADM-05", "ADMIN", "/admin/login/ доступен (200)",
               login.status == 200, "status={0}".format(login.status))
    rep.expect("ADM-06", "ADMIN", "/admin/login/ содержит форму входа",
               'name="username"' in login.html and "csrfmiddlewaretoken" in login.html,
               "нет полей формы")
    root = Page(CLIENT, "/admin/")
    location = root.response.headers.get("Location", "")
    rep.expect("ADM-07", "ADMIN", "/admin/ требует авторизации (302 на login)",
               root.status in (301, 302) and "login" in location,
               "status={0}, Location={1}".format(root.status, location))


def check_observations(rep: Reporter) -> None:
    if (BASE_DIR / "index.html").is_file():
        served = Page(CLIENT, "/index.html").status
        rep.expect("OBS-01", "OBSERVE",
                   "Корневой index.html (макет) не отдаётся Django",
                   served == 404,
                   "status={0}: файл макета лежит в корне проекта вне приложения".format(served),
                   level="warn")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description="Независимая приёмка среза «Горизонт»")
    parser.add_argument("--strict", action="store_true", help="WARN считать провалом")
    parser.add_argument(
        "--live", metavar="BASE_URL", default="",
        help="дополнительно проверить живой сервер, например http://192.168.1.225:8088")
    args = parser.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass

    rep = Reporter(strict=args.strict)
    print("=" * 78)
    print("Приёмка первого среза сайта «Горизонт» (DevStand)")
    print("Рабочий каталог: " + str(BASE_DIR))
    print("=" * 78)

    ready, settings, django = preflight(rep)
    if not ready or django is None:
        return rep.summary()

    check_requirements(rep)
    check_secrets(rep, settings)
    print("\nDEBUG={0}, ALLOWED_HOSTS={1}".format(
        getattr(settings, "DEBUG", None), getattr(settings, "ALLOWED_HOSTS", None)))
    if not check_db_preflight(rep, settings):
        print("\nБД не готова к проверке: выполните .venv/bin/python manage.py migrate")
        return rep.summary()

    global CLIENT
    from django.test import Client  # noqa: PLC0415

    CLIENT = Client(raise_request_exception=False)  # type: ignore[call-arg]

    allowed = list(getattr(settings, "ALLOWED_HOSTS", []) or [])
    for extra in ("testserver", TEST_HOST):
        if extra not in allowed:
            allowed.append(extra)
    settings.ALLOWED_HOSTS = allowed

    pages: dict[str, Page] = {}

    def fetch(path: str) -> Page:
        if path not in pages:
            pages[path] = Page(CLIENT, path)
        return pages[path]

    print("\n--- Страницы, запрошенные через django.test.Client ---")
    for path in ALL_PUBLIC_PAGES:
        page = fetch(path)
        print("  {0:<28} status={1}".format(path, page.status))

    groups = [
        ("URL-имена", lambda: check_urls(rep)),
        ("Данные БД", lambda: check_db_data(rep)),
        ("Страницы: статусы, title, H1", lambda: check_pages(rep, pages)),
        ("Главная", lambda: check_home(rep, pages["/"])),
        ("Страницы направлений", lambda: check_branch_pages(rep, pages)),
        ("Гостиница: нет выдуманных данных", lambda: check_hotel_honesty(rep, pages)),
        ("Страницы услуг", lambda: check_service_pages(rep, pages)),
        ("Мастерская: advisory-проверки", lambda: check_workshop_honesty(rep, pages)),
        ("Черновики", lambda: check_drafts(rep, pages)),
        ("Маршрутизация чужой базы", lambda: check_cross_branch(rep)),
        ("Страницы контактов", lambda: check_contacts(rep, pages)),
        ("robots.txt и sitemap.xml", lambda: check_robots_sitemap(rep)),
        ("Админка", lambda: check_admin(rep)),
        ("Наблюдения", lambda: check_observations(rep)),
    ]
    for title, func in groups:
        print("\n--- " + title + " ---")
        try:
            func()
        except Exception as exc:  # noqa: BLE001
            rep.fail("CRASH", "GROUP", "Группа «{0}» выполнена без исключения".format(title),
                     type(exc).__name__ + ": " + str(exc) + " | "
                     + traceback.format_exc(limit=2).replace("\n", " ")[:200])

    live_base = (args.live or "").strip().rstrip("/")
    if live_base:
        print("\n--- Живой HTTP: " + live_base + " ---")
        try:
            check_live(rep, live_base)
        except Exception as exc:  # noqa: BLE001
            rep.fail("LIVE-CRASH", "LIVE", "Живая проверка выполнена без исключения",
                     type(exc).__name__ + ": " + str(exc) + " | "
                     + traceback.format_exc(limit=2).replace("\n", " ")[:200])
    return rep.summary()


CLIENT = None

if __name__ == "__main__":
    sys.exit(main())
