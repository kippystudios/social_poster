"""YouTube Data API v3 uploader with resumable uploads."""

from pathlib import Path
from typing import Callable

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from social_poster.auth.youtube_auth import get_credentials, run_oauth_flow
from social_poster.config import is_platform_configured
from social_poster.platforms.base import BaseUploader, UploadResult

CHUNK_SIZE = 10 * 1024 * 1024  # 10MB chunks


class YouTubeUploader(BaseUploader):

    @property
    def platform_name(self) -> str:
        return "YouTube"

    @property
    def max_file_size_mb(self) -> int:
        return 256 * 1024  # 256GB

    @property
    def max_duration_seconds(self) -> int:
        return 43200  # 12 hours

    def authenticate(self) -> None:
        creds = get_credentials()
        if not creds:
            raise RuntimeError(
                "YouTube not configured. Run: social-poster setup youtube"
            )
        self._credentials = creds

    def is_configured(self) -> bool:
        return is_platform_configured("youtube")

    def upload(
        self,
        file_path: Path,
        title: str,
        description: str,
        progress_callback: Callable[[int], None] | None = None,
    ) -> UploadResult:
        try:
            self.authenticate()
            service = build("youtube", "v3", credentials=self._credentials)

            body = {
                "snippet": {
                    "title": title,
                    "description": description,
                    "categoryId": "22",  # People & Blogs
                },
                "status": {
                    "privacyStatus": "private",
                    "selfDeclaredMadeForKids": False,
                },
            }

            media = MediaFileUpload(
                str(file_path),
                mimetype="video/mp4",
                resumable=True,
                chunksize=CHUNK_SIZE,
            )

            request = service.videos().insert(
                part="snippet,status",
                body=body,
                media_body=media,
            )

            response = None
            while response is None:
                status, response = request.next_chunk()
                if status and progress_callback:
                    progress_callback(int(status.resumable_progress))

            video_id = response["id"]
            # Signal completion
            if progress_callback:
                progress_callback(file_path.stat().st_size)

            return UploadResult(
                platform="YouTube",
                success=True,
                url=f"https://youtu.be/{video_id}",
                metadata={"video_id": video_id, "privacy": "private"},
            )

        except Exception as e:
            return UploadResult(
                platform="YouTube",
                success=False,
                error=str(e),
            )

    @staticmethod
    def setup_interactive() -> None:
        """Interactive setup: prompts for client secrets file path."""
        from rich.console import Console

        console = Console()
        console.print("\n[bold]YouTube Setup[/bold]")
        console.print(
            "1. Go to https://console.cloud.google.com/apis/credentials"
        )
        console.print("2. Create an OAuth 2.0 Client ID (Desktop application)")
        console.print("3. Download the client secrets JSON file\n")

        path = input("Path to client_secret.json: ").strip()
        path = Path(path).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        console.print("Opening browser for Google authorization...")
        run_oauth_flow(str(path))
        console.print("[green]YouTube configured successfully![/green]")
