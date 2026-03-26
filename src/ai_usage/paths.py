"""Cross-platform path resolution for AI tool data directories.

Scans for all known VS Code variants (stable, Insiders, Cursor, VSCodium,
Windsurf) and Flatpak installs. Returns all paths that exist on disk so
data from multiple editors is collected.
"""

from __future__ import annotations

import os
import platform
from pathlib import Path

# VS Code variant directory names (used in user-data path)
_VSCODE_VARIANTS = [
    "Code",              # VS Code stable
    "Code - Insiders",   # VS Code Insiders
    "Cursor",            # Cursor editor
    "VSCodium",          # VSCodium
    "Windsurf",          # Windsurf editor
]

# Flatpak app IDs for Linux
_FLATPAK_APP_IDS = [
    "com.visualstudio.code",
    "com.visualstudio.code-insiders",
    "com.vscodium.codium",
]


def _base_dirs() -> list[Path]:
    """Return base config directories for the current OS."""
    system = platform.system()
    home = Path.home()


    if system == "Windows":
        appdata = Path(os.environ.get("APPDATA", str(home / "AppData" / "Roaming")))
        return [appdata]

    if system == "Darwin":
        return [home / "Library" / "Application Support"]

    # Linux — check XDG + Flatpak
    xdg = Path(os.environ.get("XDG_CONFIG_HOME", str(home / ".config")))
    dirs = [xdg]

    # Flatpak sandboxed apps
    flatpak_base = home / ".var" / "app"
    for app_id in _FLATPAK_APP_IDS:
        flatpak_config = flatpak_base / app_id / "config"
        if flatpak_config.exists():
            dirs.append(flatpak_config)

    return dirs


def all_vscode_global_storages() -> list[Path]:
    """Return all existing VS Code globalStorage paths across all editor variants.

    Checks VS Code stable, Insiders, Cursor, VSCodium, Windsurf, and
    Flatpak installs on Linux. Returns only paths that exist on disk.
    """
    override = os.environ.get("VSCODE_GLOBAL_STORAGE")
    if override:
        return [Path(override)]

    found = []
    for base in _base_dirs():
        for variant in _VSCODE_VARIANTS:
            gs = base / variant / "User" / "globalStorage"
            if gs.exists():
                found.append(gs)

    return found


def vscode_global_storage() -> Path:
    """Return the primary VS Code globalStorage path (first found).

    For backward compatibility. Prefer all_vscode_global_storages() to
    collect data from all editor variants.
    """
    override = os.environ.get("VSCODE_GLOBAL_STORAGE")
    if override:
        return Path(override)

    all_paths = all_vscode_global_storages()
    if all_paths:
        return all_paths[0]

    # Fallback: return the default path even if it doesn't exist
    system = platform.system()
    home = Path.home()
    if system == "Windows":
        appdata = Path(os.environ.get("APPDATA", str(home / "AppData" / "Roaming")))
        return appdata / "Code" / "User" / "globalStorage"
    if system == "Darwin":
        return home / "Library" / "Application Support" / "Code" / "User" / "globalStorage"
    xdg = os.environ.get("XDG_CONFIG_HOME", str(home / ".config"))
    return Path(xdg) / "Code" / "User" / "globalStorage"


def claude_data_dir() -> Path:
    """Resolve Claude Code data directory.

    Claude Code uses ~/.claude on all platforms (including Windows where
    ~ is %USERPROFILE%). Respects CLAUDE_HOME env var override.
    """
    override = os.environ.get("CLAUDE_HOME")
    if override:
        return Path(override)
    return Path.home() / ".claude"


def copilot_cli_session_dir() -> Path:
    """Resolve Copilot CLI session-state directory.

    Respects COPILOT_SESSION_DIR env var override.
    """
    override = os.environ.get("COPILOT_SESSION_DIR")
    if override:
        return Path(override)
    system = platform.system()
    home = Path.home()
    if system == "Windows":
        localappdata = Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")))
        return localappdata / "copilot" / "session-state"
    return home / ".copilot" / "session-state"
