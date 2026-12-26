"""Django settings for the Xmas 2026 cosplay event backend."""

import os
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CORS_ALLOWED_ORIGINS=(list, ["http://localhost:3000"]),
    CSRF_TRUSTED_ORIGINS=(list, ["http://localhost:3000"]),
)
# Local хөгжүүлэлтэд backend/.env-ийг уншина (overwrite=True: autoreload үед хуучин утга үлдэхгүй).
# Docker/production-д DJANGO_ENV_FILE="" өгч зөвхөн орчны хувьсагчаас (compose env_file) уншина.
_env_file = os.environ.get("DJANGO_ENV_FILE", str(BASE_DIR / ".env"))
if _env_file and os.path.exists(_env_file):
    environ.Env.read_env(_env_file, overwrite=True)

SECRET_KEY = env("SECRET_KEY")
DEBUG = env("DEBUG")
# "backend" — Docker сүлжээн дотроос frontend (Next server) өдөрлөгийн мэдээллийг шууд уншдаг хост
# (frontend/src/lib/eventServer.ts, BACKEND_URL=http://backend:8000). Гаднаас зөвхөн nginx-ээр хүрнэ.
ALLOWED_HOSTS = [*env("ALLOWED_HOSTS"), "backend"]

# Сайт tsahirmaa-haru.com/xmas2026 доор ажиллах тул бүх URL энэ угтвартай.
URL_PREFIX = env("URL_PREFIX", default="xmas2026/")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "apps.accounts",
    "apps.events",
    "apps.contest",
    "apps.tickets",
    "apps.payments",
    "apps.staff",
]

MIDDLEWARE = [
    "config.middleware.RealIpMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {"default": env.db("DATABASE_URL")}

AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["apps.accounts.backends.EmailOrPhoneBackend"]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "mn"
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Asia/Ulaanbaatar"
USE_I18N = True
USE_TZ = True

STATIC_URL = f"/{URL_PREFIX}static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Тэмцээний ая, зохиол. Нийтэд үйлчлэхгүй — зөвхөн эрхтэй хэрэглэгч API-аар татна.
MEDIA_ROOT = env("MEDIA_ROOT", default=str(BASE_DIR / "media"))
# True бол татах файлыг nginx дамжуулна (X-Accel-Redirect → internal /<prefix>protected-media/).
# docker-compose-д асаалттай; local-д Django өөрөө stream хийнэ.
MEDIA_X_ACCEL = env.bool("MEDIA_X_ACCEL", default=False)
# nginx (өөр хэрэглэгч) уншиж чадахаар.
FILE_UPLOAD_PERMISSIONS = 0o644
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o755
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/hour",
        # OTP илгээх (бүртгэл, нууц үг сэргээх), шалгах — IP тус бүрээр.
        # Хүлээн авагч (имэйл/утас) тус бүрийн хязгаар apps/accounts/otp.py-д.
        "otp_request": "20/hour",
        "otp_confirm": "30/hour",
        # Нэвтрэхгүйгээр захиалах — IP тус бүрээр (тасалбарын үлдэгдлийг хуурамч захиалгаар түгжихээс сэргийлнэ).
        "guest_order": "30/hour",
    },
    # IP-г зөвхөн REMOTE_ADDR-ээс (RealIpMiddleware X-Real-IP-ээр тавьсан) авна. X-Forwarded-For-т итгэхгүй.
    "NUM_PROXIES": 0,
}

# Throttle-ийн тоолуурыг gunicorn-ийн бүх worker хооронд хуваалцахын тулд DB cache (createcachetable).
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "django_cache",
    }
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=1),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=14),
    # Token дотор нууц үгийн hash-ийн хэсгийг хадгална: нууц үг солигдмогц хуучин бүх token хүчингүй болно.
    "CHECK_REVOKE_TOKEN": True,
}

CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")
CSRF_TRUSTED_ORIGINS = env("CSRF_TRUSTED_ORIGINS")

# Production (nginx-ийн ард, HTTPS)
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    USE_X_FORWARDED_HOST = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"
    # HTTP→HTTPS redirect болон HSTS толгойг nginx тавина.
    SILENCED_SYSTEM_CHECKS = ["security.W004", "security.W008"]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}

# /api/health/-ийн дэлгэрэнгүй шалгалтыг харах токен. Хоосон бол дэлгэрэнгүй хэнд ч харагдахгүй.
HEALTH_TOKEN = env("HEALTH_TOKEN", default="")

# Админы өөрчлөлтийг сайтад шууд харуулах (apps/events/live.py). Хоосон бол зөвхөн хувилбарыг шинэчилнэ.
# docker-compose: http://frontend:3000/xmas2026/internal/revalidate. nginx энэ замыг гаднаас хаадаг.
FRONTEND_REVALIDATE_URL = env("FRONTEND_REVALIDATE_URL", default="")
# Заавал биш: тохируулбал frontend-ийн REVALIDATE_SECRET-тэй ижил байх ёстой.
REVALIDATE_SECRET = env("REVALIDATE_SECRET", default="")

