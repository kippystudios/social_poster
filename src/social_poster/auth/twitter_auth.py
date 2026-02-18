"""Twitter/X OAuth 2.0 PKCE flow."""

import base64
import hashlib
import secrets
import time
import webbrowser
from urllib.parse import urlencode, urlparse, parse_qs

import requests

from social_poster.config import get_platform_secrets, set_platform_secrets

AUTH_URL = "https://twitter.com/i/oauth2/authorize"
TOKEN_URL = "https://api.twitter.com/2/oauth2/token"
SCOPES = "tweet.read tweet.write users.read media.upload offline.access"


def run_oauth_flow(client_id: str, client_secret: str, redirect_uri: str = "http://localhost:8777/callback") -> dict:
    """
    Run the Twitter/X OAuth 2.0 PKCE flow.

    1. Generate PKCE code verifier + challenge.
    2. Open browser for authorization.
    3. User pastes redirect URL.
    4. Exchange code for access + refresh tokens.
    """
    # PKCE
    code_verifier = secrets.token_urlsafe(64)[:128]
    code_challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(code_verifier.encode()).digest())
        .rstrip(b"=")
        .decode()
    )
    state = secrets.token_urlsafe(32)

    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": SCOPES,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }

    auth_url = f"{AUTH_URL}?{urlencode(params)}"
    print(f"\nOpening browser for Twitter/X authorization...")
    print(f"If the browser doesn't open, visit:\n{auth_url}\n")
    webbrowser.open(auth_url)

    redirect_response = input("Paste the full redirect URL after authorizing: ").strip()
    parsed = urlparse(redirect_response)
    qs = parse_qs(parsed.query)

    returned_state = qs.get("state", [None])[0]
    if returned_state != state:
        raise ValueError("State mismatch — possible CSRF attack")

    code = qs.get("code", [None])[0]
    if not code:
        raise ValueError("No authorization code found in redirect URL")

    # Exchange code for tokens
    auth_header = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    resp = requests.post(
        TOKEN_URL,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {auth_header}",
        },
        data={
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
            "code_verifier": code_verifier,
        },
    )
    resp.raise_for_status()
    token_data = resp.json()

    secrets_data = {
        "access_token": token_data["access_token"],
        "refresh_token": token_data.get("refresh_token"),
        "client_id": client_id,
        "client_secret": client_secret,
        "token_obtained_at": int(time.time()),
        "expires_in": token_data.get("expires_in", 7200),
    }
    set_platform_secrets("twitter", secrets_data)
    return secrets_data


def get_credentials() -> dict | None:
    """Load stored Twitter credentials, refreshing if expired."""
    creds = get_platform_secrets("twitter")
    if not creds or "access_token" not in creds:
        return None

    # Check expiry
    obtained = creds.get("token_obtained_at", 0)
    expires_in = creds.get("expires_in", 7200)
    if (obtained + expires_in) - int(time.time()) < 300:
        # Refresh
        refreshed = _refresh_token(creds)
        if refreshed:
            return refreshed
        return None

    return creds


def _refresh_token(creds: dict) -> dict | None:
    """Refresh the access token using the refresh token."""
    refresh_token = creds.get("refresh_token")
    if not refresh_token:
        return None

    client_id = creds["client_id"]
    client_secret = creds["client_secret"]
    auth_header = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()

    resp = requests.post(
        TOKEN_URL,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {auth_header}",
        },
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        },
    )
    if resp.status_code != 200:
        return None

    token_data = resp.json()
    creds["access_token"] = token_data["access_token"]
    creds["refresh_token"] = token_data.get("refresh_token", refresh_token)
    creds["token_obtained_at"] = int(time.time())
    creds["expires_in"] = token_data.get("expires_in", 7200)
    set_platform_secrets("twitter", creds)
    return creds
