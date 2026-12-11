"""Encode `data/raw/ELL_Rubrics.docx` into clean, machine-readable `rubric/ellipse_rubric.json`.

Preserves the exact published wording of Crossley et al. (2023) while normalizing
DOCX table linebreaks/double spaces and fixing 3 verified mid-word spacing typos
(`capitalizatio n`, `inappropri ately`, `and /or`). Also stores the deterministic
cross-criterion bijection used for the RQ #1 `Shuffled Rubric` control condition.

Usage:
  uv run python scripts/build_rubric.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parent.parent
DOCX_PATH = ROOT / "data" / "raw" / "ELL_Rubrics.docx"
OUT_PATH = ROOT / "rubric" / "ellipse_rubric.json"

ANALYTIC_ORDER = ["cohesion", "syntax", "vocabulary", "phraseology", "grammar", "conventions"]
BAND_ORDER = ["5", "4", "3", "2", "1"]

# Exact DOCX OCR/wrap spacing typos verified directly in `ELL_Rubrics.docx`
TYPO_FIXES: list[tuple[str, str]] = [
    ("capitalizatio n", "capitalization"),
    ("inappropri ately", "inappropriately"),
    ("and /or", "and/or"),
]

# Deterministic 1-to-1 cross-criterion derangement for RQ #1 (`Shuffled Rubric`).
# Every criterion receives a conceptually distant criterion's 1-5 descriptors
# (0 fixed points, exact bijection -> identical total rubric word count to Full Rubric).
SHUFFLED_SOURCE_MAP: dict[str, str] = {
    "cohesion": "conventions",
    "conventions": "phraseology",
    "phraseology": "grammar",
    "grammar": "cohesion",
    "syntax": "vocabulary",
    "vocabulary": "syntax",
}


def clean_descriptor(text: str) -> str:
    """Collapse internal DOCX linebreaks/extra spaces and fix verified mid-word typos."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    for bad, good in TYPO_FIXES:
        cleaned = cleaned.replace(bad, good)
    return cleaned


def build_rubric_json(docx_path: Path = DOCX_PATH, out_path: Path = OUT_PATH) -> dict:
    doc = Document(str(docx_path))
    tbl = doc.tables[0]

    headers = [c.text.strip() for c in tbl.rows[1].cells[1:]]
    levels = [row.cells[0].text.strip() for row in tbl.rows[2:]]
    assert levels == BAND_ORDER, f"Unexpected band order: {levels}"

    parsed: dict[str, dict] = {}
    for col_idx, display_name in enumerate(headers):
        key = display_name.lower()
        bands = {
            levels[r_i]: clean_descriptor(tbl.rows[r_i + 2].cells[col_idx + 1].text)
            for r_i in range(len(levels))
        }
        word_counts = {band: len(desc.split()) for band, desc in bands.items()}
        parsed[key] = {
            "display_name": display_name,
            "bands": bands,
            "descriptor_word_counts": word_counts,
        }

    # Sanity-check exact coverage and bijection integrity
    assert all(k in parsed for k in ["overall"] + ANALYTIC_ORDER)
    assert set(SHUFFLED_SOURCE_MAP.keys()) == set(ANALYTIC_ORDER)
    assert set(SHUFFLED_SOURCE_MAP.values()) == set(ANALYTIC_ORDER)
    assert all(k != v for k, v in SHUFFLED_SOURCE_MAP.items()), "Fixed point in shuffled map!"

    rubric = {
        "metadata": {
            "name": "ELLIPSE English Proficiency Scoring Rubric",
            "source_file": "data/raw/ELL_Rubrics.docx",
            "citation": (
                "Crossley, S. A., Tian, Y., Baffour, P., Franklin, A., Kim, Y., "
                "Morris, W., Benner, B., Picou, A., & Boser, U. (2023). "
                "Measuring second language proficiency using the ELLIPSE Corpus. "
                "International Journal of Learner Corpus Research, 9(2), 248-269."
            ),
            "scale_min": 1.0,
            "scale_max": 5.0,
            "rubric_defined_bands": [1, 2, 3, 4, 5],
            "target_score_increment": 0.5,
            "analytic_criteria_order": ANALYTIC_ORDER,
            "normalization_fixes": [f"{b} -> {g}" for b, g in TYPO_FIXES]
            + ["collapsed internal DOCX linebreaks and double spaces"],
        },
        "analytic_criteria": {k: parsed[k] for k in ANALYTIC_ORDER},
        "holistic_criterion": {"overall": parsed["overall"]},
        "shuffled_rubric_derangement": {
            "description": (
                "Deterministic 1-to-1 cross-criterion bijection mapping each criterion name "
                "to a conceptually distant criterion's 1-5 descriptors. Preserves exact "
                "prompt length, academic wording, JSON schema, and 1->5 polarity while "
                "breaking semantic alignment between criterion name and rubric text."
            ),
            "target_to_source": SHUFFLED_SOURCE_MAP,
        },
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(rubric, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return rubric


def main() -> None:
    rubric = build_rubric_json()
    total_words = sum(
        sum(c["descriptor_word_counts"].values())
        for c in rubric["analytic_criteria"].values()
    )
    print(f"Wrote {OUT_PATH.relative_to(ROOT)} ({OUT_PATH.stat().st_size:,} bytes)")
    print(f"Analytic criteria: {len(rubric['analytic_criteria'])} | Bands/criterion: 5 | Total descriptor words: {total_words}")
    for k, v in rubric["analytic_criteria"].items():
        wc = list(v["descriptor_word_counts"].values())
        print(f"  - {v['display_name']:11s}: words(5->1) = {wc} | shuffled_from = {SHUFFLED_SOURCE_MAP[k]}")


if __name__ == "__main__":
    main()
