# Протокол независимой проверки сайта «Горизонт» — раунд 2

Дата проверки: 16.11.2026, около 11:30 (Asia/Yakutsk).
Проверяющий: qa-verifier (независимо от Lead и его тестов).
Источник требований: horizon75-website-spec-v1.0 (read-only).
Объект: Django-проект в /home/makc/AI_sandbox/HorizonSite, контейнер horizon_web (Docker Compose), предпросмотр http://192.168.1.225:8088/ и http://127.0.0.1:8088/.
Окружение хоста: Python 3.12.3, Django 5.2.19 (.venv), SQLite db.sqlite3. В контейнере: python:3.12-slim (Python 3.12.16), Django 5.2.19, SQLite в томе horizon-data.

Предмет раунда 2 (по заданию Lead):
1) новые серверные адреса /workshop/contacts/, /hotel/contacts/, /robots.txt, /sitemap.xml;
2) живой предпросмотр в Docker на порту 8088 (healthy, migrate при старте, данные в томе);
3) Apache на порту 80 не тронут и не конфликтует с 8088;
4) локальный git-репозиторий (без коммитов) и корректный .gitignore.

## 1. Итог

**PASS. Дефектов не найдено. Задача T2 (task-3) может быть закрыта.**

- Приёмочный скрипт (обновлён, режим --live): 422 проверки, PASS=421, FAIL=0, WARN=1, код выхода 0.
- Живой контейнер на 8088: все требуемые 200/404 подтверждены, контакты и контакты-правила соблюдены, robots.txt и sitemap.xml корректны (13 <loc>, черновика нет).
- Контейнер здоров, переживает restart и force-recreate, данные в named volume сохраняются, migrate при старте проходит без ошибок.
- Apache на :80 не изменён (только 000-default.conf, стандартная страница Ubuntu), 8088 занят только docker-proxy, конфликта нет.
- Git: 0 коммитов, 39 файлов в индексе (Lead проиндексировал), .gitignore закрывает .venv/, .env, db.sqlite3, __pycache__; игнорируемые артефакты не отслеживаются. QA коммитов не делал.
- Единственный WARN — dev-заглушка SECRET_KEY (см. раздел 6), не дефект среза.

Артефакты:
- qa/acceptance_check.py — скрипт приёмки с новыми проверками контактов, robots.txt, sitemap.xml и режимом --live;
- qa/acceptance_output.txt — полный вывод прогона (422 проверки) с живой проверкой контейнера;
- qa/verification.md — этот протокол.

## 2. Методика

1. Обновлённый qa/acceptance_check.py: django.setup() + django.test.Client по развёрнутой БД плюс live-режим (stdlib urllib) по контейнеру; проверки контракта, данных, HTML, контактов, robots.txt, sitemap.xml, админки, миграций, зависимостей.
2. Независимые live-запросы curl/urllib к http://192.168.1.225:8088/ и http://127.0.0.1:8088/ (статусы, заголовки, тела).
3. Docker: docker compose ps/logs/inspect, docker compose config, restart и force-recreate контейнера, повторная проверка данных и статусов, inspect named volume и healthcheck.
4. Хост: manage.py check, manage.py test website, showmigrations, makemigrations --check, pip freeze против requirements.txt, sha256 db.sqlite3.
5. Apache: systemctl, sites-enabled/sites-available, mtimes, поиск ссылок на horizon/8088 в /etc/apache2, apache2ctl -S, HTTP-ответ на :80.
6. Git: git log, git status, git ls-files, git check-ignore, git grep --cached по секретам.

## 3. Фактические результаты

### 3.1. Приёмочный скрипт с живым контейнером

    cd /home/makc/AI_sandbox/HorizonSite
    .venv/bin/python qa/acceptance_check.py --live http://192.168.1.225:8088

Фактический итог (полный вывод — qa/acceptance_output.txt):

    ИТОГО проверок: 422 | PASS=421 FAIL=0 WARN=1
    РЕЗУЛЬТАТ: PASS
    exit code 0

