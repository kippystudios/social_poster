"""Google OAuth 2.0 flow for YouTube Data API v3."""

import json

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

from social_poster.config import get_platform_secrets, set_platform_secrets

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def run_oauth_flow(client_secrets_path: str) -> Credentials:
    """
    Run the Google OAuth 2.0 installed-app flow.

    Opens a browser for user consent, exchanges the code for tokens,
    and stores the credentials encrypted.
    """
    flow = InstalledAppFlow.from_client_secrets_file(client_secrets_path, SCOPES)
    credentials = flow.run_local_server(port=8080, prompt="consent")

    # Store tokens
    token_data = {
        "token": credentials.token,
        "refresh_token": credentials.refresh_token,
        "token_uri": credentials.token_uri,
        "client_id": credentials.client_id,
        "client_secret": credentials.client_secret,
        "scopes": list(credentials.scopes or SCOPES),
    }

    # Also store the client secrets JSON for future refresh
    with open(client_secrets_path) as f:
        client_config = json.load(f)

    set_platform_secrets("youtube", {
        "tokens": token_data,
        "client_config": client_config,
    })

    return credentials


def get_credentials() -> Credentials | None:
    """Load stored YouTube credentials, refreshing if expired."""
    secrets = get_platform_secrets("youtube")
    if not secrets or "tokens" not in secrets:
        return None

    token_data = secrets["tokens"]
    credentials = Credentials(
        token=token_data["token"],
        refresh_token=token_data.get("refresh_token"),
        token_uri=token_data["token_uri"],
        client_id=token_data["client_id"],
        client_secret=token_data["client_secret"],
        scopes=token_data.get("scopes", SCOPES),
    )

    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
        # Update stored token
        token_data["token"] = credentials.token
        secrets["tokens"] = token_data
        set_platform_secrets("youtube", secrets)

    return credentials
