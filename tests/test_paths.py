from pathlib import Path
from ai_usage.paths import (
    vscode_global_storage,
    all_vscode_global_storages,
    claude_data_dir,
    copilot_cli_session_dir,
)


def test_vscode_override(monkeypatch):
    monkeypatch.setenv("VSCODE_GLOBAL_STORAGE", "/custom/path")
    assert vscode_global_storage() == Path("/custom/path")


def test_vscode_override_returns_list(monkeypatch):
    monkeypatch.setenv("VSCODE_GLOBAL_STORAGE", "/custom/path")
    result = all_vscode_global_storages()
    assert result == [Path("/custom/path")]


def test_vscode_default(monkeypatch):
    monkeypatch.delenv("VSCODE_GLOBAL_STORAGE", raising=False)
    result = vscode_global_storage()
    assert "globalStorage" in str(result)


def test_all_vscode_returns_list(monkeypatch):
    monkeypatch.delenv("VSCODE_GLOBAL_STORAGE", raising=False)
    result = all_vscode_global_storages()
    assert isinstance(result, list)
    # On a dev machine with VS Code installed, should find at least one
    # On CI without VS Code, may be empty — that's fine


def test_claude_override(monkeypatch):
    monkeypatch.setenv("CLAUDE_HOME", "/custom/claude")
    assert claude_data_dir() == Path("/custom/claude")


def test_claude_default(monkeypatch):
    monkeypatch.delenv("CLAUDE_HOME", raising=False)
    result = claude_data_dir()
    # Claude always uses ~/.claude on all platforms
    assert str(result).endswith(".claude")


def test_copilot_cli_override(monkeypatch):
    monkeypatch.setenv("COPILOT_SESSION_DIR", "/custom/copilot")
    assert copilot_cli_session_dir() == Path("/custom/copilot")


def test_copilot_cli_default(monkeypatch):
    monkeypatch.delenv("COPILOT_SESSION_DIR", raising=False)
    assert "session-state" in str(copilot_cli_session_dir())
