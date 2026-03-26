"""Claude model pricing table and detection."""

from __future__ import annotations

# model_name_fragment -> (input $/MTok, output $/MTok)
MODEL_PRICING: dict[str, tuple[float, float]] = {
    "claude-opus-4":     (5.0,  25.0),
    "claude-opus":       (15.0, 75.0),
    "claude-sonnet-4":   (3.0,  15.0),
    "claude-sonnet-3-7": (3.0,  15.0),
    "claude-sonnet-3-5": (3.0,  15.0),
    "claude-sonnet":     (3.0,  15.0),
    "claude-haiku-4":    (0.8,  4.0),
    "claude-haiku":      (0.25, 1.25),
    "claude-3-opus":     (15.0, 75.0),
    "claude-3-5-sonnet": (3.0,  15.0),
    "claude-3-haiku":    (0.25, 1.25),
}

DEFAULT_RATES = (5.0, 25.0)  # Opus 4.x


def detect_pricing(model_name: str | None) -> tuple[float, float]:
    """Return (input_usd_per_mtok, output_usd_per_mtok) for a model name."""
    if not model_name:
        return DEFAULT_RATES
    ml = model_name.lower()
    for fragment, rates in MODEL_PRICING.items():
        if fragment in ml:
            return rates
    return DEFAULT_RATES
