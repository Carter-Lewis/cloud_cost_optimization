from contextlib import contextmanager

import httpx
import typer
from rich.console import Console
from rich.prompt import Confirm

from cli.auth import get_token, login
from cli.config import load_config

console = Console()


def _handle_error(response: httpx.Response) -> None:
    if response.status_code == 401:
        console.print("[yellow]Session expired.[/yellow]")
        if Confirm.ask("Log in now?"):
            _interactive_login()
            console.print("[dim]Logged in — run the command again.[/dim]")
        raise typer.Exit(1)
    elif response.status_code == 403:
        console.print("[red]Access denied.[/red] You are not a member of this organization.")
        raise typer.Exit(1)
    elif not response.is_success:
        console.print(f"[red]API error {response.status_code}:[/red] {response.text}")
        raise typer.Exit(1)


def _interactive_login() -> None:
    from rich.prompt import Prompt

    config = load_config()
    url = config.get("url", "http://localhost:8000")
    email = Prompt.ask("Email")
    password = Prompt.ask("Password", password=True)
    try:
        login(url, email, password)
        console.print("[green]Logged in.[/green]")
    except Exception as exc:
        console.print(f"[red]Login failed:[/red] {exc}")
        raise typer.Exit(1) from exc


@contextmanager
def api_client():
    token = get_token()
    if not token:
        console.print("[yellow]Not logged in.[/yellow]")
        if Confirm.ask("Log in now?"):
            _interactive_login()
            token = get_token()
        else:
            raise typer.Exit(1)

    config = load_config()
    base_url = config.get("url", "http://localhost:8000")

    with httpx.Client(
        base_url=base_url,
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    ) as client:
        yield client
