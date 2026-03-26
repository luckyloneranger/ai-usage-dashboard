from pathlib import Path
from ai_usage.config import Config
from ai_usage.pipeline import run_pipeline
from ai_usage.models import DashboardResult

FIXTURES = Path(__file__).parent / "fixtures"


def test_pipeline_produces_result():
    cfg = Config(providers=["claude"])
    result = run_pipeline(
        cfg,
        overrides={
            "claude": {
                "stats_cache_path": FIXTURES / "stats-cache.json",
                "session_meta_path": FIXTURES / "session-meta",
            },
        },
    )
    assert isinstance(result, DashboardResult)
    assert len(result.providers) == 1
    assert result.providers[0].provider_name == "claude"
    assert len(result.combined_billing) > 0


def test_pipeline_no_providers():
    cfg = Config(providers=[])
    result = run_pipeline(cfg)
    assert isinstance(result, DashboardResult)
    assert len(result.providers) == 0
