"""Controlled single-criterion perturbation test for ELLIPSE RQ #1.

Takes a deterministic stratified n=20 subset of the locked N=200 test essays,
applies a mechanics-only perturbation (`Break Conventions`: strip punctuation and
capitalization while keeping all words identical), scores ONLY the 20 perturbed
essays live under `full` (reusing cached Original `run1` scores = 20 API calls),
and runs a Paired Wilcoxon test on |Delta_Conventions| vs. mean |Delta_other_5|.

Usage:
  uv run python -m evaluation.perturbation_test
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evaluation.analyze_results import paired_wilcoxon_r
from evaluation.data_split import load_splits, select_stratified_subset
from model.schemas import CRITERIA, DEFAULT_MODEL
from model.scorer import DEFAULT_CACHE_DIR, get_client, load_rubric, score_essay
from utils import viz

PERTURB_CACHE_DIR = ROOT / "results" / "cache_perturb_conventions"
OUT_PATH = ROOT / "results" / "perturbation_summary.json"
TARGET_CRIT = "conventions"


def break_conventions(text: str) -> str:
    """Strip punctuation and capitalization without altering any words."""
    return re.sub(r"[.,!?;:'\"()\-]", "", text).lower()


def run_perturbation_test(n: int = 20, seed: int = 42, model: str = DEFAULT_MODEL, delay_s: float = 4.2) -> dict:
    """Run controlled Conventions perturbation on n stratified test essays and save summary."""
    _, test = load_splits()
    test_sub = select_stratified_subset(test, n=200, seed=seed)
    p_sub = select_stratified_subset(test_sub, n=n, seed=seed)

    rubric = load_rubric()
    client = None

    deltas: dict[str, list[float]] = {c: [] for c in CRITERIA}
    orig_means: dict[str, list[float]] = {c: [] for c in CRITERIA}
    mod_means: dict[str, list[float]] = {c: [] for c in CRITERIA}
    essay_records: list[dict] = []

    for idx, (_, row) in enumerate(p_sub.iterrows(), start=1):
        eid = str(row["text_id_kaggle"])
        orig_text = str(row["full_text"])
        mod_text = break_conventions(orig_text)

        orig_path = DEFAULT_CACHE_DIR / model / "full" / "run1" / f"{eid}.json"
        orig_rec = json.loads(orig_path.read_text(encoding="utf-8"))
        mod_cache = PERTURB_CACHE_DIR / model / "full" / "run1" / f"{eid}.json"
        if mod_cache.exists():
            mod_rec = {**json.loads(mod_cache.read_text(encoding="utf-8")), "from_cache": True}
        else:
            if client is None:
                client = get_client()
            mod_rec = score_essay(
                client=client, essay_id=eid, essay_text=mod_text, rubric=rubric,
                condition="full", model=model, temperature=0.0, seed=seed,
                run_id=1, cache_dir=PERTURB_CACHE_DIR, delay_s=delay_s, use_cache=True,
            )

        rec_d: dict[str, float] = {}
        for c in CRITERIA:
            so = float(orig_rec["scores"][c]["score"])
            sm = float(mod_rec["scores"][c]["score"])
            d = sm - so
            orig_means[c].append(so)
            mod_means[c].append(sm)
            deltas[c].append(d)
            rec_d[c] = d

        essay_records.append({"essay_id": eid, "score_band": str(row["score_band"]), "deltas": rec_d})
        if idx == 1 or idx % 5 == 0 or idx == len(p_sub):
            src = "cache" if mod_rec.get("from_cache") else "live"
            print(f"[{idx:2d}/{len(p_sub)}] {eid} ({src}) | d_conv={rec_d[TARGET_CRIT]:+.1f}", flush=True)

    other_crits = [c for c in CRITERIA if c != TARGET_CRIT]
    abs_target = np.abs(np.array(deltas[TARGET_CRIT], dtype=float))
    abs_other = np.mean([np.abs(np.array(deltas[c], dtype=float)) for c in other_crits], axis=0)
    p_val, r_rb = paired_wilcoxon_r(abs_target, abs_other)

    per_crit: dict[str, dict] = {}
    rows = []
    for c in CRITERIA:
        arr = np.array(deltas[c], dtype=float)
        per_crit[c] = {
            "orig_mean": float(np.mean(orig_means[c])),
            "mod_mean": float(np.mean(mod_means[c])),
            "mean_signed_delta": float(np.mean(arr)),
            "mean_abs_delta": float(np.mean(np.abs(arr))),
            "pct_dropped": float(np.mean(arr < 0) * 100.0),
        }
        rows.append([
            c.capitalize() + (" *" if c == TARGET_CRIT else ""),
            per_crit[c]["orig_mean"],
            per_crit[c]["mod_mean"],
            f"{per_crit[c]['mean_signed_delta']:+.3f}",
            per_crit[c]["mean_abs_delta"],
            f"{per_crit[c]['pct_dropped']:.0f}%",
        ])

    viz.show_table(
        rows,
        headers=["Criterion (*Target)", "Orig_Mean", "Mod_Mean", "Signed_Delta", "Mean_|Delta|", "Dropped_%"],
        title=f"Single-Criterion Perturbation (Break Conventions, n={len(p_sub)}, Full Rubric)",
        precision=3,
    )

    summary = {
        "model": model,
        "perturbation": "break_conventions_no_caps_no_punct",
        "target_criterion": TARGET_CRIT,
        "n_essays": len(p_sub),
        "seed": seed,
        "target_mean_abs_delta": float(abs_target.mean()),
        "other5_mean_abs_delta": float(abs_other.mean()),
        "selectivity_ratio": float(abs_target.mean() / abs_other.mean()) if abs_other.mean() > 0 else None,
        "wilcoxon_p_target_vs_other": p_val,
        "rank_biserial_r": r_rb,
        "per_criterion": per_crit,
        "essays": essay_records,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"\nTarget |Delta|={summary['target_mean_abs_delta']:.3f} vs. Other-5 |Delta|={summary['other5_mean_abs_delta']:.3f} "
        f"(ratio={summary['selectivity_ratio']:.2f}x) | Paired Wilcoxon p={p_val:.4g}, r_rb={r_rb:+.3f}"
    )
    print(f"Saved -> {OUT_PATH.relative_to(ROOT)}")
    return summary


if __name__ == "__main__":
    run_perturbation_test()
