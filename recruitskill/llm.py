"""Anthropic client wrapper: disk cache, hard call cap, and a hard USD cap.

Two independent rails, because a budget is not a rail if a bug can loop past it:

- a call cap on ATTEMPTED requests, checked before every attempt including
  retries
- a spend cap in dollars, checked before every attempt against the running
  estimate plus the worst case cost of the attempt about to be made

Both rails live inside the retry loop, and the attempted-request counter is
incremented before the request leaves. An earlier version checked both once per
`complete()` and counted only successful parses, which meant one authorized call
could become four billed requests, and a response that arrived and then failed
to parse was billed but invisible to the budget. See EVAL.md.

The API key is read from the environment only. It is never logged, printed, or
written to disk. Cached responses do not count against either cap, so re-running
an eval is free and deterministic.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from .skillfile import REPO_ROOT

CACHE_DIR = REPO_ROOT / "results" / "cache"

# Published list rates in USD per million tokens, used only to estimate spend for
# the writeup and to enforce the local budget rail. Not load-bearing for any
# result. Verify against current pricing before quoting these anywhere.
PRICES = {
    "claude-haiku-4-5-20251001": (1.0, 5.0),
    "claude-haiku-4-5": (1.0, 5.0),
    "claude-sonnet-5": (3.0, 15.0),
}
DEFAULT_PRICE = (3.0, 15.0)

DEFAULT_MODEL = "claude-haiku-4-5-20251001"


class CallCapExceeded(RuntimeError):
    pass


class SpendCapExceeded(RuntimeError):
    pass


class MissingApiKey(RuntimeError):
    pass


def _cache_key(model: str, prompt: str, temperature: float, max_tokens: int) -> str:
    payload = json.dumps(
        {"model": model, "prompt": prompt, "temperature": temperature, "max_tokens": max_tokens},
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


class LLMClient:
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        call_cap: int = 12,
        usd_cap: float = 1.00,
        temperature: float = 0.0,
        max_tokens: int = 2200,
        cache_dir: Path = CACHE_DIR,
        backoff_base: float = 2.0,
    ):
        self.model = model
        self.call_cap = call_cap
        self.usd_cap = usd_cap
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.backoff_base = backoff_base
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.api_calls = 0
        # Every request that left the machine, including retries and requests
        # whose responses failed to parse. This is what the call cap counts,
        # because this is what gets billed.
        self.attempted_requests = 0
        self.cache_hits = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self._client = None

    @property
    def price(self) -> tuple[float, float]:
        return PRICES.get(self.model, DEFAULT_PRICE)

    def est_cost_usd(self) -> float:
        pin, pout = self.price
        return (self.input_tokens / 1e6) * pin + (self.output_tokens / 1e6) * pout

    def _worst_case_next_call_usd(self, prompt: str) -> float:
        pin, pout = self.price
        # Four characters per token is the usual rough English ratio. Halving it
        # to two makes this a deliberate overestimate, which is what a budget
        # rail should be.
        est_in = len(prompt) / 2
        return (est_in / 1e6) * pin + (self.max_tokens / 1e6) * pout

    def _ensure_client(self):
        if self._client is None:
            import anthropic

            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise MissingApiKey(
                    "ANTHROPIC_API_KEY is not set. Export it, or run with "
                    "--offline to use only cached responses."
                )
            self._client = anthropic.Anthropic()
        return self._client

    def complete(self, prompt: str, offline: bool = False) -> str:
        key = _cache_key(self.model, prompt, self.temperature, self.max_tokens)
        cache_file = self.cache_dir / f"{key}.json"
        if cache_file.exists():
            self.cache_hits += 1
            return json.loads(cache_file.read_text())["text"]

        if offline:
            raise MissingApiKey("offline mode and no cached response for this prompt")

        client = self._ensure_client()
        last_err = None
        for attempt in range(4):
            # Both rails are checked before EVERY attempt, not once per
            # complete(). A retry is a separate billed request, so checking once
            # outside the loop would let one authorized call turn into four.
            if self.attempted_requests >= self.call_cap:
                raise CallCapExceeded(
                    f"hit the hard call cap of {self.call_cap} "
                    f"(attempted requests, including retries)"
                )

            projected = self.est_cost_usd() + self._worst_case_next_call_usd(prompt)
            if projected > self.usd_cap:
                raise SpendCapExceeded(
                    f"next attempt could take estimated spend to ${projected:.4f}, "
                    f"over the ${self.usd_cap:.2f} cap"
                )

            try:
                # Counted BEFORE the request leaves, because the moment it does,
                # it may be billed whatever happens next.
                self.attempted_requests += 1
                resp = client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    temperature=self.temperature,
                    messages=[{"role": "user", "content": prompt}],
                )
                # Usage is banked BEFORE the response is parsed. A response that
                # arrives and then fails to parse was still billed, and the
                # budget has to know that or a malformed-response retry loop
                # spends real money invisibly.
                self.input_tokens += resp.usage.input_tokens
                self.output_tokens += resp.usage.output_tokens
                text = resp.content[0].text
                self.api_calls += 1
                cache_file.write_text(
                    json.dumps(
                        {
                            "text": text,
                            "model": self.model,
                            "input_tokens": resp.usage.input_tokens,
                            "output_tokens": resp.usage.output_tokens,
                        }
                    )
                )
                return text
            except (CallCapExceeded, SpendCapExceeded, MissingApiKey):
                raise
            except Exception as e:  # noqa: BLE001 - broad retry on transient API errors
                last_err = e
                if self.backoff_base:
                    time.sleep(self.backoff_base**attempt)
        raise RuntimeError(f"API call failed after retries: {last_err}")

    def usage_report(self) -> dict:
        return {
            "model": self.model,
            "api_calls": self.api_calls,
            "attempted_requests": self.attempted_requests,
            "cache_hits": self.cache_hits,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "est_cost_usd": round(self.est_cost_usd(), 6),
            "usd_cap": self.usd_cap,
            "call_cap": self.call_cap,
        }
