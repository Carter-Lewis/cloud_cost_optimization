import keyring

from cli.config import load_config, save_config

_SERVICE = "cloudcost"
_TOKEN_KEY = "access_token"  # noqa: S105


def save_token(token: str) -> None:
    keyring.set_password(_SERVICE, _TOKEN_KEY, token)


def get_token() -> str | None:
    return keyring.get_password(_SERVICE, _TOKEN_KEY)


def clear_token() -> None:
    try:
        keyring.delete_password(_SERVICE, _TOKEN_KEY)
    except keyring.errors.PasswordDeleteError:
        pass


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
    save_token(data["access"])

    config = load_config()
    config["url"] = url.rstrip("/")
    save_config(config)
