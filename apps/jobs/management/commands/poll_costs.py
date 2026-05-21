from django.core.management.base import BaseCommand, CommandError

from apps.cloud_accounts.models import AWSAccount, CloudAccountStatus
from apps.cost_data.services.aws_poller import AWSCostPoller


class Command(BaseCommand):
    help = "Poll AWS Cost Explorer for one or all active accounts (runs synchronously)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--account-id",
            help="Cloud account UUID to poll (defaults to all active accounts)",
        )
        parser.add_argument(
            "--days",
            type=int,
            default=90,
            help="Number of days of history to fetch (default: 90)",
        )

    def handle(self, *args, **options):
        account_id = options["account_id"]
        days = options["days"]

        if account_id:
            qs = AWSAccount.objects.filter(cloud_account__id=account_id).select_related(
                "cloud_account__organization"
            )
            if not qs.exists():
                raise CommandError(f"No AWS account found with cloud account ID {account_id}")
        else:
            qs = AWSAccount.objects.filter(
                cloud_account__status=CloudAccountStatus.ACTIVE
            ).select_related("cloud_account__organization")
            if not qs.exists():
                raise CommandError(
                    "No active AWS accounts found. " "Add one with: manage.py setup_aws_account"
                )

        poller = AWSCostPoller()
        for aws_account in qs:
            name = aws_account.cloud_account.name
            self.stdout.write(f"Polling {name} ({aws_account.aws_account_id})...")
            try:
                snapshot = poller.poll(aws_account, days_back=days)
                count = snapshot.daily_costs.count()
                self.stdout.write(
                    self.style.SUCCESS(f"  ✓ {name}: {count} daily cost records saved")
                )
            except Exception as exc:
                self.stderr.write(self.style.ERROR(f"  ✗ {name}: {exc}"))
