# Django settings for prs_api project

import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

# Base directory for the project
BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file(path):
    """Read NAME=value lines from .env without overriding real environment variables."""
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                name, value = line.split('=', 1)
                os.environ.setdefault(name.strip(), value.strip())


def _require(name):
    """Return a secret from the environment, or stop with a clear message."""
    value = os.environ.get(name, '')
    if not value or value.startswith('PASTE_YOUR_'):
        raise ImproperlyConfigured(
            f'{name} is not set. Copy .env.example to .env and put your own value in it (see README).'
        )
    return value


def _list(name, default=''):
    """Read a comma-separated setting, e.g. ALLOWED_HOSTS=example.com,www.example.com"""
    return [part.strip() for part in os.environ.get(name, default).split(',') if part.strip()]


_load_env_file(BASE_DIR / '.env')


# Security settings. Safe by default: debug pages only appear if .env says DEBUG=True
SECRET_KEY = _require('SECRET_KEY')
DEBUG = os.environ.get('DEBUG', 'False').lower() == 'true'
ALLOWED_HOSTS = _list('ALLOWED_HOSTS', 'localhost,127.0.0.1')

if not DEBUG:
    # Force HTTPS outside development
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 3600
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# Installed Django apps and third-party packages
INSTALLED_APPS = [
    'corsheaders',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework_simplejwt',
    'drf_spectacular',
    'prs',
]

# Middleware stack for request processing
MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# The dashboard is served by this app, so no other website needs access unless listed in .env
CORS_ALLOWED_ORIGINS = _list('CORS_ALLOWED_ORIGINS')

# URL configuration
ROOT_URLCONF = 'prs_api.urls'

# Template configuration
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'static'],  # Include static directory for templates
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# WSGI application path
WSGI_APPLICATION = 'prs_api.wsgi.application'

# REST Framework configuration
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_THROTTLE_RATES': {
        'login': '10/min',
        'register': '20/hour',
        'identity': '20/hour',
    },
    # Trust the real connection address. Otherwise a made-up X-Forwarded-For header
    # would dodge the limits. Set this to 1 if the app runs behind one proxy.
    'NUM_PROXIES': int(os.environ.get('NUM_PROXIES', '0')),
}

# The dashboard keeps its token in memory only, so users log in again after this time
SIMPLE_JWT = {'ACCESS_TOKEN_LIFETIME': timedelta(minutes=30)}

# Encryption key 
ENCRYPTION_KEY = _require('ENCRYPTION_KEY')
if len(ENCRYPTION_KEY.encode()) != 32:
    raise ImproperlyConfigured('ENCRYPTION_KEY must be exactly 32 characters (AES-256).')

# Database configuration (SQLite for development)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
        # Take the write lock at the start of a transaction, so two sales cannot both use the last of the stock
        'OPTIONS': {'transaction_mode': 'IMMEDIATE', 'timeout': 20},
    }
}

# Password validation rules
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization settings
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files configuration
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"  # Destination for collectstatic

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