Разбивка по областям:

    AREA       PASS  FAIL  WARN
    ADMIN        7     0     0
    BRANCH      24     0     0
    CONTACTS    14     0     0
    CONTENT     29     0     0
    DATA        39     0     0
    DB           6     0     0
    DEPS         3     0     0
    DRAFT        6     0     0
    HOME         9     0     0
    HOTEL       42     0     0
    HTTP        40     0     0
    LIVE        44     0     0
    MODEL        3     0     0
    OBSERVE      1     0     0
    PROJECT      2     0     0
    ROBOTS       5     0     0
    ROUTING      3     0     0
    SECRETS      4     0     1
    SEO         39     0     0
    SERVICE     44     0     0
    SITEMAP      8     0     0
    URL         25     0     0
    WORKSHOP    24     0     0

Что добавилось к раунду 1: 25 URL-проверок (включая website:contacts, website:robots, website:sitemap), 14 проверок страниц контактов, 5 проверок robots.txt, 8 проверок sitemap.xml, 44 live-проверки контейнера.

### 3.2. Живой HTTP, порт 8088

Статусы через http://192.168.1.225:8088/:

    /                            200  text/html; charset=utf-8
    /workshop/                   200  text/html; charset=utf-8
    /hotel/                      200  text/html; charset=utf-8
    /workshop/machining/         200  text/html; charset=utf-8
    /workshop/boring-welding/    200  text/html; charset=utf-8
    /workshop/welding/           200  text/html; charset=utf-8
    /workshop/truck-tires/       200  text/html; charset=utf-8
    /hotel/rooms/                200  text/html; charset=utf-8
    /hotel/bath/                 200  text/html; charset=utf-8
    /hotel/truck-parking/        200  text/html; charset=utf-8
    /hotel/repairs/              200  text/html; charset=utf-8
    /workshop/contacts/          200  text/html; charset=utf-8
    /hotel/contacts/             200  text/html; charset=utf-8
    /robots.txt                  200  text/plain; charset=utf-8
    /sitemap.xml                 200  application/xml
    /admin/login/                200  text/html; charset=utf-8
    /workshop/surface-grinding/  404
    /hotel/machining/            404
    /workshop/rooms/             404
    /unknown/                    404

Через http://127.0.0.1:8088/ продублированы ключевые статусы: /, /workshop/, /hotel/, /workshop/machining/, /hotel/rooms/, /workshop/contacts/, /hotel/contacts/, /robots.txt, /sitemap.xml, /admin/login/ -> 200; /workshop/surface-grinding/ -> 404.

### 3.3. Страницы контактов

/workshop/contacts/:
- содержит tel:+79248081838 и читаемое «+7 924 808-18-38»;
- содержит «Набережная, 40», адреса гостиницы нет;
- ссылка назад в раздел /workshop/.

/hotel/contacts/:
- нет подстроки tel:, нет номера мастерской, нет подписи «Позвонить»;
- содержит «Угданский проезд, 76», адреса мастерской нет;
- ссылка назад в раздел /hotel/.

Дополнительно: страницы /workshop/ и /hotel/ содержат ссылку на свою страницу контактов; /unknown/contacts/ -> 404.

### 3.4. robots.txt

    status 200, Content-Type: text/plain; charset=utf-8
    User-agent: *
    Disallow: /admin/
    Allow: /

    Sitemap: http://192.168.1.225:8088/sitemap.xml

