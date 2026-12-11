"""One-command reproduction for the ELLIPSE RQ #1 experiment.

Supports three transparent modes:
  1. Offline full reproduction (default, ~10s, 0 API calls):
       uv run python reproduce.py
     Recomputes baselines, human ceiling, all statistical proofs (10,000 bootstrap
     resamples), error diagnostics, and all 6 figures from committed `results/cache/`.

  2. Live reproducibility audit (compares live API calls at temp=0.0, seed=42
     against committed cache and reports exact match % & any serving drift):
       uv run python reproduce.py --verify-live 3

  3. Full live execution (runs missing Gemini API calls up to `--max-calls`, then
     re-runs analysis & figures; delete `results/cache/` first to re-score from scratch):
       uv run python reproduce.py --live --max-calls 450
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evaluation.analyze_results import run_full_analysis
from evaluation.data_split import load_splits, select_stratified_subset
from evaluation.perturbation_test import PERTURB_CACHE_DIR, run_perturbation_test
from evaluation.run_experiment import evaluate_baselines_and_ceiling, run_llm_batch
from model.schemas import CONDITIONS, CRITERIA, DEFAULT_MODEL
from model.scorer import DEFAULT_CACHE_DIR, get_client, load_rubric, score_essay
from utils import viz
from utils.results_viz import generate_all_figures


def verify_live_reproducibility(test_sub, n_essays: int, model: str = DEFAULT_MODEL, delay_s: float = 4.2) -> None:
    """Re-score `n_essays` live (temp=0.0, seed=42, use_cache=False) and diff against committed cache."""
    rubric = load_rubric()
    client = get_client()
    sample = test_sub.head(n_essays)

    rows = []
    all_diffs: list[float] = []
    for _, row in sample.iterrows():
        eid, text = str(row["text_id_kaggle"]), str(row["full_text"])
        for cond in CONDITIONS:
            cpath = DEFAULT_CACHE_DIR / model / cond / "run1" / f"{eid}.json"
            cached = json.loads(cpath.read_text(encoding="utf-8"))["scores"]
            live = score_essay(
                client=client, essay_id=eid, essay_text=text, rubric=rubric,
                condition=cond, model=model, temperature=0.0, seed=42,
                run_id=1, delay_s=delay_s, use_cache=False,
            )["scores"]
            c_vals = [cached[c]["score"] for c in CRITERIA]
            l_vals = [live[c]["score"] for c in CRITERIA]
            diffs = [abs(a - b) for a, b in zip(c_vals, l_vals)]
            all_diffs.extend(diffs)
            rows.append([eid, cond, str(c_vals), str(l_vals), max(diffs), float(np.mean(diffs))])

    arr = np.array(all_diffs, dtype=float)
    viz.show_table(
        rows,
        headers=["Essay_ID", "Condition", "Cached_Scores", "Live_Scores", "Max_Diff", "Mean_Diff"],
        title=f"Live Reproducibility Audit (n={n_essays} essays x 3 conditions, temp=0.0, seed=42)",
        precision=3,
    )
    print(
        f"Live vs. Cache drift summary ({len(arr)} criterion scores): "
        f"exact_match={np.mean(arr == 0.0) * 100:.1f}% | "
        f"adj<=0.5={np.mean(arr <= 0.5) * 100:.1f}% | mean_abs_diff={arr.mean():.3f}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="One-command reproduction for ELLIPSE RQ #1.")
    parser.add_argument("--live", action="store_true", help="Run uncached live Gemini API calls before analysis.")
    parser.add_argument("--max-calls", type=int, default=450, help="Max new live calls when using --live.")
    parser.add_argument("--verify-live", type=int, default=0, metavar="N", help="Re-score N essays live (temp=0, seed=42) and diff against cache.")
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL)
    args = parser.parse_args()

    t0 = time.perf_counter()

    # 1. Verify (or rebuild) the structured JSON rubric
    rubric_path = ROOT / "rubric" / "ellipse_rubric.json"
    if not rubric_path.exists():
        print("[1/4] Building rubric/ellipse_rubric.json from ELL_Rubrics.docx...")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_rubric.py")], check=True)
    else:
        print("[1/4] Verified rubric/ellipse_rubric.json")

    # 2. Regenerate floor baselines & dual human ceiling on locked N=200 test subset
    print("[2/4] Computing floor baselines & human ceiling on locked N=200 subset (seed=42)...")
    train, test = load_splits()
    test_sub = select_stratified_subset(test, n=200, seed=42)
    stab_sub = select_stratified_subset(test_sub, n=50, seed=42)
    evaluate_baselines_and_ceiling(train, test_sub)

    # Optional live scoring or live drift check
    if args.live:
        print(f"\n[Live] Executing up to {args.max_calls} uncached Gemini API calls...")
        run_llm_batch(test_sub, stab_sub, model=args.model, max_calls=args.max_calls)
    if args.verify_live > 0:
        print(f"\n[Verify-Live] Re-scoring {args.verify_live} essays live to measure cache vs. live drift...")
        verify_live_reproducibility(test_sub, n_essays=args.verify_live, model=args.model)

    # 3. Run full offline statistical analysis & diagnostics
    print("\n[3/4] Running pre-registered statistical tests & error diagnostics from results/cache/...")
    run_full_analysis(model=args.model)

    # 4. Reproduce controlled single-criterion perturbation summary from cache (0 API calls)
    if PERTURB_CACHE_DIR.exists():
        print("\n[4/5] Reproducing controlled Break-Conventions perturbation test (n=20) from cache...")
        run_perturbation_test(model=args.model)

    # 5. Generate all 6 publication figures
    print("\n[5/5] Generating report & slide figures...")
    figs = generate_all_figures()

    elapsed = time.perf_counter() - t0
    print(f"\nReproduction complete in {elapsed:.1f}s ({len(figs)} figures + JSON summaries verified).")


if __name__ == "__main__":
    main()
