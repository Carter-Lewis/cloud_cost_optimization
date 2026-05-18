from .base import *  # noqa: F403

DEBUG = True
SECRET_KEY = "dev-secret-key-not-for-production"  # noqa: S105  # pragma: allowlist secret
ALLOWED_HOSTS = ["*"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "cloudcost",
        "USER": "cloudcost",
        "PASSWORD": "cloudcost",  # pragma: allowlist secret
        "HOST": "localhost",
        "PORT": "5432",
    }
}

CORS_ALLOW_ALL_ORIGINS = True
