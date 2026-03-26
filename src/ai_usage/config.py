"""Configuration loading: CLI flags > env vars > TOML file > defaults."""

from __future__ import annotations

import os
import sys
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomli as tomllib
    except ImportError:
        tomllib = None  # type: ignore[assignment]

DEFAULT_CONFIG_PATH = Path.home() / ".ai-usage" / "config.toml"

# Mapping: env var name -> (config field name, type)
_ENV_VARS: dict[str, tuple[str, type]] = {
    "COPILOT_ENTERPRISE_SEAT_USD_PER_MONTH": ("copilot_enterprise_seat_usd_per_month", float),
    "COPILOT_PREMIUM_REQUEST_USD": ("copilot_premium_request_usd", float),
    "COPILOT_ENTERPRISE_INCLUDED_REQUESTS_PER_MONTH": ("copilot_included_requests_per_month", float),
    "COPILOT_GPT54_XHIGH_MULTIPLIER": ("copilot_gpt54_xhigh_multiplier", float),
    "CLAUDE_OPUS46_INPUT_USD_PER_MTOK": ("claude_input_usd_per_mtok", float),
    "CLAUDE_OPUS46_OUTPUT_USD_PER_MTOK": ("claude_output_usd_per_mtok", float),
    "CLAUDE_OUTPUT_INPUT_RATIO": ("claude_output_input_ratio", float),
    "USD_INR_FALLBACK_30D": ("fx_fallback_rate", float),
}


@dataclass
class Config:
    """Application configuration with sensible defaults."""

    # General
    local_currency: str = "USD"
    fx_fallback_rate: float = 85.0
    providers: list[str] = field(default_factory=lambda: ["copilot", "claude", "mai"])

    # Copilot billing
    copilot_enterprise_seat_usd_per_month: float = 39.0
    copilot_premium_request_usd: float = 0.04
    copilot_included_requests_per_month: float = 1000.0
    copilot_gpt54_xhigh_multiplier: float = 50.0

    # Claude billing
    claude_output_input_ratio: float = 0.12
    claude_input_usd_per_mtok: Optional[float] = None
    claude_output_usd_per_mtok: Optional[float] = None

    # Runtime (set by CLI, not from config file)
    scope: Optional[str] = None
    output_format: str = "terminal"
    output_path: Optional[str] = None
    no_open: bool = False


def load_config(
    config_path: Optional[Path] = None,
    cli_overrides: Optional[dict] = None,
) -> Config:
    """Load config with priority: cli_overrides > env vars > TOML file > defaults."""
    cfg = Config()
    path = config_path or DEFAULT_CONFIG_PATH

    # Layer 1: TOML file
    if path.exists():
        if tomllib is None:
            warnings.warn(
                f"Config file found at {path} but 'tomli' package is not installed. "
                "Install it with: pip install tomli",
                stacklevel=2,
            )
        else:
            try:
                with open(path, "rb") as f:
                    data = tomllib.load(f)
                general = data.get("general", {})
                copilot = data.get("copilot", {})
                claude = data.get("claude", {})
                _apply_section(cfg, general, {
                    "local_currency": str, "fx_fallback_rate": float, "providers": list,
                })
                _apply_section(cfg, copilot, {
                    "enterprise_seat_usd_per_month": ("copilot_enterprise_seat_usd_per_month", float),
                    "premium_request_usd": ("copilot_premium_request_usd", float),
                    "included_requests_per_month": ("copilot_included_requests_per_month", float),
                    "gpt54_xhigh_multiplier": ("copilot_gpt54_xhigh_multiplier", float),
                })
                _apply_section(cfg, claude, {
                    "output_input_ratio": ("claude_output_input_ratio", float),
                    "input_usd_per_mtok": ("claude_input_usd_per_mtok", float),
                    "output_usd_per_mtok": ("claude_output_usd_per_mtok", float),
                })
            except Exception as exc:
                warnings.warn(f"Failed to parse config file {path}: {exc}", stacklevel=2)

    # Layer 2: Environment variables
    for env_name, (field_name, cast) in _ENV_VARS.items():
        val = os.environ.get(env_name)
        if val is not None:
            setattr(cfg, field_name, cast(val))

    # Layer 3: CLI overrides
    if cli_overrides:
        for key, value in cli_overrides.items():
            if hasattr(cfg, key) and value is not None:
                setattr(cfg, key, value)

    return cfg


def _apply_section(cfg: Config, data: dict, mapping: dict) -> None:
    for toml_key, target in mapping.items():
        if toml_key not in data:
            continue
        if isinstance(target, tuple):
            field_name, cast = target
        else:
            field_name = toml_key
            cast = target
        setattr(cfg, field_name, cast(data[toml_key]))
