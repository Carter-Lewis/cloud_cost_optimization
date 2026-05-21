import typer
from rich.console import Console
from rich.prompt import Prompt
from rich.table import Table

from cli.client import _handle_error, api_client
from cli.config import load_config

app = typer.Typer(no_args_is_help=True)
console = Console()

_STATUS_COLORS = {
    "active": "green",
    "pending": "yellow",
    "invalid": "red",
    "disabled": "dim",
}


def _resolve_org(org: str | None) -> str:
    org = org or load_config().get("org")
    if not org:
        console.print(
            "[red]Error:[/red] --org required. "
            "Set a default with [bold]cloudcost config --org <slug>[/bold]."
        )
        raise typer.Exit(1)
    return org


@app.command("list")
def list_accounts(
    org: str = typer.Option(None, "--org", "-o", help="Organization slug"),
) -> None:
    """List cloud accounts for an organization."""
    org = _resolve_org(org)

    with api_client() as client:
        response = client.get(f"/api/v1/orgs/{org}/accounts/")
        _handle_error(response)
        accounts = response.json()["data"]

    if not accounts:
        console.print(
            "[yellow]No accounts found.[/yellow] Run [bold]cloudcost accounts add[/bold]."
        )  # noqa: E501
        return

    table = Table(title=f"Cloud Accounts — {org}", show_lines=True)
    table.add_column("ID", style="dim", no_wrap=True)
    table.add_column("Name", style="bold")
    table.add_column("Provider", style="cyan")
    table.add_column("Status")
    table.add_column("Last Synced")

    for a in accounts:
        color = _STATUS_COLORS.get(a["status"], "white")
        table.add_row(
            a["id"],
            a["name"],
            a["provider"].upper(),
            f"[{color}]{a['status']}[/{color}]",
            a["last_synced"] or "[dim]never[/dim]",
        )

    console.print(table)


@app.command("add")
def add_account(
    org: str = typer.Option(None, "--org", "-o", help="Organization slug"),
) -> None:
    """Interactively add a new AWS account."""
    import subprocess
    import sys

    org = _resolve_org(org)

    console.print(f"\n[bold]Adding AWS account to [cyan]{org}[/cyan][/bold]\n")

    name = Prompt.ask("Account name (e.g. Production)")
    aws_account_id = Prompt.ask("AWS account ID (12 digits)")
    access_key_id = Prompt.ask("Access key ID")
    secret_access_key = Prompt.ask("Secret access key", password=True)

    console.print("\n[dim]Saving credentials and running setup...[/dim]")

    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "manage.py",
            "setup_aws_account",
            "--org",
            org,
            "--name",
            name,
            "--aws-account-id",
            aws_account_id,
            "--access-key-id",
            access_key_id,
            "--secret-access-key",
            secret_access_key,
        ],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        console.print(f"[red]Failed:[/red] {result.stderr.strip()}")
        raise typer.Exit(1)

    console.print(f"[green]✓[/green] {result.stdout.strip()}")
    console.print(
        "\nRun [bold]cloudcost accounts list[/bold] to confirm, "
        "then [bold]cloudcost costs poll <id>[/bold] to fetch data."
    )
