from pathlib import Path
from ai_usage.paths import vscode_global_storage, claude_data_dir, copilot_cli_session_dir


def test_vscode_override(monkeypatch):
    monkeypatch.setenv("VSCODE_GLOBAL_STORAGE", "/custom/path")
    assert vscode_global_storage() == Path("/custom/path")

def test_vscode_default(monkeypatch):
    monkeypatch.delenv("VSCODE_GLOBAL_STORAGE", raising=False)
    assert "globalStorage" in str(vscode_global_storage())

def test_claude_override(monkeypatch):
    monkeypatch.setenv("CLAUDE_HOME", "/custom/claude")
    assert claude_data_dir() == Path("/custom/claude")

def test_claude_default(monkeypatch):
    monkeypatch.delenv("CLAUDE_HOME", raising=False)
    assert "claude" in str(claude_data_dir()).lower()

def test_copilot_cli_override(monkeypatch):
    monkeypatch.setenv("COPILOT_SESSION_DIR", "/custom/copilot")
    assert copilot_cli_session_dir() == Path("/custom/copilot")

def test_copilot_cli_default(monkeypatch):
    monkeypatch.delenv("COPILOT_SESSION_DIR", raising=False)
    assert "session-state" in str(copilot_cli_session_dir())
