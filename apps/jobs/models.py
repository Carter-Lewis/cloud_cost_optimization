from django.db import models

from apps.core.models import BaseModel


class JobStatus(models.TextChoices):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    RETRYING = "retrying"


class JobRun(BaseModel):
    celery_task_id = models.CharField(max_length=255, null=True, blank=True)
    task_name = models.CharField(max_length=255)
    organization = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.CASCADE,
        related_name="job_runs",
    )
    cloud_account = models.ForeignKey(
        "cloud_accounts.CloudAccount",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="job_runs",
    )
    status = models.CharField(
        max_length=20,
        choices=JobStatus.choices,
        default=JobStatus.PENDING,
    )
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    metadata = models.JSONField(default=dict)

    def __str__(self):
        return f"{self.task_name} [{self.status}]"
