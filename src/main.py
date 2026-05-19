import typer
from typing import Optional
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from urllib.parse import urlparse, urlunparse, quote_plus
from .config import settings
from .bridge import PostgresBridge
from .logger import setup_logger

app = typer.Typer(help="PostgreSQL Bridge - Data Migration Tool")
console = Console()

def mask_url(url: str) -> str:
    """Masks the password in a connection URL for safe printing."""
    try:
        parsed = urlparse(url)
        if parsed.password:
            netloc = f"{parsed.username}:******@{parsed.hostname}"
            if parsed.port:
                netloc += f":{parsed.port}"
            parsed = parsed._replace(netloc=netloc)
        return urlunparse(parsed)
    except Exception:
        return "Invalid URL"

def prompt_for_db_config(title: str, default_url: Optional[str]) -> str:
    """Prompts for database connection details field by field."""
    console.print(f"\n[bold blue]Configure {title}[/bold blue]")

    # Default values
    d_user, d_host, d_port, d_db, d_pass = "postgres", "localhost", "5432", "postgres", ""

    # Only try to parse if default_url looks like a real URL
    if default_url and default_url.startswith("postgresql://"):
        try:
            parsed = urlparse(default_url)
            d_user = parsed.username or d_user
            d_host = parsed.hostname or d_host
            d_port = str(parsed.port) if parsed.port else d_port
            d_db = parsed.path.lstrip("/") if parsed.path else d_db
            d_pass = parsed.password or d_pass
        except Exception:
            pass

    host = Prompt.ask(f"{title} IP/Host", default=d_host)
    port = Prompt.ask(f"{title} Port", default=d_port)
    user = Prompt.ask(f"{title} Username", default=d_user)
    password = Prompt.ask(f"{title} Password", password=True, default=d_pass)
    db_name = Prompt.ask(f"{title} Database Name", default=d_db)

    from urllib.parse import quote_plus
    # Construct URL, handle empty password case
    pass_part = f":{quote_plus(password)}" if password else ""
    return f"postgresql://{quote_plus(user)}{pass_part}@{host}:{port}/{db_name}"

