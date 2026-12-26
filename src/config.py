"""Shared configuration loading and project-relative path resolution."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.json"


def load_config() -> dict[str, Any]:
    """Load the project JSON configuration and local environment variables."""
    load_dotenv(PROJECT_ROOT / ".env")
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Configuration file not found: {CONFIG_PATH}") from exc
    except OSError as exc:
        raise OSError(f"Unable to read configuration file: {CONFIG_PATH}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON in configuration file {CONFIG_PATH} "
            f"at line {exc.lineno}, column {exc.colno}."
        ) from exc

    if not isinstance(config, dict):
        raise ValueError(
            f"Configuration file must contain a JSON object: {CONFIG_PATH}"
        )
    return config


def resolve_config_path(
    config: Mapping[str, Any],
    key: str,
    default: str,
) -> Path:
    """Resolve a configured path, using the project root for relative paths."""
    paths = config.get("paths", {})
    if not isinstance(paths, dict):
        raise ValueError("The 'paths' setting in config.json must be an object.")

    configured_path = paths.get(key, default)
    if not isinstance(configured_path, str) or not configured_path.strip():
        raise ValueError(f"The 'paths.{key}' setting must be a non-empty string.")

    path = Path(configured_path).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path
