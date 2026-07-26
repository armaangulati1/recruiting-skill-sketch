"""Budget rails and cache behavior. No network is touched by these tests."""

import json
import types

import pytest

from recruitskill import llm


class FakeMessages:
    def __init__(self, parent):
        self.parent = parent

    def create(self, **kwargs):
        self.parent.calls.append(kwargs)
        return types.SimpleNamespace(
            content=[types.SimpleNamespace(text='{"ok": true}')],
            usage=types.SimpleNamespace(input_tokens=1000, output_tokens=500),
        )


class FakeAnthropic:
    def __init__(self):
        self.calls = []
        self.messages = FakeMessages(self)


def client(tmp_path, **kw):
    kw.setdefault("backoff_base", 0)  # no real sleeping in tests
    c = llm.LLMClient(cache_dir=tmp_path / "cache", **kw)
    c._client = FakeAnthropic()
    return c


def test_missing_api_key_raises_a_clear_error(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    c = llm.LLMClient(cache_dir=tmp_path / "cache")
    with pytest.raises(llm.MissingApiKey) as e:
        c.complete("hello")
    assert "ANTHROPIC_API_KEY" in str(e.value)


def test_offline_mode_never_reaches_the_client(tmp_path):
    c = client(tmp_path)
    with pytest.raises(llm.MissingApiKey):
        c.complete("hello", offline=True)
    assert c._client.calls == []


def test_a_call_is_recorded_and_cached(tmp_path):
    c = client(tmp_path)
    assert c.complete("hello") == '{"ok": true}'
    assert c.api_calls == 1
    assert c.input_tokens == 1000 and c.output_tokens == 500
    cached = list((tmp_path / "cache").glob("*.json"))
    assert len(cached) == 1
    assert json.loads(cached[0].read_text())["text"] == '{"ok": true}'


def test_cache_hit_costs_nothing_and_makes_no_call(tmp_path):
    c = client(tmp_path)
    c.complete("hello")
    before = c.est_cost_usd()
    c.complete("hello")
    assert c.api_calls == 1
    assert c.cache_hits == 1
    assert len(c._client.calls) == 1
    assert c.est_cost_usd() == before


def test_a_cached_prompt_works_in_offline_mode(tmp_path):
    c = client(tmp_path)
    c.complete("hello")
    c2 = llm.LLMClient(cache_dir=tmp_path / "cache")
    assert c2.complete("hello", offline=True) == '{"ok": true}'
    assert c2.api_calls == 0


def test_different_prompts_do_not_share_a_cache_entry(tmp_path):
    c = client(tmp_path)
    c.complete("hello")
    c.complete("goodbye")
    assert c.api_calls == 2


def test_call_cap_is_enforced(tmp_path):
    c = client(tmp_path, call_cap=2)
    c.complete("a")
    c.complete("b")
    with pytest.raises(llm.CallCapExceeded):
        c.complete("c")
    assert c.api_calls == 2


def test_spend_cap_blocks_before_the_call_not_after(tmp_path):
    c = client(tmp_path, usd_cap=0.0001)
    with pytest.raises(llm.SpendCapExceeded):
        c.complete("a prompt long enough to project past a one hundredth of a cent")
    assert c.api_calls == 0
    assert c._client.calls == []


def test_spend_cap_default_is_one_dollar(tmp_path):
    assert llm.LLMClient(cache_dir=tmp_path / "cache").usd_cap == 1.00


def test_cost_math_uses_the_model_price_table(tmp_path):
    c = client(tmp_path, model="claude-haiku-4-5-20251001")
    c.complete("hello")
    # 1000 input tokens at $1/Mtok plus 500 output tokens at $5/Mtok.
    assert c.est_cost_usd() == pytest.approx(0.001 + 0.0025)


def test_unknown_model_falls_back_to_the_more_expensive_rate(tmp_path):
    c = client(tmp_path, model="some-future-model")
    assert c.price == llm.DEFAULT_PRICE


def test_usage_report_shape(tmp_path):
    c = client(tmp_path)
    c.complete("hello")
    r = c.usage_report()
    assert r["api_calls"] == 1
    assert r["usd_cap"] == 1.00
    assert r["est_cost_usd"] > 0
    assert set(r) == {
        "model",
        "api_calls",
        "attempted_requests",
        "cache_hits",
        "input_tokens",
        "output_tokens",
        "est_cost_usd",
        "usd_cap",
        "call_cap",
    }
    assert r["attempted_requests"] == 1


class BrokenResponseMessages(FakeMessages):
    """Returns a billable response whose content cannot be parsed.

    This is the shape of a real failure: the request was sent, the tokens were
    charged, and then `resp.content[0].text` raises because the content block
    list is empty or is not a text block.
    """

    def create(self, **kwargs):
        self.parent.calls.append(kwargs)
        return types.SimpleNamespace(
            content=[],
            usage=types.SimpleNamespace(input_tokens=1000, output_tokens=500),
        )


def broken_client(tmp_path, **kw):
    kw.setdefault("backoff_base", 0)  # no real sleeping in tests
    c = llm.LLMClient(cache_dir=tmp_path / "cache", **kw)
    c._client = FakeAnthropic()
    c._client.messages = BrokenResponseMessages(c._client)
    return c


def test_a_billed_call_that_fails_to_parse_still_charges_the_budget(tmp_path):
    """The rail defect this test exists for.

    An earlier version incremented the counter and banked usage only AFTER
    parsing, so a response that arrived and then failed to parse was billed and
    invisible. The retry loop could then send three more, all uncounted.
    """
    c = broken_client(tmp_path, call_cap=4)
    with pytest.raises(RuntimeError):
        c.complete("hello")
    assert c.api_calls == 0, "no call succeeded"
    assert c.attempted_requests == 4, "every attempt must be counted"
    assert c.input_tokens == 4000 and c.output_tokens == 2000
    assert c.est_cost_usd() > 0, "spend from unparseable responses must be visible"


def test_the_call_cap_counts_attempts_not_successes(tmp_path):
    """A retry is a separate billed request and must consume cap."""
    c = broken_client(tmp_path, call_cap=2)
    with pytest.raises(llm.CallCapExceeded):
        c.complete("hello")
    assert c.attempted_requests == 2
    assert len(c._client.calls) == 2, "the cap must stop the retry loop, not just complete()"


def test_the_spend_cap_stops_a_retry_loop_midway(tmp_path):
    """Both rails live inside the loop, so spend accrued by retries is seen."""
    # Enough budget for roughly two attempts of this size, not four.
    c = broken_client(tmp_path, call_cap=10, usd_cap=0.0125)
    with pytest.raises(llm.SpendCapExceeded):
        c.complete("hello")
    assert 0 < c.attempted_requests < 4
    assert c.est_cost_usd() <= c.usd_cap


def test_nothing_is_cached_when_parsing_fails(tmp_path):
    c = broken_client(tmp_path, call_cap=4)
    with pytest.raises(RuntimeError):
        c.complete("hello")
    assert list((tmp_path / "cache").glob("*.json")) == []
