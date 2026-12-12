"""
Django settings for the Adehye Herbal Clinic project.

Values that differ between your laptop and a live server (secret key, debug,
allowed hosts) are read from environment variables, with safe local defaults.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Read KEY=value lines from a .env file next to manage.py, if there is one.
# Variables already set in the real environment win over the file.
load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).lower() in ("1", "true", "yes", "on")


# --------------------------------------------------------------------------
# Core security settings
# --------------------------------------------------------------------------
# IMPORTANT: set DJANGO_SECRET_KEY in the environment before deploying.
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-only-insecure-key-change-me-before-deploying-adehye-herbal-clinic",
)
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]

# --------------------------------------------------------------------------
# Applications
# --------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Project apps
    "core",
    "products",
    "orders",
    "appointments",
    "customers",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serves /static/ files itself, since cPanel's Python apps don't.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "adehye.urls"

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
                # Project-wide template data
                "core.context_processors.site_context",
                "orders.context_processors.cart_context",
            ],
        },
    },
]

WSGI_APPLICATION = "adehye.wsgi.application"

# --------------------------------------------------------------------------
# Database – SQLite for now.
# To move to PostgreSQL later, only this block needs to change.
# --------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --------------------------------------------------------------------------
# Localisation – Ghana
# --------------------------------------------------------------------------
LANGUAGE_CODE = "en-gb"
TIME_ZONE = "Africa/Accra"
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------------
# Currency – every price in the system is Ghana Cedis.
# Use the |ghs template filter (core/templatetags/currency.py) to display money.
# --------------------------------------------------------------------------
CURRENCY_CODE = "GHS"
CURRENCY_SYMBOL = "GH₵"

# --------------------------------------------------------------------------
# Static and media files
# --------------------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"  # filled by `collectstatic` on deployment
# Let WhiteNoise serve files straight from the app folders, so the site works
# even when `collectstatic` hasn't been run (e.g. on hosting without a terminal).
WHITENOISE_USE_FINDERS = True

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
SERVE_MEDIA = env_bool("DJANGO_SERVE_MEDIA", True)  # see adehye/urls.py

# Uploaded images larger than this are rejected (bytes).
MAX_UPLOAD_IMAGE_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# --------------------------------------------------------------------------
# Authentication
# --------------------------------------------------------------------------
AUTHENTICATION_BACKENDS = ["customers.backends.EmailOrUsernameBackend"]
LOGIN_URL = "customers:login"
LOGIN_REDIRECT_URL = "customers:dashboard"
LOGOUT_REDIRECT_URL = "core:home"

# --------------------------------------------------------------------------
# Sessions / cart
# --------------------------------------------------------------------------
CART_SESSION_ID = "cart"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14  # two weeks

# --------------------------------------------------------------------------
# Email – printed to the console during development.
# --------------------------------------------------------------------------
EMAIL_BACKEND = os.environ.get("DJANGO_EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", "no-reply@localhost")

# --------------------------------------------------------------------------
# Google reCAPTCHA v2 ("I'm not a robot" checkbox) on the contact form.
# Get real keys at https://www.google.com/recaptcha/admin (choose v2, "I'm not
# a robot" checkbox, and add your domain). The SECRET key must stay private:
# keep it in the environment, never in the code or templates.
#
# While DEBUG is on, Google's public test keys are used: the box always passes
# and shows a "for testing purposes only" notice. With DEBUG off and no keys
# set, the checkbox is switched off (a warning is shown by `manage.py check`).
# --------------------------------------------------------------------------
_RECAPTCHA_TEST_SITE_KEY = "6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI"
_RECAPTCHA_TEST_SECRET_KEY = "6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe"
RECAPTCHA_SITE_KEY = os.environ.get("RECAPTCHA_SITE_KEY") or (_RECAPTCHA_TEST_SITE_KEY if DEBUG else "")
RECAPTCHA_SECRET_KEY = os.environ.get("RECAPTCHA_SECRET_KEY") or (_RECAPTCHA_TEST_SECRET_KEY if DEBUG else "")

# --------------------------------------------------------------------------
# Production hardening (switched on automatically when DEBUG is False)
# --------------------------------------------------------------------------
SESSION_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"  # our pages may not be framed by other sites (Google Maps embeds still work)
SECURE_CONTENT_TYPE_NOSNIFF = True
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "3600"))
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
