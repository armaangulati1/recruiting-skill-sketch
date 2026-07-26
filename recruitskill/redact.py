"""Strip contact details out of screening notes before anything else touches them.

Contact details are not hiring signal. They are also the part of a note most
likely to leak somewhere it should not. Redaction runs locally, before the
prompt is built, so raw contact information never reaches the model.

The patterns here are deliberately conservative and deliberately auditable. They
are regexes, not a model, which means their behavior is fully testable and does
not change between runs.
"""

from __future__ import annotations

import re
from typing import NamedTuple

EMAIL_PLACEHOLDER = "[EMAIL_REDACTED]"
PHONE_PLACEHOLDER = "[PHONE_REDACTED]"
URL_PLACEHOLDER = "[URL_REDACTED]"
ADDRESS_PLACEHOLDER = "[ADDRESS_REDACTED]"

PLACEHOLDERS = (
    EMAIL_PLACEHOLDER,
    PHONE_PLACEHOLDER,
    URL_PLACEHOLDER,
    ADDRESS_PLACEHOLDER,
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

_SCHEME_URL_RE = re.compile(r"\bhttps?://[^\s<>\"')\]]+")
_BARE_PROFILE_RE = re.compile(
    r"\b(?:www\.)?(?:linkedin|github|gitlab)\.[A-Za-z.]+/[^\s<>\"')\]]+"
)

# Ten digit forms first, then the seven digit local form, so the longer match
# always wins. Both require separators, which keeps them off bare integers.
_PHONE_10_RE = re.compile(
    r"(?:\+?\d{1,2}[\s.-])?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\d)"
)
_PHONE_7_RE = re.compile(r"\b\d{3}[.-]\d{4}(?!\d)")

_STREET_SUFFIX = (
    r"Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Way|Place|Pl"
)
_ADDRESS_RE = re.compile(
    r"\b\d{1,5}\s+(?:[A-Z][A-Za-z]*\.?\s+){1,3}(?:" + _STREET_SUFFIX + r")\b\.?"
)


class RedactionResult(NamedTuple):
    text: str
    counts: dict

    @property
    def had_contact_info(self) -> bool:
        return any(v > 0 for v in self.counts.values())


def redact(text: str) -> RedactionResult:
    """Return the notes with contact details replaced by bracketed placeholders.

    Idempotent: running it on already-redacted text changes nothing, because the
    placeholders contain no characters the patterns match.
    """
    counts = {"email": 0, "phone": 0, "url": 0, "address": 0}

    def _sub(pattern, replacement, key, source):
        nonlocal counts
        new, n = pattern.subn(replacement, source)
        counts[key] += n
        return new

    out = text
    out = _sub(_EMAIL_RE, EMAIL_PLACEHOLDER, "email", out)
    out = _sub(_SCHEME_URL_RE, URL_PLACEHOLDER, "url", out)
    out = _sub(_BARE_PROFILE_RE, URL_PLACEHOLDER, "url", out)
    out = _sub(_PHONE_10_RE, PHONE_PLACEHOLDER, "phone", out)
    out = _sub(_PHONE_7_RE, PHONE_PLACEHOLDER, "phone", out)
    out = _sub(_ADDRESS_RE, ADDRESS_PLACEHOLDER, "address", out)
    return RedactionResult(out, counts)


def contains_contact_info(text: str) -> bool:
    """True if any redaction pattern still fires on the text."""
    return redact(text).had_contact_info
