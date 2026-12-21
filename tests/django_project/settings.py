SECRET_KEY = "test-only"
DEBUG = True
ALLOWED_HOSTS: list[str] = []
INSTALLED_APPS = [
    "ductly.django",
    "django.contrib.staticfiles",
]
STATIC_URL = "/static/"
ROOT_URLCONF = "tests.django_project.urls"
USE_TZ = True
