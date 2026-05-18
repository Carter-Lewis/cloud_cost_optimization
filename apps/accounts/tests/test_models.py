import pytest

from apps.accounts.models import Organization, User


@pytest.mark.django_db
def test_create_user():
    user = User.objects.create_user(email="test@example.com", password="pass")
    assert user.email == "test@example.com"
    assert user.id is not None


@pytest.mark.django_db
def test_api_key_generate():
    from apps.accounts.models import APIKey

    user = User.objects.create_user(email="test@example.com", password="pass")
    org = Organization.objects.create(name="Test Org", slug="test-org", created_by=user)
    key_obj, raw_key = APIKey.generate(user, org, "My CLI Key")
    assert raw_key.startswith("cc_")
    assert key_obj.hashed_key != raw_key
