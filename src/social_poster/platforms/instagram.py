"""Instagram Graph API uploader using Meta Resumable Upload for Reels."""

import time
from pathlib import Path
from typing import Callable

import requests

from social_poster.auth.instagram_auth import get_credentials, run_oauth_flow
from social_poster.config import is_platform_configured
from social_poster.platforms.base import BaseUploader, UploadResult

GRAPH_API_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"
RUPLOAD_BASE = "https://rupload.facebook.com/video-upload"
CHUNK_SIZE = 4 * 1024 * 1024  # 4MB chunks


class InstagramUploader(BaseUploader):

    @property
    def platform_name(self) -> str:
        return "Instagram"

    @property
    def max_file_size_mb(self) -> int:
        return 100

    @property
    def max_duration_seconds(self) -> int:
        return 90

    def authenticate(self) -> None:
        creds = get_credentials()
        if not creds:
            raise RuntimeError(
                "Instagram not configured. Run: social-poster setup instagram"
            )
        self._credentials = creds

    def is_configured(self) -> bool:
        return is_platform_configured("instagram")

    def upload(
        self,
        file_path: Path,
        title: str,
        description: str,
        progress_callback: Callable[[int], None] | None = None,
    ) -> UploadResult:
        try:
            self.authenticate()
            access_token = self._credentials["access_token"]
            ig_account_id = self._credentials["ig_account_id"]
            file_size = file_path.stat().st_size

            # Step 1: Initialize resumable upload session
            init_resp = requests.post(
                f"{GRAPH_BASE}/{ig_account_id}/media",
                params={"access_token": access_token},
                json={
                    "media_type": "REELS",
                    "caption": f"{title}\n\n{description}" if description else title,
                    "upload_type": "resumable",
                },
            )
            init_resp.raise_for_status()
            container_id = init_resp.json()["id"]

            # The upload URI is returned in the response
            upload_url = init_resp.json().get("uri")

            if upload_url:
                # Resumable upload path
                self._resumable_upload(
                    upload_url, file_path, file_size, access_token, progress_callback
                )
            else:
                # Fallback: single-request upload via the video endpoint
                self._single_upload(
                    container_id, file_path, file_size, access_token, progress_callback
                )

            # Step 2: Poll for upload completion
            self._wait_for_processing(container_id, access_token)

            # Step 3: Publish the container
            publish_resp = requests.post(
                f"{GRAPH_BASE}/{ig_account_id}/media_publish",
                params={"access_token": access_token},
                json={"creation_id": container_id},
            )
            publish_resp.raise_for_status()
            media_id = publish_resp.json()["id"]

            # Get permalink
            permalink = self._get_permalink(media_id, access_token)

            return UploadResult(
                platform="Instagram",
                success=True,
                url=permalink,
                metadata={"media_id": media_id, "container_id": container_id},
            )

        except Exception as e:
            return UploadResult(
                platform="Instagram",
                success=False,
                error=str(e),
            )

    def _resumable_upload(
        self,
        upload_url: str,
        file_path: Path,
        file_size: int,
        access_token: str,
        progress_callback: Callable[[int], None] | None,
    ) -> None:
        """Upload file in chunks to the resumable upload endpoint."""
        uploaded = 0
        with open(file_path, "rb") as f:
            while uploaded < file_size:
                chunk = f.read(CHUNK_SIZE)
                end = uploaded + len(chunk) - 1
                resp = requests.put(
                    upload_url,
                    headers={
                        "Authorization": f"OAuth {access_token}",
                        "Content-Type": "application/octet-stream",
                        "Content-Range": f"bytes {uploaded}-{end}/{file_size}",
                    },
                    data=chunk,
                )
                resp.raise_for_status()
                uploaded += len(chunk)
                if progress_callback:
                    progress_callback(uploaded)

    def _single_upload(
        self,
        container_id: str,
        file_path: Path,
        file_size: int,
        access_token: str,
        progress_callback: Callable[[int], None] | None,
    ) -> None:
        """Upload the entire file in a single request (fallback)."""
        with open(file_path, "rb") as f:
            data = f.read()
        resp = requests.put(
            f"{RUPLOAD_BASE}/{container_id}",
            headers={
                "Authorization": f"OAuth {access_token}",
                "Content-Type": "video/mp4",
            },
            data=data,
        )
        resp.raise_for_status()
        if progress_callback:
            progress_callback(file_size)

    def _wait_for_processing(
        self, container_id: str, access_token: str, timeout: int = 300
    ) -> None:
        """Poll the container status until it's ready to publish."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            resp = requests.get(
                f"{GRAPH_BASE}/{container_id}",
                params={
                    "access_token": access_token,
                    "fields": "status_code,status",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            status_code = data.get("status_code")

            if status_code == "FINISHED":
                return
            if status_code == "ERROR":
                raise RuntimeError(
                    f"Instagram processing failed: {data.get('status', 'unknown error')}"
                )
            time.sleep(5)

        raise TimeoutError("Instagram processing timed out")

    def _get_permalink(self, media_id: str, access_token: str) -> str | None:
        """Fetch the permalink for a published media item."""
        resp = requests.get(
            f"{GRAPH_BASE}/{media_id}",
            params={
                "access_token": access_token,
                "fields": "permalink",
            },
        )
        if resp.status_code == 200:
            return resp.json().get("permalink")
        return None

    @staticmethod
    def setup_interactive() -> None:
        """Interactive setup: prompts for Meta app credentials."""
        from rich.console import Console

        console = Console()
        console.print("\n[bold]Instagram Setup[/bold]")
        console.print("1. Go to https://developers.facebook.com/apps/")
        console.print("2. Create a Meta app with Instagram Graph API access")
        console.print(
            "3. Add 'Instagram Content Publishing' permission"
        )
        console.print(
            "4. Your Instagram account must be a Professional account "
            "linked to a Facebook Page\n"
        )

        app_id = input("Meta App ID: ").strip()
        app_secret = input("Meta App Secret: ").strip()

        run_oauth_flow(app_id, app_secret)
        console.print("[green]Instagram configured successfully![/green]")
