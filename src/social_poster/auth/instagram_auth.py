"""Meta OAuth + token exchange for Instagram Graph API."""

import time
import webbrowser

import requests

from social_poster.config import get_platform_secrets, set_platform_secrets

GRAPH_API_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"


def run_oauth_flow(app_id: str, app_secret: str, redirect_uri: str = "https://localhost:8443/callback") -> dict:
    """
    Run the Meta OAuth flow for Instagram.

    1. Opens browser for user authorization.
    2. User pastes the redirect URL containing the code.
    3. Exchanges short-lived token for a long-lived token (60 days).
    4. Fetches the Instagram Business Account ID.
    """
    # Step 1: Authorization URL
    auth_url = (
        f"https://www.facebook.com/{GRAPH_API_VERSION}/dialog/oauth"
        f"?client_id={app_id}"
        f"&redirect_uri={redirect_uri}"
        f"&scope=instagram_basic,instagram_content_publish,pages_read_engagement"
        f"&response_type=code"
    )

    print(f"\nOpening browser for Meta authorization...")
    print(f"If the browser doesn't open, visit:\n{auth_url}\n")
    webbrowser.open(auth_url)

    code = input("Paste the 'code' parameter from the redirect URL: ").strip()

    # Step 2: Exchange code for short-lived token
    resp = requests.get(f"{GRAPH_BASE}/oauth/access_token", params={
        "client_id": app_id,
        "client_secret": app_secret,
        "redirect_uri": redirect_uri,
        "code": code,
    })
    resp.raise_for_status()
    short_token = resp.json()["access_token"]

    # Step 3: Exchange for long-lived token (60 days)
    resp = requests.get(f"{GRAPH_BASE}/oauth/access_token", params={
        "grant_type": "fb_exchange_token",
        "client_id": app_id,
        "client_secret": app_secret,
        "fb_exchange_token": short_token,
    })
    resp.raise_for_status()
    token_data = resp.json()
    long_token = token_data["access_token"]

    # Step 4: Get Instagram Business Account ID
    ig_account_id = _get_instagram_account_id(long_token)

    secrets = {
        "access_token": long_token,
        "app_id": app_id,
        "app_secret": app_secret,
        "ig_account_id": ig_account_id,
        "token_obtained_at": int(time.time()),
        "expires_in": token_data.get("expires_in", 5184000),  # 60 days default
    }
    set_platform_secrets("instagram", secrets)
    return secrets


def _get_instagram_account_id(access_token: str) -> str:
    """Fetch the Instagram Business Account ID via the Pages API."""
    # Get pages
    resp = requests.get(f"{GRAPH_BASE}/me/accounts", params={
        "access_token": access_token,
        "fields": "id,name,instagram_business_account",
    })
    resp.raise_for_status()
    pages = resp.json().get("data", [])

    for page in pages:
        ig = page.get("instagram_business_account")
        if ig:
            return ig["id"]

    raise ValueError(
        "No Instagram Business Account found. Ensure your Facebook Page "
        "is connected to an Instagram Professional account."
    )


def get_credentials() -> dict | None:
    """Load stored Instagram credentials, checking token expiry."""
    secrets = get_platform_secrets("instagram")
    if not secrets or "access_token" not in secrets:
        return None

    # Check if token is near expiry (within 7 days)
    obtained = secrets.get("token_obtained_at", 0)
    expires_in = secrets.get("expires_in", 5184000)
    remaining = (obtained + expires_in) - int(time.time())

    if remaining < 7 * 86400:
        # Try to refresh
        try:
            refreshed = _refresh_token(secrets)
            if refreshed:
                return refreshed
        except Exception:
            pass
        if remaining <= 0:
            return None

    return secrets


def _refresh_token(secrets: dict) -> dict | None:
    """Refresh a long-lived token (valid tokens can be refreshed once per day)."""
    resp = requests.get(f"{GRAPH_BASE}/oauth/access_token", params={
        "grant_type": "fb_exchange_token",
        "client_id": secrets["app_id"],
        "client_secret": secrets["app_secret"],
        "fb_exchange_token": secrets["access_token"],
    })
    if resp.status_code != 200:
        return None

    data = resp.json()
    secrets["access_token"] = data["access_token"]
    secrets["token_obtained_at"] = int(time.time())
    secrets["expires_in"] = data.get("expires_in", 5184000)
    set_platform_secrets("instagram", secrets)
    return secrets
