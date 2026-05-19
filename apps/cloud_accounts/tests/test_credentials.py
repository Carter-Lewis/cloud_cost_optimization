from apps.cloud_accounts.services.credentials import CredentialService


def test_encrypt_decrypt_roundtrip():
    service = CredentialService()
    original = {
        "access_key_id": "AKIAIOSFODNN7EXAMPLE",  # pragma: allowlist secret
        "secret_access_key": "supersecret",  # pragma: allowlist secret
    }  # pragma: allowlist secret
    blob = service.encrypt(original)

    assert isinstance(blob, bytes)
    assert b"supersecret" not in blob

    recovered = service.decrypt(blob)
    assert recovered == original
