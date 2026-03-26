from pathlib import Path
from ai_usage.providers.mai import MAITelemetryProvider

FIXTURES = Path(__file__).parent / "fixtures"


def test_mai_collect():
    provider = MAITelemetryProvider()
    result = provider.collect(cache_dir=FIXTURES / "mai-cache")
    assert result.provider_name == "mai"
    assert result.metadata["lines_generated"] == 200
    assert result.metadata["lines_removed"] == 50


def test_mai_collect_no_data():
    provider = MAITelemetryProvider()
    result = provider.collect(cache_dir=Path("/nonexistent"))
    assert result.metadata["lines_generated"] == 0