# Алдааны мониторинг (Sentry). SENTRY_DSN хоосон бол идэвхгүй.
# ERROR түвшний log (OTP/имэйл илгээж чадаагүй, worker-ийн алдаа) болон 500 алдаа Sentry-д очно.
SENTRY_DSN = env("SENTRY_DSN", default="")
if SENTRY_DSN:
    import sentry_sdk

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=env("SENTRY_ENVIRONMENT", default="production"),
        traces_sample_rate=env.float("SENTRY_TRACES_SAMPLE_RATE", default=0.0),
        # Хувийн мэдээлэл, нууц үг, OTP код Sentry-д очихгүй:
        send_default_pii=False,  # IP, cookie, хэрэглэгчийн мэдээлэл
        max_request_body_size="never",  # POST бие (нууц үг, код)
        include_local_variables=False,  # stack trace доторх хувьсагчид (код, QR токен)
    )

# Төлбөр хүлээн авах данс (хэрэглэгчид харуулна, хуулга импортлоход шалгана).
PAYMENT_BANK_NAME = env("PAYMENT_BANK_NAME", default="Худалдаа хөгжлийн банк")
PAYMENT_ACCOUNT_NUMBER = env("PAYMENT_ACCOUNT_NUMBER", default="")
PAYMENT_ACCOUNT_HOLDER = env("PAYMENT_ACCOUNT_HOLDER", default="")
# Бусад банкнаас шилжүүлэхэд хэрэгтэй IBAN (сайт дээр харуулна).
PAYMENT_IBAN = env("PAYMENT_IBAN", default="")

# QPay Merchant V2 (apps/payments/qpay.py). Аль нэг нь хоосон бол QPay сайтад харагдахгүй, зөвхөн дансаар төлнө.
# Sandbox: https://merchant-sandbox.qpay.mn, production: https://merchant.qpay.mn
QPAY_BASE_URL = env("QPAY_BASE_URL", default="")
QPAY_USERNAME = env("QPAY_USERNAME", default="")
QPAY_PASSWORD = env("QPAY_PASSWORD", default="")
QPAY_INVOICE_CODE = env("QPAY_INVOICE_CODE", default="")
# QPay-ээр төлөхөд захиалгын дүн дээр нэмэх хувь (хэрэглэгч төлнө). 0 бол нэмэхгүй.
QPAY_SURCHARGE_PERCENT = Decimal(env("QPAY_SURCHARGE_PERCENT", default="1"))
QPAY_TIMEOUT = env.int("QPAY_TIMEOUT", default=10)

# Тасалбарын QR имэйл. EMAIL_HOST тохируулаагүй бол имэйлийг консол руу хэвлэнэ (local).
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    default="django.core.mail.backends.smtp.EmailBackend" if EMAIL_HOST else "django.core.mail.backends.console.EmailBackend",
)
# Gmail SMTP илгээгчийг өөрийн хаягаар солидог тул анхдагчаар EMAIL_HOST_USER-ийг ашиглана.
# Хоосон бол Gmail хаягаар (Gmail илгээгчийг өөрийн хаягаар сольдог).
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="") or (
    f"Cosplay X-Mas with Tsakhirmaa <{EMAIL_HOST_USER}>" if EMAIL_HOST_USER else "Cosplay X-Mas with Tsakhirmaa <no-reply@tsahirmaa-haru.com>"
)
EMAIL_TIMEOUT = 15
EVENT_ORGANIZER = env("EVENT_ORGANIZER", default="Цахирмаа Хавар НҮТББ")

# Имэйл доторх холбоосын үндсэн хаяг (QR зургийн холбоос г.м.)
SITE_URL = env("SITE_URL", default="https://tsahirmaa-haru.com").rstrip("/")

# Тасалбарын QR-ийг шифрлэх түлхүүр (Fernet, 32 byte base64). Хоосон бол SECRET_KEY-ээс гаргана.
# Production-д тусад нь тогтмол утга өгвөл SECRET_KEY солигдсон ч QR хүчинтэй хэвээр үлдэнэ.
TICKET_QR_KEY = env("TICKET_QR_KEY", default="")

# OTP (бүртгэл баталгаажуулах, нууц үг сэргээх)-ийн хүчинтэй хугацаа (минут).
OTP_TTL_MINUTES = env.int("OTP_TTL_MINUTES", default=env.int("PASSWORD_RESET_OTP_TTL_MINUTES", default=10))
# SMS илгээх API. {phone}, {msg}-ийг URL-encode хийж орлуулна. Хоосон бол SMS-ийг консол руу хэвлэнэ.
# Local (DEBUG) үед анхдагчаар хоосон — туршилтын үеэр санамсаргүй дугаар руу жинхэнэ SMS явахгүй.
SMS_GATEWAY_URL = "http://main.toozaa.mn:8010/auth1/getSms/{phone}/?sms={msg}&call_from=erp"
SMS_API_URL = env("SMS_API_URL", default="" if DEBUG else SMS_GATEWAY_URL)
SMS_TIMEOUT = env.int("SMS_TIMEOUT", default=10)

# Шинэ захиалга энэ хугацаанд (минут) төлөгдөхгүй бол цуцлагдана.
ORDER_TTL_MINUTES = env.int("ORDER_TTL_MINUTES", default=15)
# Дансаар шилжүүлэхийг сонгосон захиалгын хугацаа (цаг) — хуулгаар баталгаажих хүртэл тасалбарыг барина.
UNPAID_ORDER_TTL_HOURS = env.int("UNPAID_ORDER_TTL_HOURS", default=12)
