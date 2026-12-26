"""Configuration loader for bizdocgen.

Reads settings (including the Gemini API key) exclusively from a JSON config
file so credentials are never implicitly pulled from environment variables.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_FILENAME = "config.json"
PLACEHOLDER_KEY = "YOUR_GEMINI_API_KEY"


@dataclass(frozen=True)
class AppConfig:
    """Validated runtime configuration loaded from config.json."""

    gemini_api_key: str
    default_format: str = "both"
    default_out_dir: str = "./docs_output"
    request_timeout_seconds: int = 120
    max_retries: int = 3
    extra_excluded_dirs: tuple[str, ...] = field(default_factory=tuple)
    source_path: Path | None = None


def _candidate_config_paths(explicit_path: str | Path | None = None) -> list[Path]:
    if explicit_path is not None:
        return [Path(explicit_path).expanduser().resolve()]

    # 1. Current working directory
    cwd_candidate = Path.cwd().resolve() / CONFIG_FILENAME
    # 2. BizDocGen package root (works when invoked against another repo)
    pkg_root_candidate = Path(__file__).resolve().parent.parent / CONFIG_FILENAME

    paths = [cwd_candidate]
    if pkg_root_candidate != cwd_candidate:
        paths.append(pkg_root_candidate)
    return paths


def resolve_config_path(explicit_path: str | Path | None = None) -> Path:
    """Locate the config file or raise a clear FileNotFoundError."""
    candidates = _candidate_config_paths(explicit_path)
    for candidate in candidates:
        if candidate.is_file():
            return candidate

    searched = ", ".join(str(p) for p in candidates)
    raise FileNotFoundError(
        f"Configuration file not found (searched: {searched}). "
        f"Copy config.example.json to config.json and set 'gemini_api_key', "
        f"or pass --config <path>."
    )


def load_config(config_path: str | Path | None = None) -> AppConfig:
    """Load and validate configuration strictly from config.json."""
    resolved = resolve_config_path(config_path)

    try:
        raw = json.loads(resolved.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in config file {resolved}: {exc}") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not read config file {resolved}: {exc}") from exc

    if not isinstance(raw, dict):
        raise ValueError(f"Config file {resolved} must contain a JSON object.")

    api_key = raw.get("gemini_api_key")
    if not isinstance(api_key, str) or not api_key.strip() or api_key.strip() == PLACEHOLDER_KEY:
        raise ValueError(
            f"Config file {resolved} must contain a valid non-empty 'gemini_api_key' "
            f"(replace '{PLACEHOLDER_KEY}' with your actual key)."
        )

    default_format = str(raw.get("default_format", "both")).lower()
    if default_format not in ("docx", "html", "both"):
        raise ValueError(
            f"Invalid 'default_format' in {resolved}: {default_format!r}. "
            "Must be 'docx', 'html', or 'both'."
        )

    default_out_dir = str(raw.get("default_out_dir", "./docs_output"))
    timeout = int(raw.get("request_timeout_seconds", 120))
    max_retries = int(raw.get("max_retries", 3))
    if max_retries < 1:
        raise ValueError(f"'max_retries' in {resolved} must be >= 1.")

    excluded = raw.get("extra_excluded_dirs", [])
    if not isinstance(excluded, list) or not all(isinstance(x, str) for x in excluded):
        raise ValueError(f"'extra_excluded_dirs' in {resolved} must be a list of strings.")

    return AppConfig(
        gemini_api_key=api_key.strip(),
        default_format=default_format,
        default_out_dir=default_out_dir,
        request_timeout_seconds=timeout,
        max_retries=max_retries,
        extra_excluded_dirs=tuple(excluded),
        source_path=resolved,
    )


def apply_api_key_for_sdk(config: AppConfig) -> None:
    """Inject the config-file API key into the process environment for the SDK.

    The key is always sourced strictly from config.json—never read from the
    user's shell environment.
    """
    os.environ["GEMINI_API_KEY"] = config.gemini_api_key
