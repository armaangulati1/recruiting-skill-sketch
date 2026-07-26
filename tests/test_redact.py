from recruitskill.redact import (
    ADDRESS_PLACEHOLDER,
    EMAIL_PLACEHOLDER,
    PHONE_PLACEHOLDER,
    URL_PLACEHOLDER,
    contains_contact_info,
    redact,
)


def test_email_is_redacted():
    out = redact("ping dara.k@northwindfreight.example please").text
    assert EMAIL_PLACEHOLDER in out
    assert "northwindfreight.example" not in out


def test_email_count_is_reported():
    r = redact("a@b.example and c.d@e.example")
    assert r.counts["email"] == 2
    assert r.had_contact_info


def test_ten_digit_phone_forms():
    for raw in [
        "(555) 010-9922",
        "555-010-9922",
        "555.010.9922",
        "+1 555 010 9922",
        "1-555-010-9922",
    ]:
        out = redact(f"call {raw} today").text
        assert PHONE_PLACEHOLDER in out, raw
        assert "9922" not in out, raw


def test_seven_digit_local_phone():
    out = redact("reach him at 555-0134").text
    assert out == f"reach him at {PHONE_PLACEHOLDER}"


def test_dates_and_plain_numbers_are_not_phones():
    text = "screen_date: 2026-07-06, cut 40 minutes to about 4, 8 percent false, 50 examples"
    assert redact(text).text == text
    assert not contains_contact_info(text)


def test_scheme_url_is_redacted():
    out = redact("profile https://linkedin.example/in/candidate-sn004 here").text
    assert URL_PLACEHOLDER in out
    assert "candidate-sn004" not in out


def test_bare_profile_host_is_redacted():
    out = redact("see linkedin.example/in/someone for more").text
    assert URL_PLACEHOLDER in out


def test_street_address_is_redacted():
    out = redact("lives at 220 Halloway Street, moving soon").text
    assert ADDRESS_PLACEHOLDER in out
    assert "Halloway Street" not in out


def test_prose_is_not_mistaken_for_an_address():
    text = "he sat with two sites for a day each and wrote down the differences"
    assert redact(text).text == text


def test_redaction_is_idempotent():
    once = redact("mail a@b.example call 555-0134 at https://x.example/p").text
    twice = redact(once).text
    assert once == twice
    assert not contains_contact_info(once)


def test_clean_text_is_untouched_and_reports_no_contact_info():
    text = "Explained the matcher without jargon. Asked what broke first."
    r = redact(text)
    assert r.text == text
    assert not r.had_contact_info
