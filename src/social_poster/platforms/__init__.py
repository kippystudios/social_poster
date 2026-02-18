"""Platform registry — central access to all uploaders."""

from social_poster.platforms.base import BaseUploader
from social_poster.platforms.youtube import YouTubeUploader
from social_poster.platforms.instagram import InstagramUploader
from social_poster.platforms.twitter import TwitterUploader

PLATFORMS: dict[str, type[BaseUploader]] = {
    "youtube": YouTubeUploader,
    "instagram": InstagramUploader,
    "twitter": TwitterUploader,
}


def get_uploader(name: str) -> BaseUploader:
    """Get an uploader instance by platform name."""
    cls = PLATFORMS.get(name.lower())
    if not cls:
        raise ValueError(
            f"Unknown platform '{name}'. Available: {', '.join(PLATFORMS)}"
        )
    return cls()


def get_all_uploaders() -> list[BaseUploader]:
    """Get instances of all registered uploaders."""
    return [cls() for cls in PLATFORMS.values()]


def get_configured_uploaders() -> list[BaseUploader]:
    """Get instances of only the configured uploaders."""
    return [cls() for cls in PLATFORMS.values() if cls().is_configured()]
