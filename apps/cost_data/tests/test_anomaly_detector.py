from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.cost_data.models import AnomalySeverity, CostAnomaly, DailyCost
from apps.cost_data.services.anomaly_detector import AnomalyDetector


@pytest.fixture
def org(db):
    from apps.accounts.models import Organization, User

    user = User.objects.create_user(email="test@example.com", password="testpass1")  # noqa: S106
    return Organization.objects.create(name="Test Org", slug="test-org", created_by=user)


@pytest.fixture
def cloud_account(org):
    from apps.cloud_accounts.models import CloudAccount

    return CloudAccount.objects.create(
        organization=org,
        name="Test Account",
        provider="aws",
        status="active",
    )


@pytest.fixture
def snapshot(cloud_account):
    from apps.cost_data.models import CostSnapshot

    return CostSnapshot.objects.create(
        cloud_account=cloud_account,
        period_start=date.today() - timedelta(days=30),
        period_end=date.today(),
        status="complete",
    )


def _make_daily_cost(snapshot, cloud_account, offset_days, service, amount, region="us-east-1"):
    DailyCost.objects.create(
        snapshot=snapshot,
        cloud_account=cloud_account,
        date=date.today() - timedelta(days=offset_days),
        service=service,
        region=region,
        amount=Decimal(str(amount)),
    )


@pytest.mark.django_db
def test_no_anomaly_when_spend_is_stable(cloud_account, snapshot):
    today = date.today()
    for i in range(1, 15):
        _make_daily_cost(snapshot, cloud_account, i, "Amazon EC2", 100)
    _make_daily_cost(snapshot, cloud_account, 0, "Amazon EC2", 110)

    detector = AnomalyDetector()
    result = detector.detect(cloud_account, today)

    assert result == []


@pytest.mark.django_db
def test_warning_anomaly_on_moderate_spike(cloud_account, snapshot):
    today = date.today()
    for i in range(1, 15):
        _make_daily_cost(snapshot, cloud_account, i, "Amazon S3", 100)
    _make_daily_cost(snapshot, cloud_account, 0, "Amazon S3", 200)

    detector = AnomalyDetector()
    result = detector.detect(cloud_account, today)

    assert len(result) == 1
    anomaly = result[0]
    assert anomaly.service == "Amazon S3"
    assert anomaly.severity == AnomalySeverity.WARNING
    assert anomaly.percent_change > Decimal("50")
    assert anomaly.is_resolved is False


@pytest.mark.django_db
def test_critical_anomaly_on_large_spike(cloud_account, snapshot):
    today = date.today()
    for i in range(1, 15):
        _make_daily_cost(snapshot, cloud_account, i, "AWS Lambda", 50)
    _make_daily_cost(snapshot, cloud_account, 0, "AWS Lambda", 500)

    detector = AnomalyDetector()
    result = detector.detect(cloud_account, today)

    assert len(result) == 1
    assert result[0].severity == AnomalySeverity.CRITICAL


@pytest.mark.django_db
def test_no_anomaly_below_floor(cloud_account, snapshot):
    today = date.today()
    for i in range(1, 15):
        _make_daily_cost(snapshot, cloud_account, i, "Amazon CloudWatch", 0.10)
    _make_daily_cost(snapshot, cloud_account, 0, "Amazon CloudWatch", 1.00)

    detector = AnomalyDetector()
    result = detector.detect(cloud_account, today)

    assert result == []


@pytest.mark.django_db
def test_upsert_does_not_duplicate(cloud_account, snapshot):
    today = date.today()
    for i in range(1, 15):
        _make_daily_cost(snapshot, cloud_account, i, "Amazon RDS", 100)
    _make_daily_cost(snapshot, cloud_account, 0, "Amazon RDS", 500)

    detector = AnomalyDetector()
    detector.detect(cloud_account, today)
    detector.detect(cloud_account, today)

    assert CostAnomaly.objects.filter(cloud_account=cloud_account, date=today).count() == 1


@pytest.mark.django_db
def test_new_service_with_no_baseline_is_flagged(cloud_account, snapshot):
    today = date.today()
    _make_daily_cost(snapshot, cloud_account, 0, "AWS Glue", 50)

    detector = AnomalyDetector()
    result = detector.detect(cloud_account, today)

    assert len(result) == 1
    assert result[0].baseline_amount == Decimal("0")
