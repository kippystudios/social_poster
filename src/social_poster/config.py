"""Configuration and secrets management with Fernet encryption."""

import os
import json
from pathlib import Path

import yaml
from cryptography.fernet import Fernet


CONFIG_DIR = Path.home() / ".social-poster"
CONFIG_FILE = CONFIG_DIR / "config.yaml"
SECRETS_FILE = CONFIG_DIR / "secrets.enc"
KEY_FILE = CONFIG_DIR / ".key"


def _ensure_config_dir() -> None:
    CONFIG_DIR.mkdir(mode=0o700, exist_ok=True)


def _get_or_create_key() -> bytes:
    """Get or create the Fernet encryption key."""
    _ensure_config_dir()
    if KEY_FILE.exists():
        return KEY_FILE.read_bytes()
    key = Fernet.generate_key()
    KEY_FILE.write_bytes(key)
    KEY_FILE.chmod(0o600)
    return key


def _get_fernet() -> Fernet:
    return Fernet(_get_or_create_key())


def load_config() -> dict:
    """Load the plaintext config (non-secret settings)."""
    if not CONFIG_FILE.exists():
        return {}
    with open(CONFIG_FILE) as f:
        return yaml.safe_load(f) or {}


def save_config(config: dict) -> None:
    """Save plaintext config."""
    _ensure_config_dir()
    with open(CONFIG_FILE, "w") as f:
        yaml.dump(config, f, default_flow_style=False)
    CONFIG_FILE.chmod(0o600)


def load_secrets() -> dict:
    """Load and decrypt the secrets store."""
    if not SECRETS_FILE.exists():
        return {}
    fernet = _get_fernet()
    encrypted = SECRETS_FILE.read_bytes()
    decrypted = fernet.decrypt(encrypted)
    return json.loads(decrypted)


def save_secrets(secrets: dict) -> None:
    """Encrypt and save the secrets store."""
    _ensure_config_dir()
    fernet = _get_fernet()
    data = json.dumps(secrets).encode()
    encrypted = fernet.encrypt(data)
    SECRETS_FILE.write_bytes(encrypted)
    SECRETS_FILE.chmod(0o600)


def get_platform_secrets(platform: str) -> dict:
    """Get secrets for a specific platform."""
    return load_secrets().get(platform, {})


def set_platform_secrets(platform: str, data: dict) -> None:
    """Set secrets for a specific platform."""
    secrets = load_secrets()
    secrets[platform] = data
    save_secrets(secrets)


def get_platform_config(platform: str) -> dict:
    """Get config for a specific platform."""
    return load_config().get(platform, {})


def set_platform_config(platform: str, data: dict) -> None:
    """Set config for a specific platform."""
    config = load_config()
    config[platform] = data
    save_config(config)


def is_platform_configured(platform: str) -> bool:
    """Check if a platform has stored credentials."""
    secrets = load_secrets()
    return bool(secrets.get(platform))


def clear_platform(platform: str) -> None:
    """Remove all config and secrets for a platform."""
    config = load_config()
    config.pop(platform, None)
    save_config(config)

    secrets = load_secrets()
    secrets.pop(platform, None)
    save_secrets(secrets)
