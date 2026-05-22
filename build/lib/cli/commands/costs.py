from datetime import date, timedelta

import typer
from rich.columns import Columns
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from cli.client import _handle_error, api_client
from cli.config import load_config

app = typer.Typer(no_args_is_help=True)
console = Console()


def _resolve_org(org: str | None) -> str:
    org = org or load_config().get("org")
    if not org:
        console.print(
            "[red]Error:[/red] --org required. "
            "Set a default with [bold]cloudcost config --org <slug>[/bold]."
        )
        raise typer.Exit(1)
    return org


def _default_start() -> str:
    return str(date.today() - timedelta(days=30))


@app.command()
def summary(
    org: str = typer.Option(None, "--org", "-o", help="Organization slug"),
    start: str | None = typer.Option(None, "--start", "-s", help="Start date YYYY-MM-DD"),  # noqa: E501
    end: str | None = typer.Option(None, "--end", "-e", help="End date YYYY-MM-DD"),
    account_id: str | None = typer.Option(None, "--account-id", "-a", help="Filter by account ID"),
) -> None:
    """Show cost summary for an organization."""
    org = _resolve_org(org)
    start = start or _default_start()

    params = {k: v for k, v in {"start": start, "end": end, "account_id": account_id}.items() if v}

    with api_client() as client:
        response = client.get(f"/api/v1/orgs/{org}/costs/summary/", params=params)
        _handle_error(response)
        data = response.json()["data"]

    period = f"{start} → {end or 'today'}"

    service_table = Table(show_header=True, header_style="bold magenta", box=None)
    service_table.add_column("Service")
    service_table.add_column("USD", justify="right", style="green")
    for row in data["by_service"]:
        service_table.add_row(row["service"], row["total"])

    region_table = Table(show_header=True, header_style="bold cyan", box=None)
    region_table.add_column("Region")
    region_table.add_column("USD", justify="right", style="green")
    for row in data["by_region"]:
        region_table.add_row(row["region"], row["total"])

    total_line = (
        f"[bold white]Total  [green]${data['total_cost']} {data['currency']}[/green][/bold white]"  # noqa: E501
    )
    console.print(
        Panel(
            f"{total_line}\n[dim]Period: {period}[/dim]",
            title=f"[bold]Cost Summary — {org}[/bold]",
            border_style="blue",
        )
    )
    console.print(Columns([service_table, region_table], equal=True, expand=True))


@app.command()
def poll(
    account_id: str = typer.Argument(help="Cloud account ID to poll"),
    org: str = typer.Option(None, "--org", "-o", help="Organization slug"),
) -> None:
    """Trigger a manual cost poll for a cloud account."""
    org = _resolve_org(org)

    with api_client() as client:
        response = client.post(
            f"/api/v1/orgs/{org}/costs/poll/",
            json={"account_id": account_id},
        )
        _handle_error(response)
        data = response.json()

    console.print(f"[green]✓[/green] Poll queued. Job ID: [bold]{data['job_id']}[/bold]")
