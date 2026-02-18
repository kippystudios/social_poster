"""Concurrent upload engine using ThreadPoolExecutor."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from rich.console import Console

from social_poster.platforms.base import BaseUploader, UploadResult
from social_poster.utils.progress import create_upload_progress


def upload_to_all(
    uploaders: list[BaseUploader],
    file_path: Path,
    title: str,
    description: str,
) -> list[UploadResult]:
    """
    Upload a video to multiple platforms concurrently.

    Each platform runs in its own thread. Progress bars update in real time.
    One platform's failure never blocks the others.
    """
    console = Console()
    file_size = file_path.stat().st_size
    results: list[UploadResult] = []

    progress = create_upload_progress()

    # Map futures to their platform names for tracking
    task_ids = {}
    with progress:
        for uploader in uploaders:
            tid = progress.add_task(
                uploader.platform_name,
                total=file_size,
                platform=uploader.platform_name,
            )
            task_ids[uploader.platform_name] = tid

        def _do_upload(uploader: BaseUploader) -> UploadResult:
            tid = task_ids[uploader.platform_name]

            def on_progress(bytes_uploaded: int) -> None:
                progress.update(tid, completed=bytes_uploaded)

            return uploader.upload(
                file_path=file_path,
                title=title,
                description=description,
                progress_callback=on_progress,
            )

        with ThreadPoolExecutor(max_workers=len(uploaders)) as executor:
            futures = {
                executor.submit(_do_upload, u): u.platform_name
                for u in uploaders
            }
            for future in as_completed(futures):
                platform = futures[future]
                try:
                    result = future.result()
                except Exception as e:
                    result = UploadResult(
                        platform=platform, success=False, error=str(e)
                    )
                results.append(result)

    # Print summary
    console.print()
    for result in results:
        if result.success:
            console.print(
                f"  [green]✓[/green] {result.platform}: {result.url}"
            )
        else:
            console.print(
                f"  [red]✗[/red] {result.platform}: {result.error}"
            )

    return results