Проверено: закрыт только /admin/ (других Disallow нет), Sitemap абсолютный с хостом и портом 8088; при запросе через 127.0.0.1:8088 Sitemap корректно формируется с этим хостом (http://127.0.0.1:8088/sitemap.xml) — host-aware поведение ожидаемо.

### 3.5. sitemap.xml

    status 200, Content-Type: application/xml
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" ...>
    13 <loc>:
      http://192.168.1.225:8088/
      http://192.168.1.225:8088/workshop/
      http://192.168.1.225:8088/hotel/
      http://192.168.1.225:8088/workshop/contacts/
      http://192.168.1.225:8088/hotel/contacts/
      http://192.168.1.225:8088/workshop/machining/
      http://192.168.1.225:8088/hotel/rooms/
      http://192.168.1.225:8088/workshop/boring-welding/
      http://192.168.1.225:8088/hotel/bath/
      http://192.168.1.225:8088/workshop/welding/
      http://192.168.1.225:8088/hotel/truck-parking/
      http://192.168.1.225:8088/workshop/truck-tires/
      http://192.168.1.225:8088/hotel/repairs/

Проверено: XML разбирается; ровно 13 адресов, все ожидаемые; черновика surface-grinding нет; ни один черновик из БД не попал в карту; адреса абсолютные, без дубликатов; у 8 услуг есть lastmod (2026-11-16); changefreq/priority заданы в sitemaps.py. Карта строится через django.contrib.sitemaps, домен берётся из текущего хоста запроса.

### 3.6. Контейнер horizon_web

    docker compose ps:
    horizon_web  horizonsite-web  Up (healthy)  0.0.0.0:8088->8000/tcp
    docker compose config --quiet: OK
    образ: horizonsite-web:latest, ~150 MB, python:3.12-slim
    тома: volume horizonsite_horizon-data -> /app/data

Внутри контейнера:
    Python 3.12.16; Django 5.2.19;
    pip freeze: asgiref==3.13.0, Django==5.2.19, sqlparse==0.6.1 (совпадает с requirements.txt);
    SQLITE_NAME=data/db.sqlite3, DJANGO_DEBUG=1, DJANGO_ALLOWED_HOSTS=192.168.1.225,localhost,127.0.0.1;
    /app/data/db.sqlite3 — 155648 байт в named volume;
    данные: branches 2, published 8, drafts 1 (surface-grinding), телефон мастерской +79248081838, телефон гостиницы пуст.

Журнал при старте (docker compose logs web):
    Operations to perform:
      Apply all migrations: admin, auth, contenttypes, sessions, website
    Running migrations:
      No migrations to apply.
    System check identified no issues (0 silenced).
    Starting development server at http://0.0.0.0:8000/

Рестарт и сохранность данных:
    docker compose restart web -> health healthy;
    журнал: "No migrations to apply", "System check identified no issues";
    данные после рестарта: branches 2, published 8, drafts 1, phone +79248081838; /workshop/contacts/ -> 200.
    docker compose up -d --force-recreate -> контейнер пересоздан (ID изменился), health healthy,
    том horizonsite_horizon-data тот же, данные на месте (branches 2, published 8, draft surface-grinding);
    журнал: "No migrations to apply", "System check identified no issues";
    статусы после пересоздания: /, /workshop/, /hotel/, услуги, контакты, robots.txt, sitemap.xml, /admin/login/ -> 200; черновик и чужая база -> 404.

Healthcheck:
    docker inspect: status=healthy, failing=0, log_entries=5, last_exit=0;
    healthcheck из docker-compose.yml обращается к http://127.0.0.1:8000/ внутри контейнера.

### 3.7. Хост

    python manage.py check                  -> System check identified no issues (0 silenced)
    python manage.py test website           -> Ran 24 tests, OK
    python manage.py makemigrations --check --dry-run -> No changes detected
    python manage.py showmigrations website -> [X] 0001_initial, [X] 0002_confirmed_seed
    pip freeze (после сортировки) = requirements.txt: asgiref==3.13.0, Django==5.2.19, sqlparse==0.6.1
    sha256 db.sqlite3 = b4772bcc6308a0bf9d241b869c71093375b3a699331a4a642ad5608c87201663
      (совпадает с раундом 1 — рабочая БД не изменялась)

### 3.8. Apache на порту 80 (не тронут)

    systemctl is-active apache2 -> active
    /etc/apache2/sites-enabled/: только 000-default.conf -> ../sites-available/000-default.conf
    /etc/apache2/sites-available/: только 000-default.conf и default-ssl.conf (оба от 2024-03-18)
    Файлы под /etc/apache2, изменённые сегодня (2026-11-16): нет
    Ссылок на horizon/8088/8000 в конфигах Apache: нет
    apache2ctl -S: единственный VirtualHost *:80, Main DocumentRoot /var/www/html
    http://127.0.0.1/ -> 200, "Apache2 Ubuntu Default Page: It works"

Порты:
    *:80 — Apache (стандартный vhost);
    0.0.0.0:8088 и [::]:8088 — docker-proxy контейнера horizon_web;
    конфликта нет, Apache не слушает 8088; порты 8025/8031 проверкой не занимались и свободны.

### 3.9. Git

    репозиторий инициализирован, коммитов: 0 ("ваша текущая ветка main еще не содержит ни одного коммита");
    в индексе 39 файлов (Lead проиндексировал, коммитов нет; QA коммитов не делал);
    .gitignore закрывает: .venv/, __pycache__/, *.py[cod], .env, .env.* (!.env.example), db.sqlite3, data/, media/, staticfiles/;
    git check-ignore подтверждает: .venv/, .env, db.sqlite3, horizon/__pycache__/x.pyc;
    отслеживаемых игнорируемых артефактов нет (git ls-files не содержит .venv/__pycache__/db.sqlite3/.env);
    untracked-файлов нет;
    в индексе нет реальных секретов (git grep --cached по SECRET_KEY/PASSWORD/TOKEN/API_KEY — только dev-placeholder);
    qa/acceptance_check.py и qa/acceptance_output.txt имеют статус AM (были проиндексированы Lead до правок QA) — ожидаемо, коммитов не делали.

## 4. Соответствие требованиям ТЗ

| Пункт | Проверка | Результат |
| --- | --- | --- |
| §3, контакты направлений | /workshop/contacts/, /hotel/contacts/ открываются напрямую, контакты разделены | PASS |
| §3, robots.txt и sitemap.xml | оба адреса отдают 200, корректные Content-Type | PASS |
| §10.2, sitemap только опубликованные канонические страницы | 13 loc: главная, 2 направления, 2 контакта, 8 опубликованных услуг; черновик отсутствует | PASS |
| §10.2, robots не является защитой доступа | /admin/ закрыт Disallow, но админка по-прежнему требует авторизации (/admin/ -> 302, /admin/login/ -> 200) | PASS |
| §12 AC-05 (прямые URL) | все новые и старые адреса открываются напрямую в живом контейнере | PASS |
| §12 AC-06/AC-07 (разделение контактов) | контакты мастерской только на её страницах; у гостиницы нет tel: и номера мастерской; проверено и на live | PASS |
| §12 AC-13 (черновики) | черновик не выводится и не попадает в sitemap | PASS |
| §9 (DevStand/предпросмотр) | контейнер healthy, migrate при старте, данные в named volume, переживает restart/recreate | PASS |
| §9 (production-конфигурация) | не входит в этот раунд: контейнер — dev-предпросмотр (DEBUG=1, runserver), production PostgreSQL/Nginx/Gunicorn не разворачивались | вне объёма |

## 5. Дефекты

Не найдено. Список для возврата Lead пуст.

## 6. Предупреждения и наблюдения

WARN (не дефект):
- SEC-02: SECRET_KEY в settings.py — dev-заглушка, в docker-compose.yml — fallback dev-container-insecure-key-change-me. Для DevStand допустимо; перед production задать DJANGO_SECRET_KEY в окружении. DEBUG=1 — только для предпросмотра.

OBS (наблюдения, не дефекты):
- Канонические ссылки rel="canonical", meta robots и OG-мета в шаблонах отсутствуют. В этом раунде они не заявлены (задача — robots/sitemap/контакты/контейнер), но для §10.2 ТЗ это остаётся следующим проходом.
- index.html и desktop.html в корне репозитория — внешние макеты дизайна; README это фиксирует, Django их не отдаёт (/index.html -> 404), в .dockerignore исключены из образа. Решить, оставлять ли их в репозитории.
- Live sitemap/robots строятся от текущего Host: через 192.168.1.225:8088 — с этим хостом, через 127.0.0.1:8088 — с 127.0.0.1. Это ожидаемое поведение; на production за TLS-прокси следует задать корректный Host/CSRF_TRUSTED_ORIGINS.
- Sitemap содержит страницы контактов (2 loc) — соответствует согласованному списку 13 адресов и ТЗ §3.

## 7. Воспроизведение

    cd /home/makc/AI_sandbox/HorizonSite

    # приёмочный скрипт: хост-БД + живой контейнер (exit 0 = PASS)
    .venv/bin/python qa/acceptance_check.py --live http://192.168.1.225:8088
    .venv/bin/python qa/acceptance_check.py --live http://127.0.0.1:8088
    .venv/bin/python qa/acceptance_check.py --strict --live http://192.168.1.225:8088

    # live HTTP
    for u in / /workshop/ /hotel/ /workshop/machining/ /hotel/rooms/ /workshop/contacts/ /hotel/contacts/ /robots.txt /sitemap.xml /admin/login/ /workshop/surface-grinding/ /hotel/machining/ /workshop/rooms/; do
        curl -s -o /dev/null -w "%{http_code} %{content_type} $u\n" "http://192.168.1.225:8088$u"
    done
    curl -s http://192.168.1.225:8088/robots.txt
    curl -s http://192.168.1.225:8088/sitemap.xml | grep -o '<loc>' | wc -l

    # контейнер
    docker compose ps
    docker compose logs web
    docker compose config --quiet
    docker compose restart web
    docker compose up -d --force-recreate
    docker inspect horizon_web --format '{{.State.Health.Status}} {{range .State.Health.Log}}{{.ExitCode}} {{end}}'
    docker compose exec -T web python manage.py shell -c "from website.models import Branch, Service; print(Branch.objects.count(), Service.objects.published().count(), Service.objects.filter(is_published=False).count())"

    # хост
    .venv/bin/python manage.py check
    .venv/bin/python manage.py test website
    .venv/bin/python manage.py makemigrations --check --dry-run
    .venv/bin/python manage.py showmigrations website
    .venv/bin/pip freeze
    sha256sum db.sqlite3

    # Apache
    ls -la /etc/apache2/sites-enabled/ /etc/apache2/sites-available/
    find /etc/apache2 -newermt '2026-11-16 00:00:00' \( -type f -o -type l \) -print
    apache2ctl -S
    curl -s http://127.0.0.1/ | head -3
    ss -ltn | grep -E ':80 |:8088 '

    # git (без коммитов)
    git log --oneline
    git status --short
    git ls-files
    git check-ignore -v .venv/ .env db.sqlite3 horizon/__pycache__/x.pyc

## 8. Ограничения проверки

- Проверялся серверный первый срез и DevStand-предпросмотр; визуальный дизайн, адаптивность в браузере, JavaScript-диалоги, QR-роутер, аналитика, мессенджеры и цены остаются вне среза.
- Контейнер — предпросмотр (DEBUG=1, runserver, публикация 8088), а не production-развёртывание; PostgreSQL, Nginx/Gunicorn, HTTPS и check --deploy не проверялись.
- Аутентифицированный сценарий редактирования в админке не выполнялся (суперпользователя в репозитории нет, рабочая БД не модифицировалась); проверены регистрация моделей, /admin/login/ и доступность раздела.
- Проверка «Apache не изменился» основана на отсутствии файлов, изменённых сегодня под /etc/apache2, единственном default-vhost и стандартной странице Ubuntu; исходных эталонных хешей конфигов до раунда 1 не снималось.
- Git-коммиты не создавались; состояние индекса зафиксировано на момент проверки.

## Приложение. Итог раунда 1 (для истории)

Раунд 1 (16.11.2026, ~10:55): приёмочный скрипт — 314 проверок, PASS=313, FAIL=0, WARN=1 (SECRET_KEY), exit 0; manage.py check — 0 issues; 16/16 тестов; миграции применены; требования = pip freeze; секретов нет; live HTTP на 127.0.0.1:8031 подтвердил статусы, разделение контактов и скрытие черновика; БД не изменялась. Дефектов не было. Подробности — в истории изменений qa/verification.md; полный вывод текущего прогона — qa/acceptance_output.txt.
