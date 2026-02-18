# Social Poster

CLI tool to upload videos simultaneously to YouTube, Instagram, and Twitter/X.

## Installation

```bash
cd social-poster
pip install -e .
```

## Quick Start

```bash
# Set up each platform (one-time)
social-poster setup youtube
social-poster setup instagram
social-poster setup twitter

# Upload to all configured platforms
social-poster upload -f video.mp4 -t "My Video" -d "Description here"

# Upload to specific platforms only
social-poster upload -f video.mp4 -t "My Video" -p youtube,twitter

# Validate without uploading
social-poster upload -f video.mp4 -t "My Video" --dry-run

# Check configuration status
social-poster status
```

## Platform Setup Guides

### YouTube

1. Go to [Google Cloud Console](https://console.cloud.google.com/apis/credentials)
2. Create a new project (or select existing)
3. Enable the **YouTube Data API v3**
4. Go to **Credentials** → **Create Credentials** → **OAuth Client ID**
5. Application type: **Desktop application**
6. Download the `client_secret.json` file
7. Run `social-poster setup youtube` and provide the path to the JSON file
8. A browser window opens for Google account authorization

Videos are uploaded as **private** by default. Change visibility on YouTube after upload.

### Instagram

1. Go to [Meta for Developers](https://developers.facebook.com/apps/)
2. Create a new app (type: **Business**)
3. Add the **Instagram Graph API** product
4. Under **App Review**, request `instagram_content_publish` permission
5. Your Instagram account must be a **Professional account** (Business or Creator)
6. Connect your Instagram account to a **Facebook Page**
7. Run `social-poster setup instagram` and enter your App ID and App Secret
8. A browser opens for Meta authorization

**Note:** Instagram tokens expire after 60 days. The tool auto-refreshes when possible. Re-run setup if your token expires.

### Twitter/X

1. Go to [Twitter Developer Portal](https://developer.twitter.com/en/portal/dashboard)
2. Create a new project and app
3. Under **User authentication settings**, click **Set up**
4. Enable **OAuth 2.0**
5. App type: **Native App**
6. Callback URL: `http://localhost:8777/callback`
7. Note your **Client ID** and **Client Secret**
8. Run `social-poster setup twitter` and enter both values
9. A browser opens for Twitter authorization

**Free tier limits:** 17 video uploads per 24-hour period.

## Platform Limits

| Platform | Max Size | Max Duration |
|----------|----------|--------------|
| YouTube | 256 GB | 12 hours |
| Instagram | 100 MB | 90 seconds |
| Twitter/X | 512 MB | 2 min 20 sec |

## How It Works

- Uploads run **concurrently** (one thread per platform)
- Each platform is **isolated** — one failure doesn't block others
- Progress bars show real-time upload status per platform
- Credentials are **encrypted at rest** using Fernet (in `~/.social-poster/`)
- Video files are validated against each platform's limits before uploading

## Configuration

All config and encrypted secrets are stored in `~/.social-poster/`:

```
~/.social-poster/
├── config.yaml      # Non-secret settings
├── secrets.enc      # Encrypted API tokens
└── .key             # Fernet encryption key
```
