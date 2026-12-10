# Modeling — Rubric-Aware Gemini Scorer (`model/scorer.py`)

This folder contains the LLM scoring implementation for **RQ #1 (*Does rubric-aware prompting improve criterion-level scoring?*)** as pre-registered in `PREREGISTRATION.md`.

## 1. Architecture (`model/schemas.py` & `model/scorer.py`)

- **Model & Provider:** Google AI Studio Free Tier — **`gemini-3.5-flash-lite`** (`15 RPM`, `250K TPM`, `500 RPD`, `$0`, no credit card).
- **`model/schemas.py`:** Pydantic response schemas (`CriterionAssessment`, `EssayEvaluation`) and shared RQ #1 constants (`CRITERIA`, `CONDITIONS`, `DEFAULT_MODEL`).
- **`utils/text_utils.py`:** Reusable helpers (`snap_half_score`, `clamp_confidence`, `quote_in_essay`, `check_input_guardrails`) shared across scoring, evaluation, and the live demo.
- **`model/scorer.py`:**
  - Single-factor `build_rubric_block()` for `full` (`553` rubric words), `names_only` (`6` criterion names), and `shuffled` (deterministic cross-criterion bijection, exact same length as `full`).
  - Functional `score_essay()` with native Pydantic structured JSON output (`response_schema=EssayEvaluation`), disk caching under `results/cache/<model>/<condition>/run<run_id>/<essay_id>.json`, `4.2s` pacing (~`14.3 RPM`), and daily-quota stop handling.

## 2. Quick Verification Commands

```bash
# Offline prompt & exact word-count check (0 API calls)
uv run python -m model.scorer --dry-run

# Live smoke test on 2 train.csv essays across all 3 conditions (6 API calls)
uv run python -m model.scorer --smoke-test
```

## 3. Literature Context (Kaggle FB3 Benchmarks)

Insights transferred from top **Kaggle *Feedback Prize – ELL*** solutions (which trained on the `3,911`-essay ELLIPSE `train.csv` split):
- **Newline preservation & full sequence length:** Top solutions (e.g., 4th place `HAKUBISHIN3`) showed stripping `\n\n` hurts `Cohesion` and truncating long essays (`max 1,260` words in `train.csv`) drops conclusions — both are preserved verbatim in `model/scorer.py`.
- **Supervised reference benchmark:** Heavy fine-tuned DeBERTa-v3 ensembles with FB1 pseudo-labeling (1st place `rohitsingh02`, `~0.433` MCRMSE) reach `QWK ~0.72`, whereas single-rater human agreement on `train.csv` is `QWK = 0.493–0.538` — framing where zero-shot rubric-aware LLMs sit between floor baselines and supervised upper bounds.
