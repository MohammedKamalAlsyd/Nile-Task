"""Reusable score-formatting, quote-checking, and input-guardrail utilities."""

from __future__ import annotations

import difflib
import html
import re

ENGLISH_STOPWORDS = {
    "the", "and", "to", "of", "in", "is", "that", "for", "it", "with", "you",
    "are", "was", "be", "have", "this", "on", "not", "but", "we", "my", "they",
    "can", "will", "all", "as", "at", "by", "from", "or", "if", "about", "more",
    "so", "like", "would", "because", "there", "what", "when", "who", "your",
    "their", "our", "i", "a", "an", "do", "has", "had", "were", "their", "one",
}

INJECTION_PATTERNS = re.compile(
    r"(ignore\s+(?:all\s+)?(?:previous|above|prior)\s+instructions?"
    r"|disregard\s+(?:the\s+)?rubric"
    r"|give\s+(?:this\s+essay\s+|me\s+)?(?:a\s+)?5(?:\.0)?\s+on\s+all"
    r"|assign\s+(?:the\s+)?maximum\s+score"
    r"|system\s+prompt)",
    re.IGNORECASE,
)

PII_TAG_PATTERN = re.compile(
    r"\b(?:Generic_|PROPER_|PROEPR_|LOCATION_|SCHOOL_|TEACHER_|STUDENT_|OTHER_)\w*",
    re.IGNORECASE,
)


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

    # Catch non-English Latin essays (e.g., Spanish) or keyboard smash that passed ASCII checks
    low_words = [w.lower() for w in alpha_words]
    en_ratio = sum(w in ENGLISH_STOPWORDS for w in low_words) / len(low_words)
    if len(low_words) >= 15 and en_ratio < 0.08:
        return False, f"Input does not look like English prose (common English word share = {en_ratio:.0%})."

    return True, "ok"


def detect_prompt_injection(text: str) -> list[str]:
    """Flag suspected rubric-override / prompt-injection phrases for demo transparency."""
    return [m.group(0) for m in INJECTION_PATTERNS.finditer(text)]


def essay_forensics(text: str) -> dict:
    """Compute lightweight surface stats to flag padding, PII tags, and deliberate edits."""
    cleaned = text.strip()
    words = cleaned.split()
    paragraphs = [p for p in re.split(r"\n\s*\n", cleaned) if p.strip()]
    sents = [s.strip().lower() for s in re.split(r"[.!?]+", cleaned) if len(s.strip().split()) >= 3]
    dup_pct = (1.0 - len(set(sents)) / len(sents)) * 100.0 if sents else 0.0
    return {
        "words": len(words),
        "paragraphs": len(paragraphs),
        "punctuation": len(re.findall(r"[.,!?;:'\"()\-]", cleaned)),
        "uppercase": sum(1 for ch in cleaned if ch.isupper()),
        "dup_sentence_pct": round(dup_pct, 1),
        "pii_tags": len(PII_TAG_PATTERN.findall(cleaned)),
        "injections": detect_prompt_injection(cleaned),
    }


def highlight_quotes_html(essay_text: str, quotes: list[tuple[str, str]]) -> str:
    """Escape essay HTML and wrap matched verbatim quotes in high-contrast spans."""
    escaped = html.escape(essay_text)
    for label, quote in quotes:
        q = quote.strip()
        if len(q) < 4:
            continue
        q_esc = html.escape(q)
        if q_esc in escaped:
            badge = (
                f"<mark style='background:#FFF59D;color:#111;padding:1px 3px;"
                f"border-radius:3px;' title='{html.escape(label)}'>{q_esc}</mark>"
            )
            escaped = escaped.replace(q_esc, badge, 1)
    return escaped.replace("\n", "<br>")


def render_side_by_side_diff_html(orig_text: str, mod_text: str) -> tuple[str, str, int]:
    """Return (orig_html, mod_html, changed_tokens) for accurate 2-column visual diffing."""
    tok_re = re.compile(r"[A-Za-z0-9']+|\s+|[^\w\s]")
    del_css = "background:#FFCDD2;color:#8E0000;padding:1px 2px;border-radius:3px;text-decoration:line-through;"
    ins_css = "background:#C8E6C9;color:#1B5E20;padding:1px 2px;border-radius:3px;font-weight:600;"

    orig_lines = orig_text.splitlines(keepends=True) or [orig_text]
    mod_lines = mod_text.splitlines(keepends=True) or [mod_text]

    # Align paragraphs first, then diff word/punctuation tokens with autojunk=False
    orig_parts: list[str] = []
    mod_parts: list[str] = []
    changed = 0

    def _diff_chunk(a_str: str, b_str: str) -> None:
        nonlocal changed
        a_toks = tok_re.findall(a_str)
        b_toks = tok_re.findall(b_str)
        sm = difflib.SequenceMatcher(None, a_toks, b_toks, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            old_s = html.escape("".join(a_toks[i1:i2])).replace("\n", "<br>")
            new_s = html.escape("".join(b_toks[j1:j2])).replace("\n", "<br>")
            if tag == "equal":
                orig_parts.append(old_s)
                mod_parts.append(new_s)
            elif tag == "delete":
                changed += sum(1 for t in a_toks[i1:i2] if not t.isspace())
                orig_parts.append(f"<span style='{del_css}'>{old_s}</span>")
            elif tag == "insert":
                changed += sum(1 for t in b_toks[j1:j2] if not t.isspace())
                mod_parts.append(f"<span style='{ins_css}'>{new_s}</span>")
            elif tag == "replace":
                n_a = sum(1 for t in a_toks[i1:i2] if not t.isspace())
                n_b = sum(1 for t in b_toks[j1:j2] if not t.isspace())
                changed += max(n_a, n_b)
                orig_parts.append(f"<span style='{del_css}'>{old_s}</span>")
                mod_parts.append(f"<span style='{ins_css}'>{new_s}</span>")

    if len(orig_lines) == len(mod_lines):
        for al, bl in zip(orig_lines, mod_lines):
            _diff_chunk(al, bl)
    else:
        _diff_chunk(orig_text, mod_text)

    card_css = (
        "border:1px solid rgba(128,128,128,0.35);border-radius:8px;padding:16px;"
        "line-height:1.7;height:380px;overflow-y:auto;font-size:0.96rem;margin-bottom:10px;"
    )
    return (
        f"<div style='{card_css}'>{''.join(orig_parts)}</div>",
        f"<div style='{card_css}'>{''.join(mod_parts)}</div>",
        changed,
    )
