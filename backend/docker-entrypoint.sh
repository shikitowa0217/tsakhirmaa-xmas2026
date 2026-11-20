#!/bin/sh
set -e

# Зөвхөн веб серверийг асаахад migration, static файл бэлдэнэ (scheduler г.м. бусад командад алгасна).
if [ "$1" = "gunicorn" ]; then
  python manage.py migrate --noinput
  python manage.py createcachetable
  python manage.py collectstatic --noinput
fi

exec "$@"
