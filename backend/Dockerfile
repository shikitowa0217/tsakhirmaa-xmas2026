# Django backend (gunicorn)
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    # Docker-д .env файл уншихгүй — зөвхөн compose-ийн орчны хувьсагч.
    DJANGO_ENV_FILE=""

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /bin/uv

WORKDIR /app

# Хамаарлыг тусад нь суулгаж cache ашиглана.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .

RUN useradd --create-home --uid 1000 app \
    && mkdir -p /app/staticfiles /app/media \
    && chown -R app:app /app/staticfiles /app/media \
    && chmod +x /app/docker-entrypoint.sh

ENV PATH="/app/.venv/bin:$PATH"
USER app

EXPOSE 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
# threads: QPay-ийн хариу хүлээж буй хүсэлт бусад хэрэглэгчийн хүсэлтийг саатуулахгүй.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "4", "--timeout", "180", "--access-logfile", "-"]
