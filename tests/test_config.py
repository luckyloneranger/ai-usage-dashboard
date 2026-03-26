from pathlib import Path
from ai_usage.config import Config, load_config

FIXTURES = Path(__file__).parent / "fixtures"


def test_default_config():
    cfg = Config()
    assert cfg.local_currency == "USD"
    assert cfg.providers == ["copilot", "claude", "mai"]
    assert cfg.copilot_enterprise_seat_usd_per_month == 39.0
    assert cfg.claude_output_input_ratio == 0.12


def test_load_from_toml():
    cfg = load_config(config_path=FIXTURES / "config.toml")
    assert cfg.local_currency == "EUR"
    assert cfg.fx_fallback_rate == 0.92
    assert cfg.providers == ["copilot", "claude"]
    assert cfg.claude_output_input_ratio == 0.15


def test_env_var_override(monkeypatch):
    monkeypatch.setenv("COPILOT_ENTERPRISE_SEAT_USD_PER_MONTH", "59")
    cfg = load_config(config_path=FIXTURES / "config.toml")
    assert cfg.copilot_enterprise_seat_usd_per_month == 59.0


def test_cli_override():
    cfg = load_config(
        config_path=FIXTURES / "config.toml",
        cli_overrides={"local_currency": "GBP", "providers": ["claude"]},
    )
    assert cfg.local_currency == "GBP"
    assert cfg.providers == ["claude"]


def test_missing_config_file_uses_defaults():
    cfg = load_config(config_path=Path("/nonexistent/config.toml"))
    assert cfg.local_currency == "USD"
