"""Video file validation (format, size, duration)."""

from pathlib import Path

from moviepy import VideoFileClip

SUPPORTED_FORMATS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


def validate_video(file_path: Path, platforms: list | None = None) -> tuple[float, list[str]]:
    """
    Validate a video file for uploading.

    Args:
        file_path: Path to the video file.
        platforms: Optional list of platform uploaders to check against.

    Returns:
        Tuple of (duration_seconds, list_of_errors).
    """
    errors: list[str] = []

    if not file_path.exists():
        return 0.0, [f"File not found: {file_path}"]

    if file_path.suffix.lower() not in SUPPORTED_FORMATS:
        errors.append(
            f"Unsupported format '{file_path.suffix}'. "
            f"Supported: {', '.join(sorted(SUPPORTED_FORMATS))}"
        )
        return 0.0, errors

    try:
        clip = VideoFileClip(str(file_path))
        duration = clip.duration
        clip.close()
    except Exception as e:
        return 0.0, [f"Could not read video file: {e}"]

    if duration < 1:
        errors.append("Video is too short (less than 1 second)")

    # Check platform-specific limits
    if platforms:
        for uploader in platforms:
            errors.extend(uploader.validate_for_platform(file_path, duration))

    return duration, errors
