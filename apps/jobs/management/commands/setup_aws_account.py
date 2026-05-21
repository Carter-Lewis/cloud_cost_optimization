from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Organization
from apps.cloud_accounts.models import (
    AWSAccount,
    AWSCredentialMethod,
    CloudAccount,
    CloudAccountStatus,
)
from apps.cloud_accounts.services.credentials import CredentialService


class Command(BaseCommand):
    help = "Add an AWS account with IAM credentials"

    def add_arguments(self, parser):
        parser.add_argument("--org", required=True, help="Organization slug")
        parser.add_argument("--name", required=True, help="Account display name")
        parser.add_argument("--aws-account-id", required=True, help="12-digit AWS account ID")
        parser.add_argument("--access-key-id", required=True, help="IAM access key ID")
        parser.add_argument("--secret-access-key", required=True, help="IAM secret access key")

    def handle(self, *args, **options):
        try:
            org = Organization.objects.get(slug=options["org"])
        except Organization.DoesNotExist as exc:
            raise CommandError(f"Organization '{options['org']}' not found") from exc

        cloud_account, created = CloudAccount.objects.get_or_create(
            organization=org,
            name=options["name"],
            defaults={"provider": "aws", "status": CloudAccountStatus.ACTIVE},
        )
        if not created:
            cloud_account.status = CloudAccountStatus.ACTIVE
            cloud_account.save(update_fields=["status"])

        svc = CredentialService()
        encrypted = svc.encrypt(
            {
                "access_key_id": options["access_key_id"],
                "secret_access_key": options["secret_access_key"],
            }
        )

        AWSAccount.objects.update_or_create(
            cloud_account=cloud_account,
            defaults={
                "aws_account_id": options["aws_account_id"],
                "credential_method": AWSCredentialMethod.IAM_KEYS,
                "encrypted_credentials": encrypted,
            },
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"✓ AWS account '{options['name']}' saved (cloud account ID: {cloud_account.id})"
            )
        )
