# Контракт для вёрстки: первый срез «Горизонт»

Дата: 16.11.2026. Источник — ТЗ v1.0. Срез реализует серверный рендеринг
Django Templates. Имена URL, пути шаблонов и поля контекста ниже — стабильный
интерфейс между backend и вёрсткой; менять их следует осознанно.

## 1. URL

| Имя URL | Шаблон адреса | Аргументы | Назначение |
| --- | --- | --- | --- |
| `website:home` | `/` | — | Выбор направления |
| `website:branch` | `/<branch_code>/` | `branch_code` (`workshop`, `hotel`) | Страница направления |
| `website:service` | `/<branch_code>/<service_slug>/` | `branch_code`, `service_slug` | Страница услуги |
| `website:contacts` | `/<branch_code>/contacts/` | `branch_code` | Контакты базы (запасной вариант без JS) |
| `website:robots` | `/robots.txt` | — | robots.txt (закрыт `/admin/`) |
| `website:sitemap` | `/sitemap.xml` | — | Только опубликованные канонические страницы |

Примеры: `/workshop/`, `/hotel/`, `/workshop/machining/`,
`/hotel/truck-parking/`, `/workshop/contacts/`.

Правила:

- опубликованная услуга открывается по прямой ссылке и при обновлении;
- черновик и услуга чужого направления дают 404;
- `/admin/` — стандартная админка Django;
- слаг услуги и код направления — постоянные; изменение требует
  продуманного перенаправления (следующий проход).

## 2. Шаблоны

| Путь | Назначение | Контекст |
| --- | --- | --- |
| `website/base.html` | Каркас: `<head>`, шапка, `<main>` | блоки `title`, `meta`, `header_extra`, `content` |
| `website/home.html` | Главная: «Чем можем помочь?» и две карточки | `branches` |
| `website/branch.html` | Направление: заголовок, адрес, услуги, контакты | `branch`, `services` |
| `website/service.html` | Услуга: H1, описание, сведения, контакты | `branch`, `service`, `services` |
| `website/contacts.html` | Контакты базы: адрес, телефон при наличии, график, маршрут | `branch` |
| `website/partials/service_list.html` | Список услуг | `services` |
| `website/partials/branch_actions.html` | Кнопки действий (сейчас «Позвонить»; «Как проехать» — при подтверждённой ссылке) | `branch` |
| `website/partials/branch_contacts.html` | Блок контактов | `branch` |

Все шаблоны наследуют `website/base.html`, кроме partials. Блоки:
`title` (title страницы), `meta` (description/OG), `header_extra` (ссылка
«Сменить раздел»), `content`.

## 3. Контекст

### 3.1. Главная (`website:home`)

- `branches` — QuerySet опубликованных `Branch`, порядок `order, pk`.

Поля элемента: `code`, `title`, `heading`, `card_caption`, `summary`,
`address`, `phone`, `phone_display`, `phone_href`, `has_phone`,
`get_absolute_url`, `order`.

На главной телефон намеренно не выводится: единый контакт двух баз
недопустим (ТЗ, п. 4.1).

### 3.2. Направление (`website:branch`)

- `branch` — опубликованный `Branch`;
- `services` — QuerySet опубликованных услуг этого направления, `order, pk`.

Поля `Branch`: `code`, `title`, `heading`, `card_caption`, `summary`,
`address`, `phone`, `phone_display`, `phone_href`, `has_phone`,
`working_hours`, `latitude`, `longitude`, `route_url`, `seo_title`,
`seo_description`, `order`, `is_published`, `get_absolute_url`.

### 3.3. Услуга (`website:service`)

- `branch` — направление услуги (опубликованное);
- `service` — опубликованная `Service`;
- `services` — опубликованные услуги того же направления (для навигации,
  текущая услуга тоже входит).

Поля `Service`: `branch`, `slug`, `title`, `lead`, `description`,
`estimate_notes`, `order`, `seo_title`, `seo_description`,
`is_published`, `updated_at`, `get_absolute_url`.

### 3.4. Контакты (`website:contacts`)

- `branch` — опубликованный `Branch`;

поля те же, что у направления. `tel:` выводится только при заполненном
`branch.phone`; у гостиницы телефона нет.

### 3.5. Служебные адреса

- `website:robots` — `text/plain`, закрывает `/admin/`, ссылается на sitemap;
- `website:sitemap` — XML, только опубликованные страницы: главная, два
  направления, две страницы контактов и опубликованные услуги. Черновики
  и UTM-версии не входят.

## 4. Правила вывода, которые нельзя ломать при вёрстке

1. `tel:` выводится только внутри `{% if branch.phone %}`; у гостиницы
   телефона нет — ни на `/hotel/`, ни на её услугах; номер мастерской
   не подставляется как запасной.
2. `working_hours`, `route_url`, `latitude/longitude` пусты до
   подтверждения — соответствующие блоки и кнопки не рендерятся.
3. Черновики (`is_published=False`) не выводятся в списках и дают 404.
4. На главной нет общего телефона; карточка целиком — ссылка.
5. Цены и мессенджеры в этом срезе отсутствуют; «Стоимость уточняйте»
   и каналы — следующий проход вместе с `PriceItem`/`ContactLink`.
6. Тексты — HTML, а не картинки; H1 один на странице; `title` и
   `meta description` уже подставляются из SEO-полей.
7. Классы `site-header`, `branch-cards`, `branch-card`, `branch`,
   `service`, `branch-actions`, `branch-contacts`, `service-list` —
   стабильные хуки для CSS; разметку можно менять, контракт контекста — нет.

## 5. Отложено на следующий проход

Визуальный дизайн и CSS, нижняя панель действий, диалоги мессенджеров/карт,
QR-роутер, аналитика, цены, фото, предпросмотр черновика, безопасные
редиректы, production-конфигурация (PostgreSQL, Gunicorn/Nginx, HTTPS).
