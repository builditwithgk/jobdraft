"""AI provider presets: one place for addresses, model names, request quirks and prices.

Every provider is spoken to with the same OpenAI-style chat completions request.
Providers rename models and change prices; this file is the only thing to update,
and the model name and address can also be changed in Settings.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class Preset:
    key: str
    label: str
    base_url: str
    model: str
    limit_parameter: str = "max_tokens"
    needs_key: bool = True
    warmup: bool = False
    #: Extra request-body fields this provider needs.
    extra: Mapping[str, Any] = field(default_factory=dict)
    #: model -> (USD per million input tokens, USD per million output tokens).
    prices: Mapping[str, tuple[float, float]] = field(default_factory=dict)
    #: Shown next to a cost, e.g. when the price used is the highest one.
    price_note: str = ""
    help: str = ""
    #: The heading in docs/SETUP-KEYS.md with the steps for this provider.
    guide: str = ""


PRESETS: dict[str, Preset] = {
    p.key: p
    for p in (
        Preset(
            "openai", "OpenAI", "https://api.openai.com/v1", "gpt-6-luna",
            limit_parameter="max_completion_tokens",
            # A reasoning model: keep the effort low so answers are quick and cheap.
            extra={"reasoning_effort": "low"},
            prices={"gpt-6-luna": (0.10, 0.50)},
            help="Create a key at platform.openai.com.",
            guide="openai",
        ),
        Preset(
            "deepseek", "DeepSeek", "https://api.deepseek.com", "deepseek-flash",
            # Thinking mode is on by default and costs more; these tasks do not need it.
            extra={"thinking": {"type": "disabled"}},
            prices={"deepseek-flash": (0.30, 1.20)},
            price_note="up to",
            help=(
                "Create a key at platform.deepseek.com. DeepSeek is a company based in China: "
                "check its privacy policy."
            ),
            guide="deepseek",
        ),
        Preset(
            "modal", "Modal (your own model server)", "", "jobdraft-model",
            warmup=True,
            guide="modal-your-own-model-server",
            help=(
                "Run `jobdraft modal setup` first. Modal gives $30 of credit each month, "
                "needs a payment card, and charges for use beyond the credit: set a budget there."
            ),
        ),
        Preset(
            "ollama", "Ollama (on this computer)", "http://localhost:11434/v1", "",
            needs_key=False,
            prices={"*": (0.0, 0.0)},
            help="Install Ollama, pull a model, and enter its name. Screenshots need a vision model.",
            guide="ollama-free-runs-on-your-own-computer",
        ),
        Preset(
            "custom", "Other (OpenAI-compatible)", "", "",
            help="Any service that offers an OpenAI-style chat completions address.",
            guide="setting-up-keys-and-passwords",
        ),
    )
}


def get(key: str) -> Preset:
    return PRESETS.get(key, PRESETS["custom"])


def address(key: str, base_url: str = "") -> str:
    """The server address in use: the user's own, or the preset's."""
    return (base_url.strip() or get(key).base_url).rstrip("/")


def estimate_cost(preset: str, model: str, prompt_tokens: int, completion_tokens: int) -> float | None:
    """Estimated USD, or None when the price of this model is not known."""
    prices = get(preset).prices
    rates = prices.get(model) or prices.get("*")
    if rates is None:
        return None
    return prompt_tokens / 1e6 * rates[0] + completion_tokens / 1e6 * rates[1]
