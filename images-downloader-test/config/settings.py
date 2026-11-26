import os
from pathlib import Path

# Путь от файла настроек позволяет запускать проект из любого каталога.
BASE_DIR = Path(__file__).resolve().parent.parent

# Учебный запуск прост, но вне отладки требуется собственный секрет.
DEBUG = os.environ.get("DJANGO_DEBUG", "true").lower() in {"1", "true", "yes"}
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "django-insecure-local-development-only")
if not DEBUG and SECRET_KEY == "django-insecure-local-development-only":
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured("Задайте DJANGO_SECRET_KEY при DJANGO_DEBUG=false.")
ALLOWED_HOSTS = [host.strip() for host in os.environ.get(
    "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]"
).split(",") if host.strip()]

INSTALLED_APPS = [
    'django.contrib.staticfiles',
    'images',
    'rest_framework',
    'drf_spectacular',
    'drf_spectacular_sidecar',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

LANGUAGE_CODE = 'ru'

TIME_ZONE = 'Europe/Moscow'

USE_I18N = True

USE_TZ = True

STATIC_URL = 'static/'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Оригиналы выдаёт обработчик, чтобы MIME определялся проверенным форматом.
MEDIA_ROOT = BASE_DIR / 'media'
CSRF_FAILURE_VIEW = 'images.views.csrf_failure'
# Base64 увеличивает объём файла на треть, поэтому JSON нужен запас до 15 МиБ.
DATA_UPLOAD_MAX_MEMORY_SIZE = 15 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 10

REST_FRAMEWORK = {
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_AUTHENTICATION_CLASSES': [],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.AllowAny'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    # Публичному сервису не нужны модели пользователей и сессий.
    'UNAUTHENTICATED_USER': None,
    'EXCEPTION_HANDLER': 'images.exceptions.api_exception_handler',
}
SPECTACULAR_SETTINGS = {
    'TITLE': 'API загрузки картинок',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    # Локальная статика сохраняет Swagger рабочим без доступа к CDN.
    'SWAGGER_UI_DIST': 'SIDECAR',
    'SWAGGER_UI_FAVICON_HREF': 'SIDECAR',
    'SWAGGER_UI_SETTINGS': {'deepLinking': True, 'supportedSubmitMethods': ['post']},
}
