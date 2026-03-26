from pathlib import Path
from ai_usage.providers.copilot import CopilotProvider
from ai_usage.config import Config

FIXTURES = Path(__file__).parent / "fixtures"


def test_copilot_collect_from_session_files():
    provider = CopilotProvider()
    result = provider.collect(
        cli_session_path=Path("/nonexistent"),
        vscode_session_dirs=[FIXTURES / "copilot-sessions"],
        vscode_state_db_paths=[],
    )
    assert result.provider_name == "copilot"
    assert result.summary["all"].sessions >= 1


def test_copilot_collect_no_data():
    provider = CopilotProvider()
    result = provider.collect(
        cli_session_path=Path("/nonexistent"),
        vscode_session_dirs=[],
        vscode_state_db_paths=[],
    )
    assert result.summary["all"].sessions == 0


def test_copilot_estimate_billing():
    provider = CopilotProvider()
    result = provider.collect(
        cli_session_path=Path("/nonexistent"),
        vscode_session_dirs=[FIXTURES / "copilot-sessions"],
        vscode_state_db_paths=[],
    )
    cfg = Config()
    billing = provider.estimate_billing(result, fx_rate=91.99, config=cfg)
    assert isinstance(billing, list)


def test_copilot_model_counts():
    provider = CopilotProvider()
    result = provider.collect(
        cli_session_path=Path("/nonexistent"),
        vscode_session_dirs=[FIXTURES / "copilot-sessions"],
        vscode_state_db_paths=[],
    )
    mc = result.metadata.get("model_counts")
    assert mc is not None
    assert "copilot/gpt-5.4" in mc
    assert mc["copilot/gpt-5.4"] >= 1


def test_copilot_daily_data():
    provider = CopilotProvider()
    result = provider.collect(
        cli_session_path=Path("/nonexistent"),
        vscode_session_dirs=[FIXTURES / "copilot-sessions"],
        vscode_state_db_paths=[],
    )
    assert len(result.daily) >= 1
