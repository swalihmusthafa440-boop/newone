from pathlib import Path
from datetime import timedelta
import os
import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

ENV_PATH = BASE_DIR / 'stationery_backend' / '.env'
IS_PRODUCTION_ENV = bool(os.environ.get('DATABASE_URL') or os.environ.get('RENDER'))
if ENV_PATH.exists():
    load_dotenv(ENV_PATH, override=not IS_PRODUCTION_ENV)


try:
    from decouple import config
except ImportError:
    def config(key, default=None, cast=str):
        val = os.environ.get(key, default)
        if cast and val is not None:
            try:
                return cast(val)
            except:
                return val
        return val


SECRET_KEY = config('SECRET_KEY')

DEBUG = config('DEBUG', default=False, cast=bool)

ALLOWED_HOSTS = [
    host.strip()
    for host in config(
        'ALLOWED_HOSTS',
        default='localhost,127.0.0.1'
    ).split(',')
    if host.strip()
]



INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'products',
    'orders',
    'auth_api',
    'chatbot',
    'whatsapp',
    'cloudinary_storage',
    'cloudinary',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',]

ROOT_URLCONF = 'stationery_backend.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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

WSGI_APPLICATION = 'stationery_backend.wsgi.application'

if os.environ.get('DATABASE_URL'):
    DATABASES = {
        'default': dj_database_url.parse(
            os.environ['DATABASE_URL'],
            conn_max_age=600,
            ssl_require=True
        )
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': config('DB_NAME', default='stationery_db'),
            'USER': config('DB_USER', default='postgres'),
            'PASSWORD': config('DB_PASSWORD', default='swalih@123'),
            'HOST': config('DB_HOST', default='localhost'),
            'PORT': config('DB_PORT', default='5432'),
        }
    }


NEON_DATABASE_URL = config("NEON_DATABASE_URL", default="")

if NEON_DATABASE_URL:
    DATABASES["neon_sync"] = dj_database_url.parse(
        NEON_DATABASE_URL,
        conn_max_age=600,
        ssl_require=True
    )

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True


STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
CLOUDINARY_STORAGE = {
    'CLOUD_NAME': os.environ.get('CLOUDINARY_CLOUD_NAME'),
    'API_KEY': os.environ.get('CLOUDINARY_API_KEY'),
    'API_SECRET': os.environ.get('CLOUDINARY_API_SECRET'),
    'PREFIX': '',
}

if os.getenv("USE_CLOUDINARY", "False").lower() == "true":
    
    STORAGES = {
        "default": {
            "BACKEND": "cloudinary_storage.storage.MediaCloudinaryStorage",
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
else:
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }


MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'




DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOWED_ORIGINS = [
    'http://localhost:5173',
    'http://localhost:3000',
    'http://127.0.0.1:5173',
    'http://127.0.0.1:3000',
    "https://newone-eqw.pages.dev",
    "https://zyrumart.store",
    "https://www.zyrumart.store",
]
CORS_ALLOW_CREDENTIALS = True

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'auth_api.authentication.InvalidatableJWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 50,
    'DEFAULT_THROTTLE_RATES': {
        'forgot_password': '10/min',
        'verify_security_answers': '10/min',
        'reset_password': '10/min',
    },
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(days=7),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=30),
    'AUTH_HEADER_TYPES': ('Bearer',),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': False,
}
GOOGLE_CLIENT_ID = "865804327260-bqh3lni4e36sdmfctuskd0280lahr4k4.apps.googleusercontent.com"
GOOGLE_MAPS_API_KEY = config('GOOGLE_MAPS_API_KEY', default='')


WHATSAPP_ACCESS_TOKEN = os.environ.get(
    "WHATSAPP_ACCESS_TOKEN", "EAAZAtLA8kdGwBSZCgoWinupNFJjQv3GXjiS3u1HPeNfS8avEZCSsKR25rU0FL2rZBsZBLf5tmOjez6eYxCueZAZAJZB9a5VXx2jPIoNoqdEpnv5L8yf9tPrO8RZAcRnHXXITAqXT0Tic67rRHiVrtkIniWSopKSNc2DwXXLZClE9FXhN9JHSZC3Gm4uJCY1rdbXUAZDZD"
)

WHATSAPP_PHONE_NUMBER_ID = os.environ.get(
    "WHATSAPP_PHONE_NUMBER_ID", "1362465503614194"
)

WHATSAPP_ADMIN_NUMBER = os.environ.get(
    "WHATSAPP_ADMIN_NUMBER", "919745507271"
)

WHATSAPP_API_VERSION = os.environ.get(
    "WHATSAPP_API_VERSION", "v23.0"
)

WHATSAPP_ORDER_TEMPLATE_NAME = os.environ.get(
    "WHATSAPP_ORDER_TEMPLATE_NAME",
    "new_order_notification",
)

WHATSAPP_ORDER_TEMPLATE_LANGUAGE = os.environ.get(
    "WHATSAPP_ORDER_TEMPLATE_LANGUAGE",
    "en",
)



VAPID_PUBLIC_KEY = "BHMqtlBT5UmRtAHdBCtzq1YsctjrFzzDCTbWebU2VTPuKj5ZnAsbbQ_x5xo8wLSVeUFkVotKxnYOeGlfoI8v-44"
VAPID_PRIVATE_KEY = "MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgti6CxhAkuVTR81JSa7r1hafjkfXLrV+zpdriR+FzjpGhRANCAARzKrZQU+VJkbQB3QQrc6tWLHLY6xc8wwk21nm1NlUz7io+WZwLG20P8ecaPMC0lXlBZFaLSsZ2DnhpX6CPL/uO"
VAPID_ADMIN_EMAIL = "mailto:asimkamal@gmail.com"