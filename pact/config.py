"""Pact Config — centralized configuration management.

Handles API key resolution with a clear priority chain:
    1. Explicit --api-key flag (highest priority)
    2. ANTHROPIC_API_KEY environment variable
    3. ~/.pactrc config file (lowest priority)

This means `pact setup` saves your key once, and every command just works.
"""
import os
import json
import time
from pathlib import Path


CONFIG_PATH = Path.home() / ".pactrc"


def get_config_path() -> Path:
    """Return the path to the Pact config file."""
    return CONFIG_PATH


def load_config() -> dict:
    """Load config from ~/.pactrc. Returns empty dict if not found."""
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text())
        except (json.JSONDecodeError, IOError):
            return {}
    return {}


def save_config(config: dict):
    """Save config to ~/.pactrc."""
    config["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ")
    CONFIG_PATH.write_text(json.dumps(config, indent=2) + "\n")


def get_api_key(explicit_key: str = None) -> str | None:
    """Resolve API key with priority: explicit > env var > config file.

    Args:
        explicit_key: Key passed via --api-key flag (highest priority)

    Returns:
        API key string, or None if not found anywhere.
    """
    # 1. Explicit flag
    if explicit_key:
        return explicit_key

    # 2. Environment variable
    env_key = os.environ.get("ANTHROPIC_API_KEY")
    if env_key:
        return env_key

    # 3. Config file
    config = load_config()
    return config.get("api_key")


def get_provider() -> str:
    """Get the configured AI provider. Defaults to 'anthropic'."""
    config = load_config()
    return config.get("api_provider", "anthropic")


def is_configured() -> bool:
    """Check if Pact has been configured with an API key."""
    return get_api_key() is not None
