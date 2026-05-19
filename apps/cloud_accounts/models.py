from django.db import models

from apps.core.models import BaseModel


class CloudProvider(models.TextChoices):
    AWS = "aws"
    GCP = "gcp"
    AZURE = "azure"


class CloudAccountStatus(models.TextChoices):
    PENDING = "pending"
    ACTIVE = "active"
    INVALID = "invalid"
    DISABLED = "disabled"


class CloudAccount(BaseModel):
    organization = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.CASCADE,
        related_name="cloud_accounts",
    )
    name = models.CharField(max_length=255)
    provider = models.CharField(max_length=20, choices=CloudProvider.choices)
    status = models.CharField(
        max_length=20,
        choices=CloudAccountStatus.choices,
        default=CloudAccountStatus.PENDING,
    )
    last_validated = models.DateTimeField(null=True, blank=True)
    last_synced = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.name} ({self.provider})"


class AWSCredentialMethod(models.TextChoices):
    IAM_KEYS = "iam_keys"
    ROLE_ARN = "role_arn"


class AWSAccount(BaseModel):
    cloud_account = models.OneToOneField(
        CloudAccount,
        on_delete=models.CASCADE,
        related_name="aws_account",
    )
    aws_account_id = models.CharField(max_length=12)
    credential_method = models.CharField(
        max_length=20,
        choices=AWSCredentialMethod.choices,
    )
    encrypted_credentials = models.BinaryField()

    def __str__(self):
        return f"AWS {self.aws_account_id}"
