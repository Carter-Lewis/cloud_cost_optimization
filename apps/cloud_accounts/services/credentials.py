import json

import boto3
from cryptography.fernet import Fernet
from django.conf import settings
from django.core.cache import cache


class CredentialService:
    def __init__(self):
        self._fernet = Fernet(settings.CREDENTIAL_ENCRYPTION_KEY.encode())

    def encrypt(self, credentials: dict) -> bytes:
        plaintext = json.dumps(credentials).encode()
        return self._fernet.encrypt(plaintext)

    def decrypt(self, blob: bytes) -> dict:
        plaintext = self._fernet.decrypt(bytes(blob))
        return json.loads(plaintext)

    def get_boto3_session(self, aws_account) -> boto3.Session:
        credentials = self.decrypt(aws_account.encrypted_credentials)

        if aws_account.credential_method == "iam_keys":
            return boto3.Session(
                aws_access_key_id=credentials["access_key_id"],
                aws_secret_access_key=credentials["secret_access_key"],
            )

        raise ValueError(f"Unknown credential method: {aws_account.credential_method}")

    def _assume_role_session(
        self, role_arn: str, external_id: str | None, account_id
    ) -> boto3.Session:
        cache_key = f"sts_session_{account_id}"
        cached = cache.get(cache_key)
        if cached:
            return boto3.Session(**cached)

        kwargs = {
            "RoleArn": role_arn,
            "RoleSessionName": "cloudcost-session",
            "DurationSeconds": 3600,
        }
        if external_id:
            kwargs["ExternalId"] = external_id

        sts = boto3.client("sts")
        response = sts.assume_role(**kwargs)
        creds = response["Credentials"]

        session_kwargs = {
            "aws_access_key_id": creds["AccessKeyId"],
            "aws_secret_access_key": creds["SecretAccessKey"],
            "aws_session_token": creds["SessionToken"],
        }

        # Cache for 50 minutes
        cache.set(cache_key, session_kwargs, timeout=3000)
        return boto3.Session(**session_kwargs)