@app.command()
def interactive():
    """Run migration in interactive mode"""
    console.print(Panel("[bold blue]PostgreSQL Bridge - Interactive Migration (Author: Leety)[/bold blue]", title="Welcome", subtitle="PostgreSQL Data Migration Tool"))

    # Print loaded configuration
    console.print("\n[bold]Loaded Configuration from .env:[/bold]")
    console.print(f"  [cyan]Source DB:[/cyan] {mask_url(settings.SOURCE_DB_URL) if settings.SOURCE_DB_URL else 'Not configured'}")
    console.print(f"  [cyan]Dest DB:  [/cyan] {mask_url(settings.DEST_DB_URL) if settings.DEST_DB_URL else 'Not configured'}")
    console.print("-" * 40)

    bridge = PostgresBridge("", "")

    # Configure Source Database
    src_url = settings.SOURCE_DB_URL
    if src_url:
        with console.status("[bold green]Testing Source Connection (from .env)..."):
            try:
                bridge.test_connection(src_url)
                console.print("[bold green]✔ Source Connection Successful![/bold green]")
            except Exception as e:
                console.print(f"[bold yellow]⚠ Source Connection from .env failed:[/bold yellow] {e}")
                src_url = prompt_for_db_config("Source Database", src_url)
                with console.status("[bold green]Testing Source Connection (manual)..."):
                    try:
                        bridge.test_connection(src_url)
                        console.print("[bold green]✔ Source Connection Successful![/bold green]")
                    except Exception as e2:
                        console.print(f"[bold red]✘ Source Connection Failed:[/bold red] {e2}")
                        return
    else:
        src_url = prompt_for_db_config("Source Database", None)
        with console.status("[bold green]Testing Source Connection..."):
            try:
                bridge.test_connection(src_url)
                console.print("[bold green]✔ Source Connection Successful![/bold green]")
            except Exception as e:
                console.print(f"[bold red]✘ Source Connection Failed:[/bold red] {e}")
                return

    # Configure Destination Database
    dest_url = settings.DEST_DB_URL
    if dest_url:
        with console.status("[bold green]Testing Destination Connection (from .env)..."):
            try:
                bridge.test_connection(dest_url)
                console.print("[bold green]✔ Destination Connection Successful![/bold green]")
            except Exception as e:
                console.print(f"[bold yellow]⚠ Destination Connection from .env failed:[/bold yellow] {e}")
                dest_url = prompt_for_db_config("Destination Database", dest_url)
                with console.status("[bold green]Testing Destination Connection (manual)..."):
                    try:
                        bridge.test_connection(dest_url)
                        console.print("[bold green]✔ Destination Connection Successful![/bold green]")
                    except Exception as e2:
                        console.print(f"[bold red]✘ Destination Connection Failed:[/bold red] {e2}")
                        return
    else:
        dest_url = prompt_for_db_config("Destination Database", None)
        with console.status("[bold green]Testing Destination Connection..."):
            try:
                bridge.test_connection(dest_url)
                console.print("[bold green]✔ Destination Connection Successful![/bold green]")
            except Exception as e:
                console.print(f"[bold red]✘ Destination Connection Failed:[/bold red] {e}")
                return

    bridge.src_url = src_url
    bridge.dest_url = dest_url

    src_table = Prompt.ask("\nSource Table name (e.g. public.users)")
    dest_table = Prompt.ask("Destination Table name", default=src_table)
    query_filter = Prompt.ask("Optional WHERE filter (e.g. 'id > 100')", default="")

    if not query_filter:
        query_filter = None

    # 1. Inspect Columns
    try:
        src_cols = bridge.get_columns(src_url, src_table)
        dest_cols = bridge.get_columns(dest_url, dest_table)
    except Exception as e:
        console.print(f"[bold red]Error accessing database structure:[/bold red] {e}")
        return

    console.print(f"\n[bold]Source Columns ({src_table}):[/bold] {', '.join(src_cols)}")
    console.print(f"[bold]Dest Columns ({dest_table}):  [/bold] {', '.join(dest_cols)}")

    common_cols = list(set(src_cols) & set(dest_cols))
    common_cols.sort(key=lambda x: src_cols.index(x) if x in src_cols else 0)

    if not common_cols:
        console.print("[bold red]Error: No matching columns found between source and destination tables![/bold red]")
        return

    console.print(f"\n[bold green]Auto-matched Columns:[/bold green] {', '.join(common_cols)}")

    if len(common_cols) < len(src_cols) or len(common_cols) < len(dest_cols):
        console.print("[yellow]Warning: Some columns do not match and will be skipped.[/yellow]")

    # 2. Get Count and Show SQL Preview
    with console.status("[bold green]Calculating records to migrate..."):
        try:
            total_rows = bridge.get_count(src_table, query_filter)
            src_sql, dest_sql = bridge.get_sql_previews(src_table, dest_table, query_filter, common_cols)
        except Exception as e:
            console.print(f"[bold red]Error preparing migration:[/bold red] {e}")
            return

    console.print(Panel.fit(
        f"[bold blue]Migration Preview[/bold blue]\n"
        f"  [bold]Source Table:[/bold] {src_table}\n"
        f"  [bold]Dest Table:  [/bold] {dest_table}\n"
        f"  [bold]Record Count:[/bold] [green]{total_rows}[/green] rows\n"
        f"  [bold]Common Cols: [/bold] {len(common_cols)} columns\n\n"
        f"[bold cyan]Source SQL:[/bold cyan]\n  {src_sql}\n\n"
        f"[bold cyan]Dest SQL:[/bold cyan]\n  {dest_sql}",
        title="Final Confirmation"
    ))

    confirm = Confirm.ask(f"\nProceed with migration of [bold green]{total_rows}[/bold green] records?")
    if confirm:
        try:
            bridge.migrate_table(src_table, dest_table, query_filter, columns=common_cols)
            console.print("[bold green]Success![/bold green]")
        except Exception as e:
            console.print(f"[bold red]Error during migration:[/bold red] {e}")
    else:
        console.print("Migration cancelled.")

@app.command()
def run(
    table: str = typer.Option(..., "--table", "-t", help="Table name"),
    filter: Optional[str] = typer.Option(None, "--filter", "-f", help="SQL WHERE filter"),
):
    """Run migration with command line arguments from .env"""
    bridge = PostgresBridge(settings.SOURCE_DB_URL, settings.DEST_DB_URL)
    bridge.migrate_table(table, table, filter)

if __name__ == "__main__":
    # Enable readline support for arrow keys in input/prompts
    try:
        import readline
    except ImportError:
        try:
            import gnureadline as readline
        except ImportError:
            readline = None

    setup_logger()
    app()
