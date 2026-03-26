"""Cross-platform path resolution for AI tool data directories."""

from __future__ import annotations

import os
import platform
from pathlib import Path


def vscode_global_storage() -> Path:
    override = os.environ.get("VSCODE_GLOBAL_STORAGE")
    if override:
        return Path(override)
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
    override = os.environ.get("CLAUDE_HOME")
    if override:
        return Path(override)
    system = platform.system()
    home = Path.home()
    if system == "Windows":
        appdata = Path(os.environ.get("APPDATA", str(home / "AppData" / "Roaming")))
        return appdata / "claude"
    return home / ".claude"


def copilot_cli_session_dir() -> Path:
    override = os.environ.get("COPILOT_SESSION_DIR")
    if override:
        return Path(override)
    system = platform.system()
    home = Path.home()
    if system == "Windows":
        localappdata = Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")))
        return localappdata / "copilot" / "session-state"
    return home / ".copilot" / "session-state"
