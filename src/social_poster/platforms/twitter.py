"""Twitter/X API v2 uploader with chunked media upload."""

import time
from pathlib import Path
from typing import Callable

import requests

from social_poster.auth.twitter_auth import get_credentials, run_oauth_flow
from social_poster.config import is_platform_configured
from social_poster.platforms.base import BaseUploader, UploadResult

MEDIA_UPLOAD_URL = "https://upload.twitter.com/1.1/media/upload.json"
TWEET_URL = "https://api.twitter.com/2/tweets"
CHUNK_SIZE = 1 * 1024 * 1024  # 1MB chunks


class TwitterUploader(BaseUploader):

    @property
    def platform_name(self) -> str:
        return "Twitter/X"

    @property
    def max_file_size_mb(self) -> int:
        return 512

    @property
    def max_duration_seconds(self) -> int:
        return 140

    def authenticate(self) -> None:
        creds = get_credentials()
        if not creds:
            raise RuntimeError(
                "Twitter/X not configured. Run: social-poster setup twitter"
            )
        self._credentials = creds

    def is_configured(self) -> bool:
        return is_platform_configured("twitter")

    def upload(
        self,
        file_path: Path,
        title: str,
        description: str,
        progress_callback: Callable[[int], None] | None = None,
    ) -> UploadResult:
        try:
            self.authenticate()
            token = self._credentials["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
            file_size = file_path.stat().st_size

            # Step 1: INIT
            init_resp = requests.post(
                MEDIA_UPLOAD_URL,
                headers=headers,
                data={
                    "command": "INIT",
                    "total_bytes": file_size,
                    "media_type": "video/mp4",
                    "media_category": "tweet_video",
                },
            )
            init_resp.raise_for_status()
            media_id = init_resp.json()["media_id_string"]

            # Step 2: APPEND (chunked)
            segment = 0
            uploaded = 0
            with open(file_path, "rb") as f:
                while True:
                    chunk = f.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    resp = requests.post(
                        MEDIA_UPLOAD_URL,
                        headers=headers,
                        data={
                            "command": "APPEND",
                            "media_id": media_id,
                            "segment_index": segment,
                        },
                        files={"media_data": chunk},
                    )
                    resp.raise_for_status()
                    segment += 1
                    uploaded += len(chunk)
                    if progress_callback:
                        progress_callback(uploaded)

            # Step 3: FINALIZE
            finalize_resp = requests.post(
                MEDIA_UPLOAD_URL,
                headers=headers,
                data={
                    "command": "FINALIZE",
                    "media_id": media_id,
                },
            )
            finalize_resp.raise_for_status()

            # Step 4: Wait for processing if needed
            processing_info = finalize_resp.json().get("processing_info")
            if processing_info:
                self._wait_for_processing(media_id, headers)

            # Step 5: Create tweet with the media
            tweet_text = title
            if description:
                tweet_text = f"{title}\n\n{description}"

            tweet_resp = requests.post(
                TWEET_URL,
                headers={**headers, "Content-Type": "application/json"},
                json={
                    "text": tweet_text,
                    "media": {"media_ids": [media_id]},
                },
            )
            tweet_resp.raise_for_status()
            tweet_data = tweet_resp.json()["data"]
            tweet_id = tweet_data["id"]

            return UploadResult(
                platform="Twitter/X",
                success=True,
                url=f"https://x.com/i/status/{tweet_id}",
                metadata={"tweet_id": tweet_id, "media_id": media_id},
            )

        except Exception as e:
            return UploadResult(
                platform="Twitter/X",
                success=False,
                error=str(e),
            )

    def _wait_for_processing(
        self, media_id: str, headers: dict, timeout: int = 300
    ) -> None:
        """Poll for media processing completion."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            resp = requests.get(
                MEDIA_UPLOAD_URL,
                headers=headers,
                params={
                    "command": "STATUS",
                    "media_id": media_id,
                },
            )
            resp.raise_for_status()
            info = resp.json().get("processing_info", {})
            state = info.get("state")

            if state == "succeeded":
                return
            if state == "failed":
                raise RuntimeError(
                    f"Twitter media processing failed: {info.get('error', {})}"
                )

            wait = info.get("check_after_secs", 5)
            time.sleep(wait)

        raise TimeoutError("Twitter media processing timed out")

    @staticmethod
    def setup_interactive() -> None:
        """Interactive setup: prompts for Twitter API credentials."""
        from rich.console import Console

        console = Console()
        console.print("\n[bold]Twitter/X Setup[/bold]")
        console.print("1. Go to https://developer.twitter.com/en/portal/dashboard")
        console.print("2. Create a project and app")
        console.print(
            "3. Under 'User authentication settings', enable OAuth 2.0"
        )
        console.print(
            "4. Set type to 'Native App' and add redirect URI: "
            "http://localhost:8777/callback"
        )
        console.print("5. Note your Client ID and Client Secret\n")

        client_id = input("Client ID: ").strip()
        client_secret = input("Client Secret: ").strip()

        run_oauth_flow(client_id, client_secret)
        console.print("[green]Twitter/X configured successfully![/green]")
