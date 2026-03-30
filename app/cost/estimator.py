# app/cost/estimator.py
"""
Token estimation using tiktoken — runs BEFORE the LLM call to enforce budgets.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import structlog

log = structlog.get_logger(__name__)

# ── Price table (USD per 1M tokens) — update as needed ────────────────────
# Source: https://openai.com/pricing (approximate, adjust regularly)
_PRICE_TABLE: dict[str, dict[str, float]] = {
    "gpt-4o":                     {"input": 2.50,  "output": 10.00},
    "gpt-4o-mini":                {"input": 0.15,  "output": 0.60},
    "gpt-4-turbo":                {"input": 10.00, "output": 30.00},
    "claude-3-5-sonnet-20241022": {"input": 3.00,  "output": 15.00},
    "claude-3-haiku-20240307":    {"input": 0.25,  "output": 1.25},
    # Ollama / local models — effectively free
    "ollama":                     {"input": 0.0,   "output": 0.0},
}


def _price_for(model: str) -> dict[str, float]:
    """Returns pricing for the given model, falling back to cheapest tier."""
    for key in _PRICE_TABLE:
        if key in model.lower():
            return _PRICE_TABLE[key]
    # unknown models — assume local/free
    return {"input": 0.0, "output": 0.0}


@dataclass(slots=True)
class TokenEstimate:
    model: str
    input_tokens: int
    estimated_output_tokens: int
    estimated_cost_usd: float

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.estimated_output_tokens


class TokenEstimator:
    """
    Estimates token count and cost BEFORE making an LLM call.

    Uses tiktoken for OpenAI-compatible models. Falls back to char/4
    approximation for models without tiktoken support (Ollama, etc.).
    """

    def __init__(self) -> None:
        self._encodings: dict[str, object] = {}

    def _get_encoding(self, model: str):
        """Returns cached tiktoken encoding for the model."""
        try:
            import tiktoken

            if model not in self._encodings:
                try:
                    self._encodings[model] = tiktoken.encoding_for_model(model)
                except KeyError:
                    # Fallback to cl100k_base (covers GPT-3.5+, GPT-4, etc.)
                    self._encodings[model] = tiktoken.get_encoding("cl100k_base")
            return self._encodings[model]
        except ImportError:
            return None

    def count_tokens(self, text: str, model: str) -> int:
        """Counts tokens in a plain string."""
        enc = self._get_encoding(model)
        if enc is None:
            # Approximation: 1 token ≈ 4 characters
            return max(1, len(text) // 4)
        return len(enc.encode(text))  # type: ignore[arg-type]

    def count_messages(self, messages: Sequence[dict], model: str) -> int:
        """
        Counts tokens for a chat messages array, accounting for role tokens.
        Follows OpenAI Cookbook logic (3 tokens per message + 3 reply primer).
        """
        enc = self._get_encoding(model)
        if enc is None:
            total = sum(len(str(m)) // 4 for m in messages)
            return total + 3

        tokens = 3  # reply primer
        for msg in messages:
            tokens += 3  # per-message overhead
            for key, value in msg.items():
                tokens += len(enc.encode(str(value)))  # type: ignore[arg-type]
                if key == "name":
                    tokens += 1
        return tokens

    def estimate_messages(
        self,
        messages: Sequence[dict],
        model: str,
        max_output_tokens: int = 1024,
    ) -> TokenEstimate:
        """
        Estimates full call cost before hitting the LLM API.

        Parameters
        ----------
        messages:         Chat messages list.
        model:            Model identifier (e.g. "gpt-4o" or "ollama/llama3.2").
        max_output_tokens: Expected maximum output length.
        """
        # Strip provider prefix for counting (e.g. "ollama/llama3.2" → "llama3.2")
        base_model = model.split("/")[-1] if "/" in model else model

        input_tokens = self.count_messages(messages, base_model)
        pricing = _price_for(model)
        cost = (
            (input_tokens / 1_000_000) * pricing["input"]
            + (max_output_tokens / 1_000_000) * pricing["output"]
        )

        estimate = TokenEstimate(
            model=model,
            input_tokens=input_tokens,
            estimated_output_tokens=max_output_tokens,
            estimated_cost_usd=round(cost, 8),
        )

        log.debug(
            "cost.estimate",
            model=model,
            input_tokens=input_tokens,
            estimated_output_tokens=max_output_tokens,
            estimated_cost_usd=estimate.estimated_cost_usd,
        )
        return estimate
