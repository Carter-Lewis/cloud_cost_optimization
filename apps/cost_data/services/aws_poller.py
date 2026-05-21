from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone

from apps.cloud_accounts.services.credentials import CredentialService
from apps.cost_data.models import CostSnapshot, DailyCost, MonthlySummary, SnapshotStatus


class AWSCostPoller:
    def __init__(self):
        self._credential_service = CredentialService()

    def poll(self, aws_account, days_back: int = 90) -> CostSnapshot:
        cloud_account = aws_account.cloud_account
        end = date.today()

        start = end - timedelta(days=days_back)

        snapshot = CostSnapshot.objects.create(
            cloud_account=cloud_account,
            period_start=start,
            period_end=end,
            status=SnapshotStatus.PROCESSING,
        )

        try:
            session = self._credential_service.get_boto3_session(aws_account)
            ce = session.client("ce", region_name="us-east-1")

            response = ce.get_cost_and_usage(
                TimePeriod={"Start": str(start), "End": str(end)},
                Granularity="DAILY",
                Metrics=["UnblendedCost"],
                GroupBy=[
                    {"Type": "DIMENSION", "Key": "SERVICE"},
                    {"Type": "DIMENSION", "Key": "REGION"},
                ],
            )

            snapshot.raw_response = response
            self._save_daily_costs(snapshot, cloud_account, response)
            self._refresh_monthly_summaries(cloud_account, start, end)

            snapshot.status = SnapshotStatus.COMPLETE

            snapshot.polled_at = timezone.now()
            snapshot.save(update_fields=["raw_response", "status", "polled_at"])

            cloud_account.last_synced = timezone.now()

            cloud_account.save(update_fields=["last_synced"])

        except Exception as exc:
            snapshot.status = SnapshotStatus.FAILED
            snapshot.error_message = str(exc)

            snapshot.save(update_fields=["status", "error_message"])
            raise

        return snapshot

    def _save_daily_costs(self, snapshot, cloud_account, response):
        rows = []
        for result in response.get("ResultsByTime", []):
            date_str = result["TimePeriod"]["Start"]
            for group in result.get("Groups", []):
                service = group["Keys"][0]

                region = group["Keys"][1] if len(group["Keys"]) > 1 else ""
                amount = Decimal(group["Metrics"]["UnblendedCost"]["Amount"])

                rows.append(
                    DailyCost(
                        snapshot=snapshot,
                        cloud_account=cloud_account,
                        date=date_str,
                        service=service,
                        region=region,
                        amount=amount,
                        is_estimated=result.get("Estimated", False),
                    )
                )

        DailyCost.objects.bulk_create(
            rows,
            update_conflicts=True,
            unique_fields=["cloud_account", "date", "service", "region"],
            update_fields=["amount", "is_estimated", "snapshot"],
        )

    def _refresh_monthly_summaries(self, cloud_account, start, end):
        from django.db.models import Sum
        from django.db.models.functions import ExtractMonth, ExtractYear

        daily_qs = DailyCost.objects.filter(
            cloud_account=cloud_account,
            date__gte=start,
            date__lte=end,
        )

        months = (
            daily_qs.annotate(year=ExtractYear("date"), month=ExtractMonth("date"))
            .values("year", "month")
            .distinct()
        )

        for m in months:
            month_qs = daily_qs.filter(
                date__year=m["year"],
                date__month=m["month"],
            )

            total = month_qs.aggregate(t=Sum("amount"))["t"] or Decimal("0")
            by_service = {
                row["service"]: str(row["total"])
                for row in month_qs.values("service").annotate(total=Sum("amount"))
            }

            by_region = {
                row["region"]: str(row["total"])
                for row in month_qs.values("region").annotate(total=Sum("amount"))
            }

            MonthlySummary.objects.update_or_create(
                cloud_account=cloud_account,
                year=m["year"],
                month=m["month"],
                defaults={
                    "total_amount": total,
                    "by_service": by_service,
                    "by_region": by_region,
                },
            )
