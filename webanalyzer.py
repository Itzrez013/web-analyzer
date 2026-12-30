import requests
import typer
import json
import re


from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress

app = typer.Typer(pretty_exceptions_enable=True,rich_markup_mode="rich",no_args_is_help=True,context_settings={"help_option_names": ["-h", "--help"]},add_completion=False)
console = Console()


@app.callback()
def main():
    pass


def text_color(stat):
    if stat == 200:
        return "[green]"
    if stat == 404:
        return "[red]"
    return "[yellow]"


def format_size(size):
    if size < 1024:
        return f"{size} B"

    if size < 1024 ** 2:
        return f"{size / 1024:.2f} KB"

    return f"{size / (1024 ** 2):.2f} MB"


@app.command()
def scan(
    host: str = typer.Argument(..., help="Target website"),
    urls: str = typer.Argument("", help="URL or file containing URLs"),
    file: bool = typer.Option(
        False,
        "-f",
        "--file",
        help="Treat the URLs argument as a file.",
    ),
    size: bool = typer.Option(
        False,
        "-s",
        "--size",
        help="Show response size.",
    ),
):
    """
    [bold cyan]Scan a website for URLs.[/bold cyan]

    Send HTTP requests to the specified URLs and display
    their status codes.

    [bold yellow]Examples:[/bold yellow]

        [green]webanalyzer scan https://example.com admin[/green]

        [green]webanalyzer scan -f https://example.com urls.txt[/green]

        [green]webanalyzer scan -s https://example.com admin[/green]
    """
    
    if not host:
        host = input("give me your host name: ")

    table = Table(title="Scan Results")

    table.add_column("URL")
    table.add_column("Status")
    if size:
        table.add_column("Size")

    console.print(
        Panel(
            f"Host: {host}\n"
            f"URLs given (file name or plain text): {urls}",
            title="Info"
        )
    )

    if file:
        with open(urls, "r") as f:
            lines = [line.strip() for line in f if line.strip()]

        with Progress() as progress:
            task = progress.add_task(
                "[green]Scanning...",
                total=len(lines)
            )

            for line in lines:
                try:
                    res = requests.get(
                        f"{host.rstrip('/')}/{line.lstrip('/')}",
                        timeout=10
                    )

                    color = text_color(res.status_code)

                    display_url = f"{color}{host.rstrip('/')}/{line.lstrip('/')}"
                    stat = f"{color}{res.status_code}"


                    if size:
                        table.add_row(
                            display_url,
                            stat,
                            f"{color}{format_size(len(res.content))}",
                        )
                    else:
                        table.add_row(
                            display_url,
                            stat,
                        )

                except requests.RequestException:
                    table.add_row(
                        f"[red]{display_url.rstrip('/')}/{line.lstrip('/')}",
                        f"[red]ERROR",
                    )

                progress.update(task, advance=1)

    else:
        try:
            res = requests.get(
                f"{host.rstrip('/')}/{urls.lstrip('/')}",
                timeout=10
            )

            color = text_color(res.status_code)

            display_url = f"{color}{host.rstrip('/')}/{urls.lstrip('/')}"
            stat = f"{color}{res.status_code}"


            if size:
                table.add_row(
                    display_url,
                    stat,
                    f"{color}{format_size(len(res.content))}",
                )
            else:
                table.add_row(
                    display_url,
                    stat,
                )
        except requests.RequestException:
            table.add_row(
                f"[red]{host.rstrip('/')}/{urls.lstrip('/')}",
                "[red]ERROR",
            )

    console.print(table)



