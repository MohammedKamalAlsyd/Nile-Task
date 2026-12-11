"""Lean, rubric-aware Gemini essay scorer for ELLIPSE RQ #1 (Google AI Studio Free Tier).

Usage:
  uv run python -m model.scorer --dry-run      # Verify prompt length control (0 API calls)
  uv run python -m model.scorer --smoke-test   # Score 2 train.csv essays x 3 conditions (6 calls)
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from model.schemas import CONDITIONS, CRITERIA, DEFAULT_MODEL, Condition, EssayEvaluation
from utils.text_utils import clamp_confidence, quote_in_essay, snap_half_score

ROOT = Path(__file__).resolve().parent.parent
RUBRIC_PATH = ROOT / "rubric" / "ellipse_rubric.json"
DEFAULT_CACHE_DIR = ROOT / "results" / "cache"

SYSTEM_INSTRUCTION = (
    "You are an expert English Language Learner (ELL) writing assessor. "
    "Evaluate English language proficiency (complexity and accuracy) across six criteria, "
    "NOT personal opinion or argument persuasiveness.\n"
    "Rules:\n"
    "1. Score each criterion independently from 1.0 to 5.0 in 0.5 increments.\n"
    "2. Give a confidence score from 0.0 to 1.0.\n"
    "3. Copy one short exact verbatim quote directly from the essay (do not fix typos).\n"
    "4. Write one concise sentence linking the quote to the criterion.\n"
    "5. Ignore anonymization tags (e.g., Generic_Name, PROPER_NAME, LOCATION_NAME).\n"
    "6. Follow the criterion definitions in the prompt faithfully and return valid JSON."
)


# --- 1. Prompt builder (single-factor RQ #1 control) ---


def load_rubric(path: Path = RUBRIC_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build_rubric_block(rubric: dict, condition: Condition) -> str:
    """Build ONLY the rubric section that varies across full / names_only / shuffled."""
    analytic = rubric["analytic_criteria"]
    shuffle_map = rubric["shuffled_rubric_derangement"]["target_to_source"]

    if condition == "names_only":
        names = ", ".join(analytic[c]["display_name"] for c in CRITERIA)
        return f"Scoring Criteria (1.0 to 5.0 in 0.5 increments):\n{names}"

    lines = ["Scoring Rubric (1.0 to 5.0 in 0.5 increments):"]
    for c in CRITERIA:
        src = c if condition == "full" else shuffle_map[c]
        lines.append(f"\n### {analytic[c]['display_name']}")
        for band in ("5", "4", "3", "2", "1"):
            lines.append(f"- Band {band}: {analytic[src]['bands'][band]}")
    return "\n".join(lines)


def build_prompt(essay_text: str, rubric: dict, condition: Condition) -> str:
    """Combine rubric block + verbatim essay (preserving paragraph breaks, zero truncation)."""
    return (
        f"{build_rubric_block(rubric, condition)}\n\n"
        f"Essay to evaluate (verbatim):\n<<<ESSAY>>>\n{essay_text}\n<<<END_ESSAY>>>"
    )


# --- 2. Gemini client & cached scoring call ---


def get_client(api_key: str | None = None) -> genai.Client:
    load_dotenv(ROOT / ".env")
    key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()
    if not key:
        raise ValueError("Missing GEMINI_API_KEY in `.env`.")
    return genai.Client(api_key=key)


def score_essay(
    client: genai.Client,
    essay_id: str,
    essay_text: str,
    rubric: dict,
    condition: Condition = "full",
    model: str = DEFAULT_MODEL,
    temperature: float = 0.0,
    seed: int = 42,
    run_id: int = 1,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    delay_s: float = 4.2,
    max_retries: int = 5,
    use_cache: bool = True,
) -> dict:
    """Score one essay on all 6 criteria, reading/writing disk cache and pacing at ~14 RPM."""
    cache_path = cache_dir / model / condition / f"run{run_id}" / f"{essay_id}.json"
    if use_cache and cache_path.exists():
        return {**json.loads(cache_path.read_text(encoding="utf-8")), "from_cache": True}

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        temperature=temperature,
        seed=seed,
        response_mime_type="application/json",
        response_schema=EssayEvaluation,
    )
    prompt = build_prompt(essay_text, rubric, condition)

    for attempt in range(1, max_retries + 1):
        try:
            t0 = time.perf_counter()
            resp = client.models.generate_content(model=model, contents=prompt, config=config)
            latency_s = round(time.perf_counter() - t0, 3)
            parsed = EssayEvaluation.model_validate_json(resp.text or "")

            scores = {}
            for c in CRITERIA:
                item = getattr(parsed, c)
                scores[c] = {
                    "score": snap_half_score(item.score),
                    "raw_score": float(item.score),
                    "confidence": clamp_confidence(item.confidence),
                    "quote": item.quote.strip(),
                    "justification": item.justification.strip(),
                }

            usage = getattr(resp, "usage_metadata", None)
            record = {
                "essay_id": essay_id,
                "condition": condition,
                "model": model,
                "run_id": run_id,
                "temperature": temperature,
                "seed": seed,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "latency_s": latency_s,
                "parse_attempts": attempt,
                "prompt_tokens": getattr(usage, "prompt_token_count", None),
                "output_tokens": getattr(usage, "candidates_token_count", None),
                "scores": scores,
            }
            if use_cache:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            if delay_s > 0:
                time.sleep(delay_s)
            return {**record, "from_cache": False}

        except Exception as exc:  # noqa: BLE001
            msg = str(exc).lower()
            if "perday" in msg or "requestsperday" in msg or ("quota" in msg and "day" in msg):
                raise RuntimeError(f"DAILY_QUOTA_EXHAUSTED: {exc}") from exc
            if attempt == max_retries:
                raise
            wait_s = min(60.0, 10.0 * (2 ** (attempt - 1)))
            print(f"[retry {attempt}/{max_retries}] {essay_id}/{condition}: {type(exc).__name__} -> {wait_s:.0f}s", flush=True)
            time.sleep(wait_s)

    raise RuntimeError("Unreachable retry state")


# --- 3. Quick CLI checks (--dry-run | --smoke-test) ---


if __name__ == "__main__":
    rubric = load_rubric()
    if "--dry-run" in sys.argv:
        for cond in CONDITIONS:
            print(f"{cond:10s}: {len(build_rubric_block(rubric, cond).split()):3d} rubric words")
        assert len(build_rubric_block(rubric, "full").split()) == len(build_rubric_block(rubric, "shuffled").split())
        print("Verified: full == shuffled exact word count.")
    elif "--smoke-test" in sys.argv:
        import pandas as pd

        train = pd.read_csv(ROOT / "data" / "raw" / "ELLIPSE_Final_github_train.csv", dtype={"text_id_kaggle": str})
        client = get_client()
        for _, row in train.sample(n=2, random_state=42).iterrows():
            eid, text = str(row["text_id_kaggle"]), str(row["full_text"])
            for cond in CONDITIONS:
                res = score_essay(client, eid, text, rubric, condition=cond, cache_dir=ROOT / "results" / "smoke_cache")
                sc = res["scores"]
                vals = [sc[c]["score"] for c in CRITERIA]
                q_ok = sum(quote_in_essay(sc[c]["quote"], text)[0] for c in CRITERIA)
                print(f"{eid} | {cond:10s} | {vals} | exact_quotes={q_ok}/6 | {res['latency_s']}s")
            print(f"{eid} | HUMAN_TRUE | {[float(str(row[c.capitalize()])) for c in CRITERIA]}")
    else:
        print("Usage: uv run python -m model.scorer --dry-run | --smoke-test")
