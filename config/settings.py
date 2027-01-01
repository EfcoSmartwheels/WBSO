"""Instellingen voor lokale ontwikkeling en expliciet ingerichte productie."""
import os
from datetime import timedelta
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
ENVIRONMENT = os.environ.get('WBSO_ENV', 'development')
if ENVIRONMENT not in {'development', 'production'}:
    raise ImproperlyConfigured('WBSO_ENV moet development of production zijn.')
PRODUCTION = ENVIRONMENT == 'production'
DEBUG = not PRODUCTION and os.environ.get('WBSO_DEBUG', '0') == '1'
SECRET_KEY = os.environ.get('WBSO_SECRET_KEY', '')
if PRODUCTION and (len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 16 or SECRET_KEY.startswith('GENEREER_')):
    raise ImproperlyConfigured('WBSO_SECRET_KEY moet in productie minimaal 50 tekens bevatten.')
if not SECRET_KEY:
    SECRET_KEY = 'alleen-lokale-ontwikkeling-geen-productiesleutel'
ALLOWED_HOSTS = [s.strip() for s in os.environ.get('WBSO_ALLOWED_HOSTS', '127.0.0.1,localhost').split(',') if s.strip()]
if PRODUCTION and (not ALLOWED_HOSTS or '*' in ALLOWED_HOSTS or ALLOWED_HOSTS == ['127.0.0.1','localhost']):
    raise ImproperlyConfigured('Stel WBSO_ALLOWED_HOSTS in op de productiedomeinnaam.')

INSTALLED_APPS = [
    'config.admin_config.WbsoAdminConfig', 'django.contrib.auth',
    'django.contrib.contenttypes', 'django.contrib.sessions', 'django.contrib.messages',
    'django.contrib.staticfiles', 'django_otp', 'django_otp.plugins.otp_totp',
    'axes', 'administratie',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware', 'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware', 'django_otp.middleware.OTPMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'axes.middleware.AxesMiddleware',
]
AUTHENTICATION_BACKENDS = ['axes.backends.AxesStandaloneBackend', 'django.contrib.auth.backends.ModelBackend']
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=30)
AXES_RESET_ON_SUCCESS = True
# Achter nginx bevat REMOTE_ADDR het proxyadres. Nginx overschrijft X-Real-IP.
AXES_CLIENT_IP_CALLABLE = 'config.security.client_ip'
AXES_LOCKOUT_PARAMETERS = ['ip_address', 'username']
AXES_ENABLE_ADMIN = False
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{'BACKEND':'django.template.backends.django.DjangoTemplates', 'DIRS':[BASE_DIR / 'administratie' / 'templates'], 'APP_DIRS':True,
              'OPTIONS':{'context_processors':['django.template.context_processors.request', 'django.contrib.auth.context_processors.auth', 'django.contrib.messages.context_processors.messages']}}]
WSGI_APPLICATION = 'config.wsgi.application'
if PRODUCTION:
    required = ['WBSO_DB_NAME', 'WBSO_DB_USER', 'WBSO_DB_PASSWORD', 'WBSO_DB_HOST', 'WBSO_PRIVATE_ROOT']
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        raise ImproperlyConfigured('Ontbrekende productie-instellingen: ' + ', '.join(missing))
    DATABASES = {'default': {'ENGINE':'django.db.backends.postgresql', 'NAME':os.environ['WBSO_DB_NAME'],
        'USER':os.environ['WBSO_DB_USER'], 'PASSWORD':os.environ['WBSO_DB_PASSWORD'],
        'HOST':os.environ['WBSO_DB_HOST'], 'PORT':os.environ.get('WBSO_DB_PORT','5432'), 'CONN_MAX_AGE':60}}
else:
    DATABASES = {'default': {'ENGINE':'django.db.backends.sqlite3', 'NAME':os.environ.get('WBSO_DEV_DB', BASE_DIR / 'db.sqlite3')}}
AUTH_PASSWORD_VALIDATORS = [
    {'NAME':'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS':{'min_length':12}},
    {'NAME':'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME':'django.contrib.auth.password_validation.NumericPasswordValidator'},
]
LANGUAGE_CODE = 'nl'
TIME_ZONE = 'Europe/Amsterdam'
USE_I18N = True
USE_TZ = True
STATIC_URL = '/static/'
STATIC_ROOT = Path(os.environ.get('WBSO_STATIC_ROOT', BASE_DIR / 'staticfiles'))
PRIVATE_ROOT = Path(os.environ.get('WBSO_PRIVATE_ROOT', BASE_DIR / 'private_data'))
if PRODUCTION and (not PRIVATE_ROOT.is_absolute() or PRIVATE_ROOT.resolve() == STATIC_ROOT.resolve() or STATIC_ROOT.resolve() in PRIVATE_ROOT.resolve().parents):
    raise ImproperlyConfigured('Privéopslag moet een absoluut pad buiten de statische webmap zijn.')
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
CSRF_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
DATA_UPLOAD_MAX_MEMORY_SIZE = 22 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
if PRODUCTION:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
# Verplicht in productie; een onbereikbare scanner weigert uploads.
WBSO_CLAMDSCAN = os.environ.get('WBSO_CLAMDSCAN', '/usr/bin/clamdscan')
