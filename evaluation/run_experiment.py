"""Run pre-registered RQ #1 floor baselines, human ceiling, and resumable Gemini batches.

Usage:
  uv run python -m evaluation.run_experiment --baselines-only
  uv run python -m evaluation.run_experiment --run-llm --max-calls 450
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.metrics import cohen_kappa_score, mean_absolute_error

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evaluation.data_split import (
    TRAIT_COLS,
    load_clean_raw_raters,
    load_splits,
    qwk_half,
    select_stratified_subset,
    subset_sha256,
)
from model.schemas import CONDITIONS, DEFAULT_MODEL
from model.scorer import DEFAULT_CACHE_DIR, get_client, load_rubric, score_essay
from utils import viz

RESULTS_DIR = ROOT / "results"
PAPER_TABLE1_KAPPA = {
    "Cohesion": 0.562,
    "Syntax": 0.559,
    "Vocabulary": 0.518,
    "Phraseology": 0.561,
    "Grammar": 0.593,
    "Conventions": 0.580,
}


# --- 1. Floor Baselines & Dual Human Ceiling on Locked N=200 Subset ---


def evaluate_baselines_and_ceiling(
    train: pd.DataFrame,
    test_sub: pd.DataFrame,
) -> dict:
    """Fit Mean, Word-Count Ridge, and TF-IDF Ridge on train.csv; score on locked N=200 subset."""
    raw_clean = load_clean_raw_raters()
    test_raw = test_sub.merge(raw_clean, on="text_id_kaggle", how="inner")
    assert len(test_raw) == len(test_sub), f"Missing raw raters: {len(test_raw)}/{len(test_sub)}"

    tfidf = TfidfVectorizer(max_features=5000, ngram_range=(1, 2), sublinear_tf=True)
    x_tr_tfidf = tfidf.fit_transform(train["full_text"])
    x_te_tfidf = tfidf.transform(test_sub["full_text"])

    rows = []
    metrics_out: dict[str, dict] = {}
    for col in TRAIT_COLS:
        y_tr = train[col].to_numpy(dtype=float)
        y_te = test_sub[col].to_numpy(dtype=float)

        # Floor 1: Constant training mean rounded to 0.5
        pred_mean = np.full_like(y_te, round(float(y_tr.mean()) * 2) / 2)

        # Floor 2: Essay word count only (actual text words, never corrupt num_words)
        wc_model = Ridge(alpha=1.0).fit(train[["wc_actual"]], y_tr)
        pred_wc = np.clip(np.rint(wc_model.predict(test_sub[["wc_actual"]]) * 2) / 2, 1.0, 5.0)

        # Reference linear supervised baseline: TF-IDF + Ridge
        tf_model = Ridge(alpha=10.0).fit(x_tr_tfidf, y_tr)
        pred_tf = np.clip(np.rint(tf_model.predict(x_te_tfidf) * 2) / 2, 1.0, 5.0)

        # Exact Rater_1 vs Rater_2 human ceiling on this exact N=200 subset
        h_qwk = float(cohen_kappa_score(test_raw[f"{col}_1"], test_raw[f"{col}_2"], weights="quadratic"))
        h_mae = float(mean_absolute_error(test_raw[f"{col}_1"], test_raw[f"{col}_2"]))

        entry = {
            "mean_qwk": qwk_half(y_te, pred_mean),
            "mean_mae": float(mean_absolute_error(y_te, pred_mean)),
            "wc_qwk": qwk_half(y_te, pred_wc),
            "wc_mae": float(mean_absolute_error(y_te, pred_wc)),
            "tfidf_qwk": qwk_half(y_te, pred_tf),
            "tfidf_mae": float(mean_absolute_error(y_te, pred_tf)),
            "human_subset_qwk": h_qwk,
            "human_subset_mae": h_mae,
            "paper_table1_kappa": PAPER_TABLE1_KAPPA[col],
        }
        metrics_out[col.lower()] = entry
        rows.append([
            col,
            entry["mean_mae"],
            entry["wc_qwk"],
            entry["tfidf_qwk"],
            entry["tfidf_mae"],
            entry["human_subset_qwk"],
            entry["human_subset_mae"],
            entry["paper_table1_kappa"],
        ])

    macro = {k: float(np.mean([v[k] for v in metrics_out.values()])) for k in metrics_out["cohesion"]}
    metrics_out["macro"] = macro
    rows.append([
        "MACRO",
        macro["mean_mae"],
        macro["wc_qwk"],
        macro["tfidf_qwk"],
        macro["tfidf_mae"],
        macro["human_subset_qwk"],
        macro["human_subset_mae"],
        macro["paper_table1_kappa"],
    ])

    viz.show_table(
        rows,
        headers=["Criterion", "Mean_MAE", "WC_QWK", "TFIDF_QWK", "TFIDF_MAE", "Human_QWK", "Human_MAE", "Paper_K"],
        title=f"Locked Stratified Test Subset (N = {len(test_sub)}, sha256={subset_sha256(test_sub)}): Floor Baselines vs. Dual Human Ceiling",
        precision=3,
    )

    payload = {
        "n_test_subset": len(test_sub),
        "seed": 42,
        "subset_sha256": subset_sha256(test_sub),
        "score_band_counts": test_sub["score_band"].value_counts().to_dict(),
        "unique_prompts_covered": len(test_sub["prompt"].unique()),
        "metrics": metrics_out,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / "baselines_and_ceiling.json"
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Saved baselines & ceiling -> {out_path.relative_to(ROOT)}")
    return payload


# --- 2. Resumable LLM Experiment Queue (Primary N=200 + Stability n=50 x k=3) ---


def build_task_queue(
    test_sub: pd.DataFrame,
    stab_sub: pd.DataFrame,
) -> list[dict]:
    """Deterministic task queue: 600 primary calls (temp=0.0) + 450 stability calls (temp=0.2, k=3)."""
    tasks: list[dict] = []

    # Part A: Primary comparison — all N=200 essays x 3 conditions (run_id=1, temp=0.0, seed=42)
    for _, row in test_sub.iterrows():
        for cond in CONDITIONS:
            tasks.append({
                "phase": "primary",
                "essay_id": row["text_id_kaggle"],
                "text": row["full_text"],
                "condition": cond,
                "run_id": 1,
                "temperature": 0.0,
                "seed": 42,
            })

    # Part B: Repeated-run stability — n=50 stratified essays x 3 conditions x k=3 runs (temp=0.2)
    for run_id, seed in [(2, 42), (3, 43), (4, 44)]:
        for _, row in stab_sub.iterrows():
            for cond in CONDITIONS:
                tasks.append({
                    "phase": "stability",
                    "essay_id": row["text_id_kaggle"],
                    "text": row["full_text"],
                    "condition": cond,
                    "run_id": run_id,
                    "temperature": 0.2,
                    "seed": seed,
                })
    return tasks


def _cache_path(model: str, task: dict) -> Path:
    return DEFAULT_CACHE_DIR / model / task["condition"] / f"run{task['run_id']}" / f"{task['essay_id']}.json"


def run_llm_batch(
    test_sub: pd.DataFrame,
    stab_sub: pd.DataFrame,
    model: str = DEFAULT_MODEL,
    max_calls: int = 450,
    delay_s: float = 4.2,
) -> None:
    """Execute up to `max_calls` uncached live API calls, resuming seamlessly from disk cache."""
    rubric = load_rubric()
    client = get_client()
    tasks = build_task_queue(test_sub, stab_sub)

    pending = [t for t in tasks if not _cache_path(model, t).exists()]
    cached_count = len(tasks) - len(pending)
    print(f"Queue status: {cached_count}/{len(tasks)} already cached | {len(pending)} remaining | cap={max_calls}", flush=True)

    live_sent = 0
    consecutive_transient = 0
    t_start = time.monotonic()

    while pending and live_sent < max_calls:
        task = pending.pop(0)
        try:
            res = score_essay(
                client=client,
                essay_id=task["essay_id"],
                essay_text=task["text"],
                rubric=rubric,
                condition=task["condition"],
                model=model,
                temperature=task["temperature"],
                seed=task["seed"],
                run_id=task["run_id"],
                delay_s=delay_s,
            )
            live_sent += 1
            consecutive_transient = 0
            done_total = cached_count + live_sent
            if live_sent == 1 or live_sent % 15 == 0 or done_total == len(tasks):
                elapsed_m = (time.monotonic() - t_start) / 60.0
                print(
                    f"[{done_total:4d}/{len(tasks)}] live={live_sent:3d}/{max_calls} | "
                    f"{task['phase']:9s} | {task['essay_id']} | {task['condition']:10s} | "
                    f"run{task['run_id']} | {res['latency_s']:.2f}s | elapsed={elapsed_m:.1f}m",
                    flush=True,
                )
        except RuntimeError as exc:
            if "DAILY_QUOTA_EXHAUSTED" in str(exc):
                print(f"\nStopped cleanly on daily quota limit after {live_sent} live calls ({cached_count + live_sent}/{len(tasks)} total cached).")
                return
            raise
        except Exception as exc:  # noqa: BLE001
            msg = str(exc).lower()
            if any(k in msg for k in ("503", "500", "504", "unavailable", "overloaded", "deadline", "timed out")):
                consecutive_transient += 1
                pending.insert(0, task)  # Keep task at front so primary queue finishes contiguously
                if consecutive_transient >= 4:
                    print(f"\nStopped cleanly after {consecutive_transient} consecutive transient server spikes; progress saved.")
                    break
                print(
                    f"[cooldown {consecutive_transient}/4] {task['essay_id']}/{task['condition']}: "
                    f"{type(exc).__name__} -> waiting 90s then continuing...",
                    flush=True,
                )
                time.sleep(90.0)
                continue
            raise

    if live_sent >= max_calls and pending:
        print(f"\nReached --max-calls={max_calls} cleanly. Re-run after quota reset to continue.")

    total_done = cached_count + live_sent
    print(f"\nBatch summary: cached_before={cached_count} | live_sent={live_sent} | total_done={total_done}/{len(tasks)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="ELLIPSE RQ #1 experiment runner.")
    parser.add_argument("--n-test", type=int, default=200, help="Stratified test subset size (pre-registered: 200).")
    parser.add_argument("--n-stability", type=int, default=50, help="Stratified stability sub-sample size.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (pre-registered: 42).")
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL)
    parser.add_argument("--baselines-only", action="store_true", help="Run floor baselines & human ceiling (0 API calls).")
    parser.add_argument("--run-llm", action="store_true", help="Run resumable Gemini API scoring batch.")
    parser.add_argument("--max-calls", type=int, default=450, help="Max new live API calls in this batch.")
    parser.add_argument("--delay", type=float, default=4.2, help="Seconds between live calls (~14.3 RPM).")
    args = parser.parse_args()

    train, test = load_splits()
    test_sub = select_stratified_subset(test, n=args.n_test, seed=args.seed)
    stab_sub = select_stratified_subset(test_sub, n=args.n_stability, seed=args.seed)

    print(
        f"Locked test subset: N={len(test_sub)} (sha256={subset_sha256(test_sub)}) | "
        f"bands={test_sub['score_band'].value_counts().to_dict()} | "
        f"prompts={test_sub['prompt'].nunique()}/44 | stability_n={len(stab_sub)}"
    )

    if args.baselines_only or not args.run_llm:
        evaluate_baselines_and_ceiling(train, test_sub)
    if args.run_llm:
        run_llm_batch(test_sub, stab_sub, model=args.model, max_calls=args.max_calls, delay_s=args.delay)


if __name__ == "__main__":
    main()
