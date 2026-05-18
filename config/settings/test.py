from .development import *  # noqa: F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "cloudcost_test",
        "USER": "cloudcost",
        "PASSWORD": "cloudcost",  # pragma: allowlist secret
        "HOST": "localhost",
        "PORT": "5432",
    }
}

CELERY_TASK_ALWAYS_EAGER = True
