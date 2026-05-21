from datetime import date
from decimal import Decimal

import pytest
from rest_framework.test import APIClient


@pytest.fixture
def org_with_costs(db):
    from apps.accounts.models import Membership, Organization, User
    from apps.cloud_accounts.models import AWSAccount, AWSCredentialMethod, CloudAccount
    from apps.cost_data.models import CostSnapshot, DailyCost, SnapshotStatus

    user = User.objects.create_user(email="member@example.com", password="pass")
    outsider = User.objects.create_user(email="outsider@example.com", password="pass")
    org = Organization.objects.create(name="Acme", slug="acme", created_by=user)
    Membership.objects.create(user=user, organization=org, role=Membership.Role.OWNER)

    cloud_account = CloudAccount.objects.create(organization=org, name="Prod AWS", provider="aws")
    AWSAccount.objects.create(
        cloud_account=cloud_account,
        aws_account_id="123456789012",
        credential_method=AWSCredentialMethod.IAM_KEYS,
        encrypted_credentials=b"dummy",
    )
    snapshot = CostSnapshot.objects.create(
        cloud_account=cloud_account,
        period_start=date(2026, 4, 1),
        period_end=date(2026, 4, 30),
        status=SnapshotStatus.COMPLETE,
    )
    DailyCost.objects.create(
        snapshot=snapshot,
        cloud_account=cloud_account,
        date=date(2026, 4, 1),
        service="Amazon EC2",
        region="us-east-1",
        amount=Decimal("100.00"),
    )
    DailyCost.objects.create(
        snapshot=snapshot,
        cloud_account=cloud_account,
        date=date(2026, 4, 2),
        service="Amazon S3",
        region="us-east-1",
        amount=Decimal("50.00"),
    )

    return {"user": user, "outsider": outsider, "org": org, "cloud_account": cloud_account}


def test_summary_requires_authentication(org_with_costs):
    client = APIClient()
    response = client.get("/api/v1/orgs/acme/costs/summary/")
    assert response.status_code == 401


@pytest.mark.django_db
def test_summary_rejects_non_member(org_with_costs):
    client = APIClient()
    client.force_authenticate(user=org_with_costs["outsider"])
    response = client.get("/api/v1/orgs/acme/costs/summary/")
    assert response.status_code == 403


@pytest.mark.django_db
def test_summary_returns_aggregated_costs(org_with_costs):
    client = APIClient()
    client.force_authenticate(user=org_with_costs["user"])
    response = client.get("/api/v1/orgs/acme/costs/summary/")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_cost"] == "150.000000"
    assert data["currency"] == "USD"
    services = {row["service"] for row in data["by_service"]}
    assert services == {"Amazon EC2", "Amazon S3"}


@pytest.mark.django_db
def test_summary_filters_by_date_range(org_with_costs):
    client = APIClient()
    client.force_authenticate(user=org_with_costs["user"])
    response = client.get("/api/v1/orgs/acme/costs/summary/?start=2026-04-02&end=2026-04-02")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_cost"] == "50.000000"
    assert len(data["by_service"]) == 1
    assert data["by_service"][0]["service"] == "Amazon S3"


@pytest.mark.django_db
def test_summary_rejects_invalid_date(org_with_costs):
    client = APIClient()
    client.force_authenticate(user=org_with_costs["user"])
    response = client.get("/api/v1/orgs/acme/costs/summary/?start=not-a-date")
    assert response.status_code == 400
