"""Rich progress bar utilities for concurrent uploads."""

from rich.progress import (
    Progress,
    BarColumn,
    DownloadColumn,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)


def create_upload_progress() -> Progress:
    """Create a Rich progress bar configured for file uploads."""
    return Progress(
        TextColumn("[bold blue]{task.fields[platform]}", justify="right"),
        BarColumn(bar_width=30),
        "[progress.percentage]{task.percentage:>3.0f}%",
        DownloadColumn(),
        TransferSpeedColumn(),
        TimeRemainingColumn(),
    )
