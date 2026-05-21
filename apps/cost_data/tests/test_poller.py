from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from apps.cost_data.models import CostSnapshot, DailyCost, MonthlySummary, SnapshotStatus


@pytest.fixture
def mock_ce_response():
    return {
        "ResultsByTime": [
            {
                "TimePeriod": {"Start": "2026-04-01", "End": "2026-04-02"},
                "Groups": [
                    {
                        "Keys": ["Amazon EC2", "us-east-1"],
                        "Metrics": {"UnblendedCost": {"Amount": "123.45"}},
                    }
                ],
                "Estimated": False,
            }
        ]
    }


@pytest.fixture
def aws_account(db):
    from apps.accounts.models import Organization, User
    from apps.cloud_accounts.models import AWSAccount, AWSCredentialMethod, CloudAccount

    user = User.objects.create_user(email="test@example.com", password="pass")
    org = Organization.objects.create(name="Test Org", slug="test-org", created_by=user)
    cloud_account = CloudAccount.objects.create(
        organization=org,
        name="Test AWS",
        provider="aws",
    )
    return AWSAccount.objects.create(
        cloud_account=cloud_account,
        aws_account_id="123456789012",
        credential_method=AWSCredentialMethod.IAM_KEYS,
        encrypted_credentials=b"dummy",
    )


def _make_poller_with_mock_session(mock_ce_response):
    mock_session = MagicMock()
    mock_ce = MagicMock()
    mock_session.client.return_value = mock_ce
    mock_ce.get_cost_and_usage.return_value = mock_ce_response
    return mock_session


@pytest.mark.django_db
def test_poll_saves_daily_costs(aws_account, mock_ce_response):
    from apps.cost_data.services.aws_poller import AWSCostPoller

    mock_session = _make_poller_with_mock_session(mock_ce_response)

    with patch("apps.cost_data.services.aws_poller.CredentialService") as mock_cs:
        mock_cs.return_value.get_boto3_session.return_value = mock_session
        snapshot = AWSCostPoller().poll(aws_account)

    assert snapshot.status == SnapshotStatus.COMPLETE

    costs = DailyCost.objects.filter(cloud_account=aws_account.cloud_account)
    assert costs.count() == 1

    cost = costs.get()
    assert cost.date == date(2026, 4, 1)
    assert cost.service == "Amazon EC2"
    assert cost.region == "us-east-1"
    assert cost.amount == Decimal("123.45")
    assert cost.is_estimated is False


@pytest.mark.django_db
def test_poll_creates_monthly_summary(aws_account, mock_ce_response):
    from apps.cost_data.services.aws_poller import AWSCostPoller

    mock_session = _make_poller_with_mock_session(mock_ce_response)

    with patch("apps.cost_data.services.aws_poller.CredentialService") as mock_cs:
        mock_cs.return_value.get_boto3_session.return_value = mock_session
        AWSCostPoller().poll(aws_account)

    summary = MonthlySummary.objects.get(cloud_account=aws_account.cloud_account)
    assert summary.year == 2026
    assert summary.month == 4
    assert summary.total_amount == Decimal("123.45")


@pytest.mark.django_db
def test_poll_marks_snapshot_failed_on_error(aws_account):
    from apps.cost_data.services.aws_poller import AWSCostPoller

    with patch("apps.cost_data.services.aws_poller.CredentialService") as mock_cs:
        mock_cs.return_value.get_boto3_session.side_effect = Exception("boom")
        with pytest.raises(Exception, match="boom"):
            AWSCostPoller().poll(aws_account)

    snapshot = CostSnapshot.objects.get(cloud_account=aws_account.cloud_account)
    assert snapshot.status == SnapshotStatus.FAILED
    assert "boom" in snapshot.error_message
