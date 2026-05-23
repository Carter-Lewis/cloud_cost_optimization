from django.db import models

from apps.core.models import BaseModel


class SnapshotStatus(models.TextChoices):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETE = "complete"
    FAILED = "failed"


class CostSnapshot(BaseModel):
    cloud_account = models.ForeignKey(
        "cloud_accounts.CloudAccount",
        on_delete=models.CASCADE,
        related_name="cost_snapshots",
    )
    period_start = models.DateField()
    period_end = models.DateField()
    granularity = models.CharField(max_length=10, default="DAILY")
    status = models.CharField(
        max_length=20,
        choices=SnapshotStatus.choices,
        default=SnapshotStatus.PENDING,
    )
    raw_response = models.JSONField(default=dict)
    error_message = models.TextField(blank=True)
    polled_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.cloud_account} {self.period_start}-{self.period_end}"


class DailyCost(BaseModel):
    snapshot = models.ForeignKey(
        CostSnapshot,
        on_delete=models.CASCADE,
        related_name="daily_costs",
    )
    cloud_account = models.ForeignKey(
        "cloud_accounts.CloudAccount",
        on_delete=models.CASCADE,
        related_name="daily_costs",
    )
    date = models.DateField()
    service = models.CharField(max_length=255)
    region = models.CharField(max_length=100, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=6)
    unit = models.CharField(max_length=10, default="USD")
    is_estimated = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(fields=["cloud_account", "date"]),
            models.Index(fields=["cloud_account", "service", "date"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["cloud_account", "date", "service", "region"],
                name="unique_daily_cost",
            )
        ]


class MonthlySummary(BaseModel):
    cloud_account = models.ForeignKey(
        "cloud_accounts.CloudAccount",
        on_delete=models.CASCADE,
        related_name="monthly_summaries",
    )
    year = models.SmallIntegerField()
    month = models.SmallIntegerField()
    total_amount = models.DecimalField(max_digits=14, decimal_places=4)
    by_service = models.JSONField(default=dict)
    by_region = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cloud_account", "year", "month"],
                name="unique_monthly_summary",
            )
        ]


class AnomalySeverity(models.TextChoices):
    WARNING = "warning"
    CRITICAL = "critical"


class CostAnomaly(BaseModel):
    cloud_account = models.ForeignKey(
        "cloud_accounts.CloudAccount",
        on_delete=models.CASCADE,
        related_name="cost_anomalies",
    )
    date = models.DateField()
    service = models.CharField(max_length=255)
    region = models.CharField(max_length=100, blank=True)
    actual_amount = models.DecimalField(max_digits=12, decimal_places=6)
    baseline_amount = models.DecimalField(max_digits=12, decimal_places=6)
    percent_change = models.DecimalField(max_digits=8, decimal_places=2)
    severity = models.CharField(max_length=10, choices=AnomalySeverity.choices)
    is_resolved = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(fields=["cloud_account", "date"]),
            models.Index(fields=["cloud_account", "is_resolved"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["cloud_account", "date", "service", "region"],
                name="unique_cost_anomaly",
            )
        ]

    def __str__(self):
        return f"{self.service} {self.date} +{self.percent_change}% [{self.severity}]"


class BudgetAlert(BaseModel):
    organization = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.CASCADE,
        related_name="budget_alerts",
    )
    cloud_account = models.ForeignKey(
        "cloud_accounts.CloudAccount",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="budget_alerts",
    )
    name = models.CharField(max_length=255)
    threshold_amount = models.DecimalField(max_digits=12, decimal_places=2)
    notification_email = models.EmailField()
    is_active = models.BooleanField(default=True)
