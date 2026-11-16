#!/bin/sh
set -eu

# Миграции и подтверждённые данные выполняются при каждом старте контейнера.
python manage.py migrate --noinput

# Необязательный суперпользователь для предпросмотра админки:
# задайте DJANGO_SUPERUSER_USERNAME/PASSWORD/EMAIL в окружении.
if [ -n "${DJANGO_SUPERUSER_USERNAME:-}" ] && [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
    python manage.py createsuperuser --noinput || true
fi

exec "$@"