@app.command()
def headers(
    host: str = typer.Argument(
        ...,
        help="Target website URL (e.g. https://example.com)",
    ),
    timeout: int = typer.Option(
        10,
        "--timeout",
        "-t",
        help="Maximum time to wait for the server response.",
    ),
    all_headers: bool = typer.Option(
        False,
        "--all",
        "-a",
        help="Display all response headers.",
    ),
):
    """
    [bold cyan]Analyze HTTP response headers.[/bold cyan]

    Retrieve and analyze HTTP headers from the target website.

    Display server information, content details, security policies,
    caching configuration, proxy information and other useful metadata.

    [bold yellow]Examples:[/bold yellow]

        [green]webanalyzer headers https://example.com[/green]

        [green]webanalyzer headers https://example.com --all[/green]

        [green]webanalyzer headers https://example.com -t 20[/green]
    """

    if not host.startswith(("http://", "https://")):
        host = f"https://{host}"

    try:
        with console.status(
            "[bold cyan]Analyzing HTTP headers...",
            spinner="dots",
        ):
            res = requests.get(
                host,
                timeout=timeout,
                stream=True,
            )

        h = res.headers

        # General information
        general = Table(show_header=False, box=None)
        general.add_column("Property", style="cyan")
        general.add_column("Value", style="white")

        general.add_row("Requested URL", host)
        general.add_row("Final URL", str(res.url))
        general.add_row("Status Code", f"[green]{res.status_code}" if res.ok else f"[red]{res.status_code}")
        general.add_row("HTTP Version", res.raw.version and f"HTTP/{res.raw.version // 10}.{res.raw.version % 10}")
        general.add_row("Response Time", f"{res.elapsed.total_seconds():.3f}s")
        general.add_row("Redirects", str(len(res.history)))

        console.print(Panel(
            general,
            title="[bold cyan]General Information[/bold cyan]",
            border_style="cyan",
        ))

        # Server information
        server = Table(show_header=False, box=None)
        server.add_column("Property", style="cyan")
        server.add_column("Value", style="white")

        server_fields = {
            "Server": "Server",
            "X-Powered-By": "Backend Technology",
            "Via": "Proxy Information",
            "X-Cache": "Cache Provider",
            "X-Served-By": "Served By",
        }

        for key, label in server_fields.items():
            server.add_row(label, h.get(key, "[dim]Not disclosed[/dim]"))

        console.print(Panel(
            server,
            title="[bold yellow]Server Information[/bold yellow]",
            border_style="yellow",
        ))

        # Content information
        content = Table(show_header=False, box=None)
        content.add_column("Property", style="cyan")
        content.add_column("Value", style="white")

        content.add_row("Content-Type", h.get("Content-Type", "Unknown"))
        content.add_row("Content-Length", h.get("Content-Length", "Not specified"))
        content.add_row("Content-Encoding", h.get("Content-Encoding", "None"))
        content.add_row("Last-Modified", h.get("Last-Modified", "Unknown"))
        content.add_row("ETag", h.get("ETag", "Unknown"))

        console.print(Panel(
            content,
            title="[bold green]Content Information[/bold green]",
            border_style="green",
        ))

        # Security information
        security = Table(show_header=True, header_style="bold magenta")
        security.add_column("Header")
        security.add_column("Value")

        security_fields = [
            "Strict-Transport-Security",
            "Content-Security-Policy",
            "X-Frame-Options",
            "X-Content-Type-Options",
            "Referrer-Policy",
            "Permissions-Policy",
            "Cross-Origin-Opener-Policy",
        ]

        for key in security_fields:
            value = h.get(key)

            security.add_row(
                key,
                value if value else "[dim]Not specified[/dim]",
            )

        console.print(Panel(
            security,
            title="[bold magenta]Security Headers[/bold magenta]",
            border_style="magenta",
        ))

        # Cache information
        cache = Table(show_header=False, box=None)
        cache.add_column("Property", style="cyan")
        cache.add_column("Value", style="white")

        cache_fields = [
            "Cache-Control",
            "Expires",
            "Age",
            "Vary",
            "Pragma",
        ]

        for key in cache_fields:
            cache.add_row(
                key,
                h.get(key, "[dim]Not specified[/dim]"),
            )

        console.print(Panel(
            cache,
            title="[bold blue]Cache Information[/bold blue]",
            border_style="blue",
        ))

        # All headers
        if all_headers:
            table = Table(title="All Response Headers")
            table.add_column("Header", style="cyan")
            table.add_column("Value", style="white")

            for key, value in h.items():

                # Avoid exposing session cookies and credentials
                if key.lower() in ("set-cookie", "authorization", "proxy-authorization"):
                    value = "[red]Hidden (sensitive information)[/red]"

                table.add_row(key, value)

            console.print(table)

        res.close()

    except requests.RequestException as e:
        console.print(
            Panel(
                f"[bold red]Request failed:[/bold red]\n{e}",
                title="Error",
                border_style="red",
            )
        )
        raise typer.Exit(code=1)




if __name__ == "__main__":
    app()
