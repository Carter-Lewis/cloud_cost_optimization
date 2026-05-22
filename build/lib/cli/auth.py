import base64
import json
import time

import keyring

from cli.config import load_config, save_config

_SERVICE = "cloudcost"
_ACCESS_KEY = "access_token"  # noqa: S105
_REFRESH_KEY = "refresh_token"  # noqa: S105


def save_token(access: str, refresh: str) -> None:
    keyring.set_password(_SERVICE, _ACCESS_KEY, access)
    keyring.set_password(_SERVICE, _REFRESH_KEY, refresh)


def get_token() -> str | None:
    return keyring.get_password(_SERVICE, _ACCESS_KEY)


def get_refresh_token() -> str | None:
    return keyring.get_password(_SERVICE, _REFRESH_KEY)


def clear_token() -> None:
    for key in (_ACCESS_KEY, _REFRESH_KEY):
        try:
            keyring.delete_password(_SERVICE, key)
        except keyring.errors.PasswordDeleteError:
            pass


def is_expired(token: str) -> bool:
    try:
        payload_b64 = token.split(".")[1]
        payload_b64 += "=" * (4 - len(payload_b64) % 4)
        payload = json.loads(base64.b64decode(payload_b64))
        return int(payload.get("exp", 0)) < int(time.time())
    except Exception:
        return False


def refresh_access_token() -> str | None:
    """Exchange the stored refresh token for a new access token. Returns new token or None."""
    import httpx

    refresh = get_refresh_token()
    if not refresh:
        return None

    config = load_config()
    url = config.get("url", "http://localhost:8000")

    try:
        response = httpx.post(
            f"{url}/api/v1/auth/token/refresh/",
            json={"refresh": refresh},
            timeout=10,
        )
        if response.is_success:
            new_access = response.json()["access"]
            keyring.set_password(_SERVICE, _ACCESS_KEY, new_access)
            return new_access
    except Exception:  # noqa: S110
        return None
    return None


def login(url: str, email: str, password: str) -> None:
    import httpx

    response = httpx.post(
        f"{url.rstrip('/')}/api/v1/auth/token/",
        json={"email": email, "password": password},
        timeout=10,
    )
    if response.status_code == 401:
        msg = "Invalid credentials."
        raise ValueError(msg)
    response.raise_for_status()

    data = response.json()
    save_token(data["access"], data["refresh"])

    config = load_config()
    config["url"] = url.rstrip("/")
    save_config(config)
