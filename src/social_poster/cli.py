"""Click CLI — upload, setup, and status commands."""

from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from social_poster.platforms import PLATFORMS, get_uploader, get_all_uploaders
from social_poster.validator import validate_video
from social_poster.orchestrator import upload_to_all

console = Console()


@click.group()
@click.version_option(package_name="social-poster")
def cli():
    """Upload videos simultaneously to YouTube, Instagram, and Twitter/X."""


@cli.command()
@click.option("-f", "--file", "file_path", required=True, type=click.Path(exists=True), help="Path to video file")
@click.option("-t", "--title", required=True, help="Video title")
@click.option("-d", "--description", default="", help="Video description")
@click.option("-p", "--platforms", "platform_names", default=None, help="Comma-separated platforms (default: all configured)")
@click.option("--dry-run", is_flag=True, help="Validate only, don't upload")
def upload(file_path: str, title: str, description: str, platform_names: str | None, dry_run: bool):
    """Upload a video to social media platforms."""
    video = Path(file_path)

    # Resolve which platforms to use
    if platform_names:
        names = [n.strip().lower() for n in platform_names.split(",")]
        for name in names:
            if name not in PLATFORMS:
                console.print(f"[red]Unknown platform: {name}[/red]")
                console.print(f"Available: {', '.join(PLATFORMS)}")
                raise SystemExit(1)
        uploaders = [get_uploader(n) for n in names]
    else:
        uploaders = [u for u in get_all_uploaders() if u.is_configured()]

    if not uploaders:
        console.print("[yellow]No platforms configured.[/yellow]")
        console.print("Run [bold]social-poster setup <platform>[/bold] first.")
        raise SystemExit(1)

    # Validate
    platform_list = [u.platform_name for u in uploaders]
    console.print(f"Platforms: [bold]{', '.join(platform_list)}[/bold]")

    duration, errors = validate_video(video, uploaders)
    if errors:
        console.print("[red]Validation errors:[/red]")
        for err in errors:
            console.print(f"  • {err}")
        raise SystemExit(1)

    console.print(f"File: [bold]{video.name}[/bold] ({video.stat().st_size / 1024 / 1024:.1f}MB, {duration:.0f}s)")

    if dry_run:
        console.print("[green]Dry run passed — video is valid for all platforms.[/green]")
        return

    # Upload
    console.print()
    results = upload_to_all(uploaders, video, title, description)

    # Exit code: fail if any platform failed
    if any(not r.success for r in results):
        raise SystemExit(1)


@cli.command()
@click.argument("platform", type=click.Choice(list(PLATFORMS.keys()), case_sensitive=False))
def setup(platform: str):
    """Set up authentication for a platform."""
    uploader = get_uploader(platform)
    try:
        uploader.setup_interactive()
    except KeyboardInterrupt:
        console.print("\n[yellow]Setup cancelled.[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Setup failed: {e}[/red]")
        raise SystemExit(1)


@cli.command()
def status():
    """Show configuration status of all platforms."""
    table = Table(title="Platform Status")
    table.add_column("Platform", style="bold")
    table.add_column("Status")
    table.add_column("Max Size")
    table.add_column("Max Duration")

    for name, cls in PLATFORMS.items():
        uploader = cls()
        configured = uploader.is_configured()
        status_str = "[green]Configured[/green]" if configured else "[red]Not configured[/red]"
        table.add_row(
            uploader.platform_name,
            status_str,
            f"{uploader.max_file_size_mb}MB" if uploader.max_file_size_mb < 10000 else f"{uploader.max_file_size_mb // 1024}GB",
            f"{uploader.max_duration_seconds // 60}min" if uploader.max_duration_seconds >= 60 else f"{uploader.max_duration_seconds}s",
        )

    console.print(table)


if __name__ == "__main__":
    cli()
