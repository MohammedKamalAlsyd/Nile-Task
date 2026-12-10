"""Reusable score-formatting, quote-checking, and input-guardrail utilities."""

from __future__ import annotations

import re


def snap_half_score(value: float) -> float:
    """Clamp a score to [1.0, 5.0] and snap to the nearest 0.5 increment."""
    clamped = max(1.0, min(5.0, float(value)))
    return round(clamped * 2.0) / 2.0


def clamp_confidence(value: float) -> float:
    """Clamp confidence to [0.0, 1.0]."""
    return round(max(0.0, min(1.0, float(value))), 4)


def quote_in_essay(quote: str, essay_text: str) -> tuple[bool, bool]:
    """Check whether a quote appears verbatim in the essay (exact, whitespace-normalized)."""
    q = quote.strip()
    if not q:
        return False, False
    exact = q in essay_text
    norm_q = " ".join(q.split()).lower()
    norm_e = " ".join(essay_text.split()).lower()
    return exact, (norm_q in norm_e)


def check_input_guardrails(text: str) -> tuple[bool, str]:
    """Reject empty, punctuation-only, gibberish, or non-Latin text before scoring."""
    cleaned = text.strip()
    if not cleaned:
        return False, "Essay text is empty."

    alpha_words = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", cleaned)
    if len(alpha_words) < 10:
        return False, f"Too short to score reliably ({len(alpha_words)} English words; minimum 10)."

    letters = [ch for ch in cleaned if ch.isalpha()]
    if letters and (sum(ord(ch) > 127 for ch in letters) / len(letters)) > 0.25:
        return False, "Input appears to contain substantial non-English / non-Latin text."

    return True, "ok"
