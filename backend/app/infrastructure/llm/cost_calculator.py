"""
CONSULTAI Cost Calculator
=========================
Purpose: Estimate USD cost from token counts per provider/model.
Why it exists: Billing and dashboards need consistent cost at write time.
Dependencies: Decimal.
Future extension: model_pricing DB table with effective_from dates.
"""

from decimal import Decimal

# USD per 1M tokens (input, output) — illustrative Phase 1.5 catalog
_PRICING: dict[str, dict[str, tuple[Decimal, Decimal]]] = {
    "openai": {
        "gpt-4o": (Decimal("2.50"), Decimal("10.00")),
        "gpt-4o-mini": (Decimal("0.15"), Decimal("0.60")),
        "gpt-5-mini": (Decimal("0.25"), Decimal("2.00")),
    },
    "anthropic": {
        "claude-sonnet-4-20250514": (Decimal("3.00"), Decimal("15.00")),
    },
    "google": {
        "gemini-2.0-flash": (Decimal("0.10"), Decimal("0.40")),
    },
    "stub": {
        "stub-v1": (Decimal("0"), Decimal("0")),
    },
}


class CostCalculator:
    """Static catalog cost estimation."""

    def estimate_cost_usd(
        self,
        provider: str,
        model_name: str,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> Decimal:
        provider_key = provider.lower()
        models = _PRICING.get(provider_key, {})
        input_rate, output_rate = models.get(model_name, (Decimal("0"), Decimal("0")))
        input_cost = (Decimal(prompt_tokens) / Decimal(1_000_000)) * input_rate
        output_cost = (Decimal(completion_tokens) / Decimal(1_000_000)) * output_rate
        return (input_cost + output_cost).quantize(Decimal("0.000001"))
