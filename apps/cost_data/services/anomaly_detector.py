from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Sum

from apps.cost_data.models import AnomalySeverity, CostAnomaly, DailyCost

# Minimum absolute spend to bother flagging (avoids noise on tiny amounts)
_FLOOR_USD = Decimal("5.00")
_BASELINE_DAYS = 14
_WARNING_PCT = Decimal("50")
_CRITICAL_PCT = Decimal("200")


class AnomalyDetector:
    def detect(self, cloud_account, reference_date: date) -> list[CostAnomaly]:
        """
        Compare each service+region pair on reference_date against a rolling
        14-day baseline. Upserts CostAnomaly rows and returns the new/updated ones.
        """
        baseline_start = reference_date - timedelta(days=_BASELINE_DAYS)
        baseline_end = reference_date - timedelta(days=1)

        # Daily totals for each service+region on the reference date
        today_qs = (
            DailyCost.objects.filter(cloud_account=cloud_account, date=reference_date)
            .values("service", "region")
            .annotate(total=Sum("amount"))
        )

        # Rolling average per service+region over the prior 14 days
        baseline_qs = (
            DailyCost.objects.filter(
                cloud_account=cloud_account,
                date__gte=baseline_start,
                date__lte=baseline_end,
            )
            .values("service", "region")
            .annotate(total=Sum("amount"))
        )
        baseline_map = {(row["service"], row["region"]): row["total"] for row in baseline_qs}

        detected = []
        for row in today_qs:
            actual = row["total"]
            if actual < _FLOOR_USD:
                continue

            key = (row["service"], row["region"])
            raw_baseline = baseline_map.get(key, Decimal("0"))
            # Spread over _BASELINE_DAYS to get a daily average
            baseline = raw_baseline / _BASELINE_DAYS if raw_baseline else Decimal("0")

            if baseline == 0:
                # New service with no history — flag only if spend is meaningful
                pct = Decimal("100") if actual >= _FLOOR_USD else Decimal("0")
            else:
                pct = ((actual - baseline) / baseline * 100).quantize(Decimal("0.01"))

            if pct <= _WARNING_PCT:
                continue

            severity = AnomalySeverity.CRITICAL if pct >= _CRITICAL_PCT else AnomalySeverity.WARNING

            anomaly, _ = CostAnomaly.objects.update_or_create(
                cloud_account=cloud_account,
                date=reference_date,
                service=row["service"],
                region=row["region"],
                defaults={
                    "actual_amount": actual,
                    "baseline_amount": baseline,
                    "percent_change": pct,
                    "severity": severity,
                },
            )
            detected.append(anomaly)

        return detected
