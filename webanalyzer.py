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




@app.command()
def tech(
    host: str = typer.Argument(
        ...,
        help="Target website URL (e.g. https://example.com)",
    ),
    timeout: float = typer.Option(
        10.0,
        "--timeout",
        "-t",
        min=0.1,
        help="Request timeout in seconds.",
    ),
):
    """
    [bold cyan]Technology Detection[/bold cyan]

    Detect technologies used by a website.

    Examples:
        webanalyzer tech example.com
        webanalyzer tech https://example.com
        webanalyzer tech example.com --timeout 15
    """

    # Normalize URL
    if not host.startswith(("http://", "https://")):
        host = "https://" + host

    parsed_url = urlparse(host)

    if not parsed_url.hostname:
        console.print("[bold red]Invalid URL.[/bold red]")
        raise typer.Exit(code=1)

    url = host

    # Technology signatures
    signatures = {
        "CMS": {
            "WordPress": [
                r"wp-content",
                r"wp-includes",
                r"wordpress",
            ],
            "Joomla": [
                r"joomla",
                r"/media/system/js/",
            ],
            "Drupal": [
                r"drupal",
                r"sites/default/files",
            ],
        },

        "Framework": {
            "Django": [
                r"csrfmiddlewaretoken",
                r"__admin_media_prefix__",
            ],
            "Laravel": [
                r"laravel_session",
            ],
            "React": [
                r"react",
                r"__REACT",
            ],
            "Vue.js": [
                r"vue",
                r"__VUE__",
            ],
            "Next.js": [
                r"__NEXT_DATA__",
                r"_next/static",
            ],
            "Nuxt.js": [
                r"__NUXT__",
                r"_nuxt/",
            ],
        },

        "JavaScript Library": {
            "jQuery": [
                r"jquery",
            ],
            "Bootstrap": [
                r"bootstrap",
            ],
            "Tailwind CSS": [
                r"tailwindcss",
            ],
        },

        "Analytics": {
            "Google Analytics": [
                r"google-analytics.com",
                r"googletagmanager.com",
                r"gtag\(",
            ],
            "Hotjar": [
                r"hotjar.com",
            ],
        },
    }

    detected = []

    console.print(
        Panel(
            f"[bold cyan]Target:[/bold cyan] {url}\n"
            f"[bold cyan]Timeout:[/bold cyan] {timeout}s",
            title="[bold white]Technology Detection[/bold white]",
            border_style="cyan",
        )
    )

    try:
        with console.status(
            "[bold cyan]Analyzing website...",
            spinner="dots",
        ):
            response = requests.get(
                url,
                timeout=timeout,
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; WebAnalyzer/1.0)"
                },
                allow_redirects=True,
            )

        html = response.text
        headers = response.headers

        # Search HTML and response headers
        content = html + "\n" + str(headers)

        # Detect technologies
        for category, technologies in signatures.items():
            for technology, patterns in technologies.items():
                for pattern in patterns:
                    if re.search(
                        pattern,
                        content,
                        re.IGNORECASE,
                    ):
                        detected.append((category, technology))
                        break

        # Server detection
        server = headers.get("Server")
        if server:
            detected.append(("Web Server", server))

        # Programming language detection
        powered_by = headers.get("X-Powered-By")
        if powered_by:
            detected.append(("Backend Technology", powered_by))

        # Cloudflare detection
        if (
            "cloudflare" in headers.get("Server", "").lower()
            or "cf-ray" in headers
        ):
            detected.append(("CDN / Proxy", "Cloudflare"))

    except requests.exceptions.Timeout:
        console.print(
            "[bold red]Request timed out.[/bold red]"
        )
        raise typer.Exit(code=1)

    except requests.exceptions.ConnectionError:
        console.print(
            "[bold red]Could not connect to the website.[/bold red]"
        )
        raise typer.Exit(code=1)

    except requests.exceptions.RequestException as e:
        console.print(
            f"[bold red]Request error:[/bold red] {e}"
        )
        raise typer.Exit(code=1)

    # Remove duplicate results
    detected = list(dict.fromkeys(detected))

    # Display results
    table = Table(
        title="[bold cyan]Detected Technologies[/bold cyan]",
        box=box.ROUNDED,
        show_lines=True,
    )

    table.add_column("#", style="dim", justify="center")
    table.add_column("Category", style="cyan")
    table.add_column("Technology", style="green")

    if detected:
        for index, (category, technology) in enumerate(
            detected,
            start=1,
        ):
            table.add_row(
                str(index),
                category,
                technology,
            )

        console.print(
            Panel(
                table,
                border_style="green",
                subtitle="[bold green]Detection completed[/bold green]",
            )
        )

    else:
        console.print(
            Panel(
                "[yellow]No known technologies detected.[/yellow]",
                title="[bold yellow]Detection Result[/bold yellow]",
                border_style="yellow",
            )
        )

    # Summary
    summary = Table(box=box.SIMPLE)
    summary.add_column("Metric", style="cyan")
    summary.add_column("Value", style="white")

    summary.add_row("Website", response.url)
    summary.add_row("HTTP Status", str(response.status_code))
    summary.add_row("Technologies Found", str(len(detected)))

    console.print(
        Panel(
            summary,
            title="[bold green]Scan Summary[/bold green]",
            border_style="green",
        )
    )




if __name__ == "__main__":
    app()
