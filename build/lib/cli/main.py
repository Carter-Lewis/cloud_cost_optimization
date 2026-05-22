import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

from cli.commands import accounts, costs

app = typer.Typer(
    name="cloudcost",
    help="Cloud cost optimization CLI",
    no_args_is_help=True,
    rich_markup_mode="rich",
)
app.add_typer(accounts.app, name="accounts", help="Manage cloud accounts")
app.add_typer(costs.app, name="costs", help="View and manage cost data")

console = Console()


@app.command()
def register(
    url: str = typer.Option("http://localhost:8000", "--url", "-u", help="API base URL"),
) -> None:
    """Create a new account and organization."""
    import httpx

    from cli.auth import save_token
    from cli.config import load_config, save_config

    console.print(Panel("Create your [bold]cloudcost[/bold] account.", border_style="blue"))

    email = Prompt.ask("Email")
    password = Prompt.ask("Password (min 8 chars)", password=True)
    org_name = Prompt.ask("Organization name")
    suggested = org_name.lower().replace(" ", "-")
    org_slug = Prompt.ask("Organization slug", default=suggested)

    try:
        response = httpx.post(
            f"{url.rstrip('/')}/api/v1/auth/register/",
            json={"email": email, "password": password, "org_name": org_name, "org_slug": org_slug},
            timeout=10,
        )
    except Exception as exc:
        console.print(f"[red]Could not reach the API:[/red] {exc}")
        raise typer.Exit(1) from exc

    if not response.is_success:
        errors = response.json()
        console.print(f"[red]Registration failed:[/red] {errors}")
        raise typer.Exit(1)

    data = response.json()
    save_token(data["access"], data["refresh"])
    cfg = load_config()
    cfg["url"] = url.rstrip("/")
    cfg["org"] = data["org_slug"]
    save_config(cfg)

    console.print(
        Panel(
            f"[green]Account created![/green] Logged in as [bold]{email}[/bold].\n"
            f"Organization: [cyan]{data['org_slug']}[/cyan]\n\n"
            "Next steps:\n"
            "  [bold]cloudcost accounts add[/bold]   — connect an AWS account\n"
            "  [bold]cloudcost costs summary[/bold]  — view cost breakdown",
            title="cloudcost",
            border_style="green",
        )
    )


@app.command()
def init() -> None:
    """Interactive setup wizard — run this first."""
    from cli.auth import login as do_login
    from cli.config import load_config, save_config

    console.print(
        Panel(
            "Welcome to [bold]cloudcost[/bold].\nThis wizard will connect you to your API.",
            border_style="blue",
        )
    )

    cfg = load_config()

    url = Prompt.ask("API URL", default=cfg.get("url", "http://localhost:8000"))
    email = Prompt.ask("Email")
    password = Prompt.ask("Password", password=True)

    try:
        do_login(url, email, password)
    except ValueError as exc:
        console.print("[red]Invalid credentials — check your email and password.[/red]")
        raise typer.Exit(1) from exc
    except Exception as exc:
        console.print(f"[red]Could not reach the API:[/red] {exc}")
        raise typer.Exit(1) from exc

    cfg = load_config()
    org = Prompt.ask("Default organization slug", default=cfg.get("org", ""))
    if org:
        cfg["org"] = org
        save_config(cfg)

    console.print(
        Panel(
            f"[green]All set![/green] Logged in as [bold]{email}[/bold].\n"
            + (f"Default org: [cyan]{org}[/cyan]\n" if org else "")
            + "\nNext steps:\n"
            "  [bold]cloudcost accounts add[/bold]   — connect an AWS account\n"
            "  [bold]cloudcost accounts list[/bold]  — view connected accounts\n"
            "  [bold]cloudcost costs summary[/bold]  — view cost breakdown",
            title="cloudcost",
            border_style="green",
        )
    )


@app.command()
def login(
    url: str = typer.Option("http://localhost:8000", "--url", "-u", help="API base URL"),
    email: str = typer.Option(..., "--email", "-e", prompt="Email"),
    password: str = typer.Option(..., "--password", "-p", prompt="Password", hide_input=True),
) -> None:
    """Authenticate and save credentials."""
    from cli.auth import login as do_login

    try:
        do_login(url, email, password)
        console.print(
            Panel(
                f"[green]Logged in as[/green] [bold]{email}[/bold]",
                title="cloudcost",
                border_style="green",
            )
        )
    except ValueError as exc:
        console.print(f"[red]Login failed:[/red] {exc}")
        raise typer.Exit(1) from exc
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc


@app.command()
def logout() -> None:
    """Clear saved credentials."""
    from cli.auth import clear_token

    clear_token()
    console.print("[green]Logged out.[/green]")


@app.command()
def config(
    org: str = typer.Option(None, "--org", help="Set default organization slug"),
    url: str = typer.Option(None, "--url", help="Set API base URL"),
    show: bool = typer.Option(False, "--show", help="Print current config"),
) -> None:
    """View or update CLI configuration."""
    from cli.config import load_config, save_config

    cfg = load_config()

    if org:
        cfg["org"] = org
    if url:
        cfg["url"] = url.rstrip("/")

    if org or url:
        save_config(cfg)

    if show or not (org or url):
        if cfg:
            for key, value in cfg.items():
                console.print(f"[dim]{key}[/dim] = [bold]{value}[/bold]")
        else:
            console.print(
                "[dim]No config set. Run [bold]cloudcost init[/bold] to get started.[/dim]"
            )


if __name__ == "__main__":
    app()
