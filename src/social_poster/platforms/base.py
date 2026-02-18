"""Abstract base class for platform uploaders."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


@dataclass
class UploadResult:
    """Result of a platform upload attempt."""

    platform: str
    success: bool
    url: str | None = None
    error: str | None = None
    metadata: dict[str, Any] | None = None


class BaseUploader(ABC):
    """Abstract uploader that all platform implementations must extend."""

    @property
    @abstractmethod
    def platform_name(self) -> str:
        """Human-readable platform name."""

    @property
    @abstractmethod
    def max_file_size_mb(self) -> int:
        """Maximum file size in megabytes."""

    @property
    @abstractmethod
    def max_duration_seconds(self) -> int:
        """Maximum video duration in seconds."""

    @abstractmethod
    def authenticate(self) -> None:
        """Load or refresh credentials. Raises if not configured."""

    @abstractmethod
    def upload(
        self,
        file_path: Path,
        title: str,
        description: str,
        progress_callback: Callable[[int], None] | None = None,
    ) -> UploadResult:
        """
        Upload a video file to the platform.

        Args:
            file_path: Path to the video file.
            title: Video title.
            description: Video description.
            progress_callback: Called with bytes uploaded so far.

        Returns:
            UploadResult with success/failure info.
        """

    @abstractmethod
    def is_configured(self) -> bool:
        """Check whether this platform has stored credentials."""

    def validate_for_platform(self, file_path: Path, duration: float) -> list[str]:
        """Return a list of validation errors specific to this platform."""
        errors = []
        size_mb = file_path.stat().st_size / (1024 * 1024)
        if size_mb > self.max_file_size_mb:
            errors.append(
                f"{self.platform_name}: file size {size_mb:.1f}MB exceeds "
                f"limit of {self.max_file_size_mb}MB"
            )
        if duration > self.max_duration_seconds:
            errors.append(
                f"{self.platform_name}: duration {duration:.0f}s exceeds "
                f"limit of {self.max_duration_seconds}s"
            )
        return errors
