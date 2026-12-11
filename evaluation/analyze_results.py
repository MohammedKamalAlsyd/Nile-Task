"""Offline statistical analysis and error diagnostics for ELLIPSE RQ #1.

Reads cached LLM responses from `results/cache/` (zero API calls), runs all
pre-registered hypothesis tests (H1, H2, H3), stability analysis, MTMM/Halo
audits, rater-harshness attribution, and quote faithfulness checks, and writes:
  - results/metrics_summary.json
  - results/error_case_studies.json

Usage:
  uv run python -m evaluation.analyze_results
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, spearmanr, wilcoxon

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
from model.schemas import CONDITIONS, CRITERIA, DEFAULT_MODEL
from model.scorer import DEFAULT_CACHE_DIR, load_rubric
from utils import viz
from utils.text_utils import quote_in_essay, snap_half_score

RESULTS_DIR = ROOT / "results"
DETAILED_CRITERIA = ("cohesion", "syntax", "vocabulary", "phraseology")
PII_PATTERN = re.compile(
    r"\b(?:Generic_|PROPER_|PROEPR_|LOCATION_|SCHOOL_|TEACHER_|STUDENT_|OTHER_)\w*",
    re.IGNORECASE,
)


# --- 1. Fast Exact QWK, Paired Bootstrap, Holm-Bonferroni & ICC Helpers ---


def fast_qwk_batch(y_true: np.ndarray, y_pred: np.ndarray) -> np.ndarray:
    """Vectorized exact QWK on the 0.5 grid along axis=-1 (exact match to sklearn QWK)."""
    a = np.rint(np.asarray(y_true, dtype=float) * 2.0)
    b = np.rint(np.asarray(y_pred, dtype=float) * 2.0)
    mse = np.mean((a - b) ** 2, axis=-1)
    denom = np.var(a, axis=-1) + np.var(b, axis=-1) + (np.mean(a, axis=-1) - np.mean(b, axis=-1)) ** 2
    return np.where(denom > 0, 1.0 - mse / denom, 0.0)


def fast_pearson_batch(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Vectorized Pearson r along axis=-1."""
    da = a - np.mean(a, axis=-1, keepdims=True)
    db = b - np.mean(b, axis=-1, keepdims=True)
    denom = np.sqrt(np.sum(da * da, axis=-1) * np.sum(db * db, axis=-1))
    return np.where(denom > 0, np.sum(da * db, axis=-1) / denom, 0.0)


def bootstrap_indices(n: int, n_boot: int = 10_000, seed: int = 42) -> np.ndarray:
    """Shared paired resample index matrix (n_boot x n) for consistent paired CIs."""
    return np.random.default_rng(seed).integers(0, n, size=(n_boot, n))


def ci95(samples: np.ndarray) -> list[float]:
    lo, hi = np.percentile(samples, [2.5, 97.5])
    return [float(lo), float(hi)]


def holm_bonferroni(p_values: list[float]) -> list[float]:
    """Step-down Holm-Bonferroni adjusted p-values preserving original order."""
    m = len(p_values)
    order = np.argsort(p_values)
    adj = np.empty(m, dtype=float)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, p_values[idx] * (m - rank))
        running_max = max(running_max, val)
        adj[idx] = running_max
    return [float(x) for x in adj]


def _scalar(val: Any) -> float:
    return float(np.asarray(val).item())


def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.corrcoef(np.asarray(a, dtype=float), np.asarray(b, dtype=float))[0, 1])


def paired_wilcoxon_r(err_a: np.ndarray, err_b: np.ndarray) -> tuple[float, float]:
    """Paired Wilcoxon p-value and rank-biserial effect size on |e_A| - |e_B| (negative r = A better)."""
    diff = np.asarray(err_a, dtype=float) - np.asarray(err_b, dtype=float)
    nz = diff[diff != 0.0]
    if len(nz) == 0:
        return 1.0, 0.0
    res = wilcoxon(nz, alternative="two-sided", zero_method="wilcox")
    ranks = pd.Series(np.abs(nz)).rank().to_numpy(dtype=float)
    w_pos = float(ranks[nz > 0].sum())
    w_neg = float(ranks[nz < 0].sum())
    r_rb = (w_pos - w_neg) / (w_pos + w_neg)
    return _scalar(getattr(res, "pvalue", res[1])), float(r_rb)


def icc_2_1(mat: np.ndarray) -> float:
    """Two-way random, single-measure absolute-agreement ICC(2,1) for (n_essays x k_runs)."""
    n, k = mat.shape
    grand = mat.mean()
    row_means = mat.mean(axis=1, keepdims=True)
    col_means = mat.mean(axis=0, keepdims=True)
    msr = k * np.sum((row_means - grand) ** 2) / (n - 1)
    msc = n * np.sum((col_means - grand) ** 2) / (k - 1)
    mse = np.sum((mat - row_means - col_means + grand) ** 2) / ((n - 1) * (k - 1))
    denom = msr + (k - 1) * mse + k * (msc - mse) / n
    return float((msr - mse) / denom) if denom > 0 else 0.0


# --- 2. Load Cached Predictions ---


def load_run_cache(
    essay_ids: list[str],
    run_id: int,
    model: str = DEFAULT_MODEL,
) -> tuple[dict[str, dict[str, np.ndarray]], dict[str, list[dict]]]:
    """Load cached score matrices (cond -> crit -> array) and raw records for one run_id."""
    scores: dict[str, dict[str, np.ndarray]] = {cond: {} for cond in CONDITIONS}
    records: dict[str, list[dict]] = {cond: [] for cond in CONDITIONS}
    missing: list[str] = []

    for cond in CONDITIONS:
        run_dir = DEFAULT_CACHE_DIR / model / cond / f"run{run_id}"
        cond_recs = []
        for eid in essay_ids:
            p = run_dir / f"{eid}.json"
            if not p.exists():
                missing.append(f"{cond}/run{run_id}/{eid}")
                continue
            cond_recs.append(json.loads(p.read_text(encoding="utf-8")))
        records[cond] = cond_recs
        if len(cond_recs) == len(essay_ids):
            for c in CRITERIA:
                scores[cond][c] = np.array([r["scores"][c]["score"] for r in cond_recs], dtype=float)

    if missing:
        raise FileNotFoundError(
            f"Missing {len(missing)} cached files for run{run_id} (first: {missing[0]}). "
            "Run `evaluation.run_experiment --run-llm` first."
        )
    return scores, records


# --- 3. Core Metrics & Pre-Registered Hypothesis Tests (H1, H2, H3) ---


def analyze_primary_and_hypotheses(
    test_sub: pd.DataFrame,
    scores_r1: dict[str, dict[str, np.ndarray]],
    rubric: dict,
    n_boot: int = 10_000,
    seed: int = 42,
) -> dict:
    """Compute per-criterion/macro QWK, MAE, Bias, Pearson r with 95% CIs + H1/H2/H3 tests."""
    n = len(test_sub)
    idx = bootstrap_indices(n, n_boot=n_boot, seed=seed)
    truth = {c: test_sub[col].to_numpy(dtype=float) for col, c in zip(TRAIT_COLS, CRITERIA)}
    shuffle_map = rubric["shuffled_rubric_derangement"]["target_to_source"]

    # Sanity-check exact QWK equivalence on first criterion
    assert abs(float(fast_qwk_batch(truth["cohesion"], scores_r1["full"]["cohesion"])) - qwk_half(truth["cohesion"], scores_r1["full"]["cohesion"])) < 1e-12

    # 3a. Per-condition performance + bootstrap arrays
    cond_out: dict[str, dict] = {}
    boot_qwk: dict[str, dict[str, np.ndarray]] = {cond: {} for cond in CONDITIONS}
    boot_mae: dict[str, dict[str, np.ndarray]] = {cond: {} for cond in CONDITIONS}
    boot_r: dict[str, dict[str, np.ndarray]] = {cond: {} for cond in CONDITIONS}

    for cond in CONDITIONS:
        cond_out[cond] = {}
        for c in CRITERIA:
            yt, yp = truth[c], scores_r1[cond][c]
            yt_b, yp_b = yt[idx], yp[idx]
            bq = fast_qwk_batch(yt_b, yp_b)
            bm = np.mean(np.abs(yp_b - yt_b), axis=1)
            br = fast_pearson_batch(yt_b, yp_b)
            boot_qwk[cond][c], boot_mae[cond][c], boot_r[cond][c] = bq, bm, br

            # Exploratory post-hoc mean-alignment diagnostic (clearly separated from confirmatory QWK)
            bias = float(np.mean(yp - yt))
            yp_cal = np.array([snap_half_score(v - bias) for v in yp], dtype=float)

            cond_out[cond][c] = {
                "qwk": float(fast_qwk_batch(yt, yp)),
                "qwk_ci95": ci95(bq),
                "mae": float(np.mean(np.abs(yp - yt))),
                "mae_ci95": ci95(bm),
                "bias": bias,
                "pearson_r": _pearson(yp, yt),
                "pearson_r_ci95": ci95(br),
                "mean_pred": float(np.mean(yp)),
                "std_pred": float(np.std(yp)),
                "calibrated_qwk_exploratory": qwk_half(yt, yp_cal),
                "calibrated_mae_exploratory": float(np.mean(np.abs(yp_cal - yt))),
            }

        bq_macro = np.mean(np.stack([boot_qwk[cond][c] for c in CRITERIA]), axis=0)
        bm_macro = np.mean(np.stack([boot_mae[cond][c] for c in CRITERIA]), axis=0)
        br_macro = np.mean(np.stack([boot_r[cond][c] for c in CRITERIA]), axis=0)
        boot_qwk[cond]["macro"], boot_mae[cond]["macro"], boot_r[cond]["macro"] = bq_macro, bm_macro, br_macro

        cond_out[cond]["macro"] = {
            "qwk": float(np.mean([cond_out[cond][c]["qwk"] for c in CRITERIA])),
            "qwk_ci95": ci95(bq_macro),
            "mae": float(np.mean([cond_out[cond][c]["mae"] for c in CRITERIA])),
            "mae_ci95": ci95(bm_macro),
            "bias": float(np.mean([cond_out[cond][c]["bias"] for c in CRITERIA])),
            "pearson_r": float(np.mean([cond_out[cond][c]["pearson_r"] for c in CRITERIA])),
            "pearson_r_ci95": ci95(br_macro),
            "mean_pred": float(np.mean([cond_out[cond][c]["mean_pred"] for c in CRITERIA])),
            "calibrated_qwk_exploratory": float(np.mean([cond_out[cond][c]["calibrated_qwk_exploratory"] for c in CRITERIA])),
            "calibrated_mae_exploratory": float(np.mean([cond_out[cond][c]["calibrated_mae_exploratory"] for c in CRITERIA])),
        }

    # 3b. H1: Pairwise condition comparisons (Paired Bootstrap + Wilcoxon + Holm + rank-biserial r)
    pairs = [("full", "names_only"), ("full", "shuffled"), ("names_only", "shuffled")]
    h1_out: dict[str, dict] = {}
    for a, b in pairs:
        key = f"{a}_vs_{b}"
        h1_out[key] = {}
        raw_ps = []
        for c in CRITERIA:
            dq_pt = cond_out[a][c]["qwk"] - cond_out[b][c]["qwk"]
            dm_pt = cond_out[a][c]["mae"] - cond_out[b][c]["mae"]
            dr_pt = cond_out[a][c]["pearson_r"] - cond_out[b][c]["pearson_r"]
            p_w, r_rb = paired_wilcoxon_r(np.abs(scores_r1[a][c] - truth[c]), np.abs(scores_r1[b][c] - truth[c]))
            raw_ps.append(p_w)
            h1_out[key][c] = {
                "delta_qwk": float(dq_pt),
                "delta_qwk_ci95": ci95(boot_qwk[a][c] - boot_qwk[b][c]),
                "delta_mae": float(dm_pt),
                "delta_mae_ci95": ci95(boot_mae[a][c] - boot_mae[b][c]),
                "delta_r": float(dr_pt),
                "delta_r_ci95": ci95(boot_r[a][c] - boot_r[b][c]),
                "wilcoxon_p": p_w,
                "rank_biserial_r": r_rb,
            }
        adj_ps = holm_bonferroni(raw_ps)
        for c, ap in zip(CRITERIA, adj_ps):
            h1_out[key][c]["wilcoxon_p_holm"] = ap

        # Essay-level macro absolute error Wilcoxon
        err_a_macro = np.mean([np.abs(scores_r1[a][c] - truth[c]) for c in CRITERIA], axis=0)
        err_b_macro = np.mean([np.abs(scores_r1[b][c] - truth[c]) for c in CRITERIA], axis=0)
        p_m, r_m = paired_wilcoxon_r(err_a_macro, err_b_macro)
        h1_out[key]["macro"] = {
            "delta_qwk": float(cond_out[a]["macro"]["qwk"] - cond_out[b]["macro"]["qwk"]),
            "delta_qwk_ci95": ci95(boot_qwk[a]["macro"] - boot_qwk[b]["macro"]),
            "delta_mae": float(cond_out[a]["macro"]["mae"] - cond_out[b]["macro"]["mae"]),
            "delta_mae_ci95": ci95(boot_mae[a]["macro"] - boot_mae[b]["macro"]),
            "delta_r": float(cond_out[a]["macro"]["pearson_r"] - cond_out[b]["macro"]["pearson_r"]),
            "delta_r_ci95": ci95(boot_r[a]["macro"] - boot_r[b]["macro"]),
            "wilcoxon_p": p_m,
            "rank_biserial_r": r_m,
        }

    # 3c. H2: Rubric-detail interaction — mean gain on 4 detailed criteria vs. Grammar
    det_gain_pt = float(np.mean([h1_out["full_vs_names_only"][c]["delta_qwk"] for c in DETAILED_CRITERIA]))
    gram_gain_pt = float(h1_out["full_vs_names_only"]["grammar"]["delta_qwk"])
    det_gain_b = np.mean(np.stack([boot_qwk["full"][c] - boot_qwk["names_only"][c] for c in DETAILED_CRITERIA]), axis=0)
    gram_gain_b = boot_qwk["full"]["grammar"] - boot_qwk["names_only"]["grammar"]
    h2_diff_b = det_gain_b - gram_gain_b
    h2_ci = ci95(h2_diff_b)
    h2_out = {
        "detailed_mean_delta_qwk": det_gain_pt,
        "detailed_delta_qwk_ci95": ci95(det_gain_b),
        "grammar_delta_qwk": gram_gain_pt,
        "grammar_delta_qwk_ci95": ci95(gram_gain_b),
        "interaction_diff": float(det_gain_pt - gram_gain_pt),
        "interaction_ci95": h2_ci,
        "supported": bool((det_gain_pt - gram_gain_pt) > 0 and h2_ci[0] > 0),
    }

    # 3d. H3: Shuffled rubric-following vs. name-prior dominance
    h3_per_c: dict[str, dict] = {}
    src_shifts_b, own_shifts_b = [], []
    for c in CRITERIA:
        src = shuffle_map[c]
        yt_own, yt_src = truth[c], truth[src]
        yp_f, yp_s = scores_r1["full"][c], scores_r1["shuffled"][c]

        r_shuf_src_b = fast_pearson_batch(yp_s[idx], yt_src[idx])
        r_full_src_b = fast_pearson_batch(yp_f[idx], yt_src[idx])
        r_shuf_own_b = fast_pearson_batch(yp_s[idx], yt_own[idx])
        r_full_own_b = fast_pearson_batch(yp_f[idx], yt_own[idx])

        src_shift_b = r_shuf_src_b - r_full_src_b
        own_shift_b = r_shuf_own_b - r_full_own_b
        src_shifts_b.append(src_shift_b)
        own_shifts_b.append(own_shift_b)

        r_s_src = _pearson(yp_s, yt_src)
        r_f_src = _pearson(yp_f, yt_src)
        r_s_own = _pearson(yp_s, yt_own)
        r_f_own = _pearson(yp_f, yt_own)
        h3_per_c[c] = {
            "source_criterion": src,
            "r_full_own": r_f_own,
            "r_shuf_own": r_s_own,
            "delta_own_r": float(r_s_own - r_f_own),
            "delta_own_ci95": ci95(own_shift_b),
            "r_full_src": r_f_src,
            "r_shuf_src": r_s_src,
            "delta_src_r": float(r_s_src - r_f_src),
            "delta_src_ci95": ci95(src_shift_b),
        }

    mean_src_b = np.mean(np.stack(src_shifts_b), axis=0)
    mean_own_b = np.mean(np.stack(own_shifts_b), axis=0)
    mean_src_pt = float(np.mean([h3_per_c[c]["delta_src_r"] for c in CRITERIA]))
    mean_own_pt = float(np.mean([h3_per_c[c]["delta_own_r"] for c in CRITERIA]))
    h3_out = {
        "per_criterion": h3_per_c,
        "macro_delta_src_r": mean_src_pt,
        "macro_delta_src_ci95": ci95(mean_src_b),
        "macro_delta_own_r": mean_own_pt,
        "macro_delta_own_ci95": ci95(mean_own_b),
        "supported": bool(mean_src_pt > 0 and mean_own_pt < 0),
    }

    h1a_ci = h1_out["full_vs_names_only"]["macro"]["delta_qwk_ci95"]
    h1b_ci = h1_out["full_vs_shuffled"]["macro"]["delta_qwk_ci95"]
    verdicts = {
        "H1a_full_gt_names_only": bool(h1_out["full_vs_names_only"]["macro"]["delta_qwk"] > 0 and h1a_ci[0] > 0),
        "H1b_full_gt_shuffled_raw_qwk": bool(h1_out["full_vs_shuffled"]["macro"]["delta_qwk"] > 0 and h1b_ci[0] > 0),
        "H1b_full_gt_shuffled_pearson_r": bool(
            h1_out["full_vs_shuffled"]["macro"]["delta_r"] > 0
            and h1_out["full_vs_shuffled"]["macro"]["delta_r_ci95"][0] > 0
        ),
        "H2_detailed_gt_grammar": h2_out["supported"],
        "H3_shuffled_shifts_to_source": h3_out["supported"],
    }

    return {
        "conditions": cond_out,
        "h1_pairwise": h1_out,
        "h2_rubric_detail": h2_out,
        "h3_shuffle_mechanism": h3_out,
        "verdicts": verdicts,
    }


# --- 4. Repeated-Run Stability (n=50, k=3, temp=0.2) ---


def analyze_stability(stab_ids: list[str], model: str = DEFAULT_MODEL) -> dict:
    """Compute within-essay SD, Exact %, Adjacent (<=0.5) %, and ICC(2,1) across run2/run3/run4."""
    run_scores = [load_run_cache(stab_ids, rid, model=model)[0] for rid in (2, 3, 4)]
    out: dict[str, dict] = {}
    for cond in CONDITIONS:
        out[cond] = {}
        for c in CRITERIA:
            mat = np.column_stack([rs[cond][c] for rs in run_scores])  # (50, 3)
            sds = np.std(mat, axis=1, ddof=1)
            ranges = np.max(mat, axis=1) - np.min(mat, axis=1)
            # Pairwise agreement across all 3 run pairs (2-3, 2-4, 3-4)
            p_exact, p_adj = [], []
            for i in range(3):
                for j in range(i + 1, 3):
                    diff = np.abs(mat[:, i] - mat[:, j])
                    p_exact.append(np.mean(diff == 0.0))
                    p_adj.append(np.mean(diff <= 0.5))
            out[cond][c] = {
                "mean_sd": float(np.mean(sds)),
                "all3_exact_pct": float(np.mean(ranges == 0.0) * 100.0),
                "pairwise_exact_pct": float(np.mean(p_exact) * 100.0),
                "pairwise_adj_pct": float(np.mean(p_adj) * 100.0),
                "icc_2_1": icc_2_1(mat),
            }
        out[cond]["macro"] = {
            k: float(np.mean([out[cond][c][k] for c in CRITERIA]))
            for k in ("mean_sd", "all3_exact_pct", "pairwise_exact_pct", "pairwise_adj_pct", "icc_2_1")
        }
    return out


# --- 5. Pre-Planned Error Diagnostics (MTMM/Halo, Rater Harshness, Bands, Length, PII, Quotes) ---


def analyze_diagnostics(
    train: pd.DataFrame,
    test_sub: pd.DataFrame,
    scores_r1: dict[str, dict[str, np.ndarray]],
    records_r1: dict[str, list[dict]],
    n_boot: int = 10_000,
    seed: int = 42,
) -> tuple[dict, dict]:
    """Run all zero-extra-call error diagnostics and extract qualitative error case studies."""
    idx = bootstrap_indices(len(test_sub), n_boot=n_boot, seed=seed)
    human_df = pd.DataFrame({c: test_sub[col].to_numpy(dtype=float) for col, c in zip(TRAIT_COLS, CRITERIA)})

    # 5a. Halo Effect (6x6 inter-criterion correlations & within-essay spread) + MTMM diagonal dominance
    halo_out: dict[str, dict] = {}
    h_corr = human_df.corr().to_numpy(dtype=float)
    off_mask = ~np.eye(len(CRITERIA), dtype=bool)
    h_spread = human_df.max(axis=1) - human_df.min(axis=1)
    halo_out["human"] = {
        "corr_matrix": h_corr.round(4).tolist(),
        "mean_off_diag_r": float(h_corr[off_mask].mean()),
        "mean_spread": float(h_spread.mean()),
        "pct_spread_le_1": float((h_spread <= 1.0).mean() * 100.0),
    }

    mtmm_out: dict[str, dict] = {}
    for cond in CONDITIONS:
        pred_df = pd.DataFrame({c: scores_r1[cond][c] for c in CRITERIA})
        p_corr = pred_df.corr().to_numpy(dtype=float)
        p_spread = pred_df.max(axis=1) - pred_df.min(axis=1)
        halo_out[cond] = {
            "corr_matrix": p_corr.round(4).tolist(),
            "mean_off_diag_r": float(p_corr[off_mask].mean()),
            "mean_spread": float(p_spread.mean()),
            "pct_spread_le_1": float((p_spread <= 1.0).mean() * 100.0),
        }

        # MTMM matrix: rows = LLM criterion c, cols = Human criterion k
        mtmm_mat = np.zeros((len(CRITERIA), len(CRITERIA)))
        diag_checks = {}
        for i, c in enumerate(CRITERIA):
            p_arr = pred_df[c].to_numpy(dtype=float)
            for j, k in enumerate(CRITERIA):
                mtmm_mat[i, j] = _pearson(p_arr, human_df[k].to_numpy(dtype=float))
            best_off_j = int(np.argmax([mtmm_mat[i, j] if j != i else -2.0 for j in range(len(CRITERIA))]))
            best_off_c = CRITERIA[best_off_j]
            h_own = human_df[c].to_numpy(dtype=float)
            h_off = human_df[best_off_c].to_numpy(dtype=float)
            margin_b = fast_pearson_batch(p_arr[idx], h_own[idx]) - fast_pearson_batch(p_arr[idx], h_off[idx])
            diag_checks[c] = {
                "diag_r": float(mtmm_mat[i, i]),
                "max_off_diag_c": best_off_c,
                "max_off_diag_r": float(mtmm_mat[i, best_off_j]),
                "margin": float(mtmm_mat[i, i] - mtmm_mat[i, best_off_j]),
                "margin_ci95": ci95(margin_b),
                "passes_point": bool(mtmm_mat[i, i] > mtmm_mat[i, best_off_j]),
                "passes_ci95": bool(ci95(margin_b)[0] > 0),
            }
        mtmm_out[cond] = {
            "matrix": mtmm_mat.round(4).tolist(),
            "diagonal_dominance": diag_checks,
            "n_pass_point": sum(v["passes_point"] for v in diag_checks.values()),
            "n_pass_ci95": sum(v["passes_ci95"] for v in diag_checks.values()),
        }

    # 5b. Rater-Harshness Attribution (computed strictly out-of-sample on train.csv raters!) & 4-Tier Variation
    raw_clean = load_clean_raw_raters()
    train_ids = list(train["text_id_kaggle"].astype(str))
    raw_train = pd.DataFrame(raw_clean.loc[raw_clean["text_id_kaggle"].isin(train_ids)])

    # Out-of-sample rater severity (mean across all 6 traits assigned by each rater on train.csv)
    rater_buckets: dict[str, list[float]] = {}
    for side in ("1", "2"):
        means6 = raw_train[[f"{col}_{side}" for col in TRAIT_COLS]].mean(axis=1).to_numpy(dtype=float)
        for r_name, val in zip(raw_train[f"Rater_{side}"].astype(str), means6):
            rater_buckets.setdefault(r_name, []).append(float(val))
    rater_train_map: dict[str, float] = {k: float(np.mean(v)) for k, v in rater_buckets.items()}
    global_train_mean = float(np.mean(list(rater_train_map.values())))

    test_raw = test_sub.merge(raw_clean, on="text_id_kaggle", how="inner")
    r1_sev = np.array([rater_train_map.get(str(r), global_train_mean) for r in test_raw["Rater_1"]], dtype=float)
    r2_sev = np.array([rater_train_map.get(str(r), global_train_mean) for r in test_raw["Rater_2"]], dtype=float)
    # Positive harshness = assigned raters scored LOWER than average on train.csv (e.g., rater_9)
    pair_harshness = global_train_mean - 0.5 * (r1_sev + r2_sev)

    # Human disagreement sum across the 6 analytic traits -> 4 Human-Variation Tiers
    sum_diff_6 = np.sum(
        [np.abs(test_raw[f"{col}_1"].to_numpy(dtype=float) - test_raw[f"{col}_2"].to_numpy(dtype=float)) for col in TRAIT_COLS],
        axis=0,
    )
    tiers = np.where(
        sum_diff_6 == 0,
        "0_Exact_Agree",
        np.where(sum_diff_6 <= 2, "1_Low_Var", np.where(sum_diff_6 <= 4, "2_Mod_Var", "3_High_Var")),
    )

    harshness_out: dict[str, dict] = {}
    variation_out: dict[str, dict] = {}
    for cond in CONDITIONS:
        pred_macro = np.mean([scores_r1[cond][c] for c in CRITERIA], axis=0)
        true_macro = human_df.mean(axis=1).to_numpy(dtype=float)
        resid_macro = pred_macro - true_macro
        mae_essay = np.mean([np.abs(scores_r1[cond][c] - human_df[c].to_numpy(dtype=float)) for c in CRITERIA], axis=0)

        sp_h = spearmanr(pair_harshness, resid_macro)
        harshness_out[cond] = {
            "spearman_r_harshness_vs_residual": _scalar(sp_h[0]),
            "p_value": _scalar(sp_h[1]),
        }

        tier_stats = {}
        for tname in ("0_Exact_Agree", "1_Low_Var", "2_Mod_Var", "3_High_Var"):
            mask = tiers == tname
            tier_stats[tname] = {
                "n": int(mask.sum()),
                "mean_mae": float(mae_essay[mask].mean()) if mask.any() else None,
                "mean_bias": float(resid_macro[mask].mean()) if mask.any() else None,
            }
        # Per-criterion pooled exact agreement (|R1-R2|==0) vs disagreement (|R1-R2|>=1)
        exact_errs, disag_errs = [], []
        for col, c in zip(TRAIT_COLS, CRITERIA):
            h_diff = np.abs(test_raw[f"{col}_1"].to_numpy(dtype=float) - test_raw[f"{col}_2"].to_numpy(dtype=float))
            e_abs = np.abs(scores_r1[cond][c] - human_df[c].to_numpy(dtype=float))
            exact_errs.extend(e_abs[h_diff == 0].tolist())
            disag_errs.extend(e_abs[h_diff >= 1].tolist())
        u_res = mannwhitneyu(exact_errs, disag_errs, alternative="two-sided")
        variation_out[cond] = {
            "tiers": tier_stats,
            "pooled_exact_agree_mae": float(np.mean(exact_errs)),
            "pooled_disagree_mae": float(np.mean(disag_errs)),
            "mannwhitney_u_p": _scalar(u_res[1]),
        }

    # 5c. Score-Band Error Breakdown (Low <=2.0, Mid 2.5-3.5, High >=4.0)
    bands_out: dict[str, dict] = {}
    band_col = test_sub["score_band"].to_numpy(dtype=str)
    for cond in CONDITIONS:
        mae_essay = np.mean([np.abs(scores_r1[cond][c] - human_df[c].to_numpy(dtype=float)) for c in CRITERIA], axis=0)
        bias_essay = np.mean([scores_r1[cond][c] - human_df[c].to_numpy(dtype=float) for c in CRITERIA], axis=0)
        bands_out[cond] = {}
        for bname in ("Low", "Mid", "High"):
            m = band_col == bname
            bands_out[cond][bname] = {
                "n": int(m.sum()),
                "mae": float(mae_essay[m].mean()),
                "bias": float(bias_essay[m].mean()),
            }

    # 5d. Length / Verbosity Bias & PII Placeholder Penalty
    wc = test_sub["wc_actual"].to_numpy(dtype=float)
    has_pii = np.array([bool(PII_PATTERN.search(str(t))) for t in test_sub["full_text"]], dtype=bool)
    length_out: dict[str, dict] = {}
    pii_out: dict[str, Any] = {"n_with_pii": int(has_pii.sum()), "n_clean": int((~has_pii).sum())}

    for cond in CONDITIONS:
        length_out[cond] = {}
        for c in CRITERIA:
            sp_c = spearmanr(wc, scores_r1[cond][c] - human_df[c].to_numpy(dtype=float))
            length_out[cond][c] = {"spearman_r": _scalar(sp_c[0]), "p_value": _scalar(sp_c[1])}
        resid_macro = np.mean([scores_r1[cond][c] - human_df[c].to_numpy(dtype=float) for c in CRITERIA], axis=0)
        sp_m = spearmanr(wc, resid_macro)
        length_out[cond]["macro"] = {"spearman_r": _scalar(sp_m[0]), "p_value": _scalar(sp_m[1])}

        pii_out[cond] = {}
        for c in ("conventions", "vocabulary"):
            res_c = scores_r1[cond][c] - human_df[c].to_numpy(dtype=float)
            u_pii = mannwhitneyu(res_c[has_pii], res_c[~has_pii], alternative="two-sided")
            pii_out[cond][c] = {
                "pii_mean_bias": float(res_c[has_pii].mean()),
                "clean_mean_bias": float(res_c[~has_pii].mean()),
                "mannwhitney_p": _scalar(u_pii[1]),
            }

    # 5e. Score-grid distribution across 1.0..5.0 (exposes ceiling compression at 4.0)
    grid_vals = [1.0 + 0.5 * i for i in range(9)]
    score_dist: dict[str, dict[str, float]] = {}
    h_flat = human_df.to_numpy(dtype=float).ravel()
    score_dist["human"] = {f"{v:.1f}": float(np.mean(h_flat == v) * 100.0) for v in grid_vals}
    for cond in CONDITIONS:
        c_flat = np.concatenate([scores_r1[cond][c] for c in CRITERIA])
        score_dist[cond] = {f"{v:.1f}": float(np.mean(c_flat == v) * 100.0) for v in grid_vals}

    # 5f. Quote Faithfulness Audit & Qualitative Case Studies
    text_list = test_sub["full_text"].tolist()
    quotes_out: dict[str, dict] = {}
    for cond in CONDITIONS:
        per_c = {}
        tot_ex, tot_nm, tot_n = 0, 0, 0
        for c in CRITERIA:
            ex_cnt, nm_cnt = 0, 0
            for rec, txt in zip(records_r1[cond], text_list):
                ex, nm = quote_in_essay(rec["scores"][c]["quote"], txt)
                ex_cnt += int(ex)
                nm_cnt += int(nm)
            n_c = len(text_list)
            tot_ex += ex_cnt
            tot_nm += nm_cnt
            tot_n += n_c
            per_c[c] = {"exact_pct": float(ex_cnt / n_c * 100.0), "norm_pct": float(nm_cnt / n_c * 100.0)}
        quotes_out[cond] = {
            "exact_pct": float(tot_ex / tot_n * 100.0),
            "norm_pct": float(tot_nm / tot_n * 100.0),
            "per_criterion": per_c,
        }

    # Extract concrete error case studies (worst 8 MAE under full, best 4 MAE, plus 4 high-band under-scored)
    full_mae = np.mean([np.abs(scores_r1["full"][c] - human_df[c].values) for c in CRITERIA], axis=0)
    full_bias = np.mean([scores_r1["full"][c] - human_df[c].values for c in CRITERIA], axis=0)

    def _pack_case(i: int, tag: str) -> dict:
        row = test_sub.iloc[i]
        txt = str(row["full_text"])
        rec_f = records_r1["full"][i]
        rec_s = records_r1["shuffled"][i]
        return {
            "tag": tag,
            "essay_id": str(row["text_id_kaggle"]),
            "prompt": str(row["prompt"]),
            "score_band": str(row["score_band"]),
            "wc_actual": int(row["wc_actual"]),
            "human_sum_diff_6": int(sum_diff_6[i]),
            "full_mae": round(float(full_mae[i]), 3),
            "full_bias": round(float(full_bias[i]), 3),
            "human_scores": {c: float(human_df[c].iloc[i]) for c in CRITERIA},
            "full_scores": {c: float(scores_r1["full"][c][i]) for c in CRITERIA},
            "names_only_scores": {c: float(scores_r1["names_only"][c][i]) for c in CRITERIA},
            "shuffled_scores": {c: float(scores_r1["shuffled"][c][i]) for c in CRITERIA},
            "full_evidence": {
                c: {
                    "quote": rec_f["scores"][c]["quote"],
                    "quote_exact": quote_in_essay(rec_f["scores"][c]["quote"], txt)[0],
                    "justification": rec_f["scores"][c]["justification"],
                }
                for c in CRITERIA
            },
            "shuffled_evidence_sample": {
                c: rec_s["scores"][c]["justification"] for c in ("syntax", "vocabulary", "phraseology")
            },
        }

    worst_idx = np.argsort(-full_mae)[:8]
    best_idx = np.argsort(full_mae)[:4]
    case_studies = {
        "worst_full_mae": [_pack_case(int(i), "worst_full_mae") for i in worst_idx],
        "best_full_mae": [_pack_case(int(i), "best_full_mae") for i in best_idx],
    }

    diagnostics = {
        "halo": halo_out,
        "mtmm": mtmm_out,
        "rater_harshness": harshness_out,
        "human_variation": variation_out,
        "score_bands": bands_out,
        "score_distribution": score_dist,
        "length_bias": length_out,
        "pii_penalty": pii_out,
        "quote_faithfulness": quotes_out,
    }
    return diagnostics, case_studies


# --- 6. Console Report Printer & Pipeline Entrypoint ---


def print_summary_tables(summary: dict, baselines: dict | None) -> None:
    """Print clean BeautifulTable summaries for all main results, hypotheses, and diagnostics."""
    conds = summary["primary"]["conditions"]

    # Table 1: Macro Comparison (Baselines vs. 3 Conditions vs. Human Ceiling)
    rows_macro = []
    if baselines:
        bm = baselines["metrics"]["macro"]
        rows_macro.append(["Mean Baseline", 0.0, "-", bm["mean_mae"], "-", "-", "-"])
        rows_macro.append(["Word-Count Ridge", bm["wc_qwk"], "-", bm["wc_mae"], "-", "-", "-"])
        rows_macro.append(["TF-IDF + Ridge", bm["tfidf_qwk"], "-", bm["tfidf_mae"], "-", "-", "-"])
    for cond in CONDITIONS:
        m = conds[cond]["macro"]
        rows_macro.append([
            f"LLM ({cond})",
            m["qwk"],
            f"[{m['qwk_ci95'][0]:.3f}, {m['qwk_ci95'][1]:.3f}]",
            m["mae"],
            f"{m['bias']:+.3f}",
            m["pearson_r"],
            m["calibrated_qwk_exploratory"],
        ])
    if baselines:
        bm = baselines["metrics"]["macro"]
        rows_macro.append(["Human Ceiling (R1 vs R2)", bm["human_subset_qwk"], "-", bm["human_subset_mae"], "-", "-", "-"])
        rows_macro.append(["Paper Table 1 Kappa", bm["paper_table1_kappa"], "-", "-", "-", "-", "-"])

    viz.show_table(
        rows_macro,
        headers=["Model / Benchmark", "Macro_QWK", "QWK_95%_CI", "Macro_MAE", "Bias", "Pearson_r", "Cal_QWK*"],
        title="Table 1: Macro Performance on Locked N=200 Test Subset (*Cal_QWK = Exploratory Mean-Aligned)",
        precision=3,
    )

    # Table 2: Per-Criterion QWK & Paired Hypothesis Tests (Full vs. Names-Only & Full vs. Shuffled)
    h1 = summary["primary"]["h1_pairwise"]
    rows_crit = []
    for c in CRITERIA:
        fn = h1["full_vs_names_only"][c]
        fs = h1["full_vs_shuffled"][c]
        rows_crit.append([
            c.capitalize(),
            conds["full"][c]["qwk"],
            conds["names_only"][c]["qwk"],
            conds["shuffled"][c]["qwk"],
            f"{fn['delta_qwk']:+.3f}",
            fn["wilcoxon_p_holm"],
            f"{fn['rank_biserial_r']:+.3f}",
            f"{fs['delta_qwk']:+.3f}",
            f"{fs['delta_r']:+.3f}",
        ])
    rows_crit.append([
        "MACRO",
        conds["full"]["macro"]["qwk"],
        conds["names_only"]["macro"]["qwk"],
        conds["shuffled"]["macro"]["qwk"],
        f"{h1['full_vs_names_only']['macro']['delta_qwk']:+.3f}",
        h1["full_vs_names_only"]["macro"]["wilcoxon_p"],
        f"{h1['full_vs_names_only']['macro']['rank_biserial_r']:+.3f}",
        f"{h1['full_vs_shuffled']['macro']['delta_qwk']:+.3f}",
        f"{h1['full_vs_shuffled']['macro']['delta_r']:+.3f}",
    ])
    viz.show_table(
        rows_crit,
        headers=["Criterion", "Full_QWK", "Names_QWK", "Shuf_QWK", "dQWK(F-N)", "p_Holm", "r_rb(F-N)", "dQWK(F-S)", "d_r(F-S)"],
        title="Table 2: Per-Criterion QWK & Paired Tests (Wilcoxon Holm-Adjusted + Rank-Biserial r)",
        precision=3,
    )

    # Table 3: Stability (n=50, k=3, temp=0.2) + Halo + Quotes
    stab = summary["stability"]
    diag = summary["diagnostics"]
    rows_stab = []
    for cond in CONDITIONS:
        sm = stab[cond]["macro"]
        rows_stab.append([
            cond,
            sm["mean_sd"],
            sm["pairwise_exact_pct"],
            sm["pairwise_adj_pct"],
            sm["icc_2_1"],
            diag["halo"][cond]["mean_off_diag_r"],
            f"{diag['mtmm'][cond]['n_pass_point']}/6",
            diag["quote_faithfulness"][cond]["exact_pct"],
            diag["rater_harshness"][cond]["spearman_r_harshness_vs_residual"],
        ])
    viz.show_table(
        rows_stab,
        headers=["Condition", "Run_SD", "Exact_%", "Adj<=0.5_%", "ICC(2,1)", "Halo_r", "MTMM_Pass", "Quote_Ex%", "Harsh_rho"],
        title="Table 3: Stability (n=50, k=3), Halo/MTMM, Quote Faithfulness & Rater-Harshness Attribution",
        precision=3,
    )


def run_full_analysis(model: str = DEFAULT_MODEL, n_boot: int = 10_000, seed: int = 42) -> dict:
    """Execute complete offline RQ #1 analysis and save JSON artifacts."""
    train, test = load_splits()
    test_sub = select_stratified_subset(test, n=200, seed=seed)
    stab_sub = select_stratified_subset(test_sub, n=50, seed=seed)
    rubric = load_rubric()

    scores_r1, records_r1 = load_run_cache(test_sub["text_id_kaggle"].tolist(), run_id=1, model=model)
    primary = analyze_primary_and_hypotheses(test_sub, scores_r1, rubric, n_boot=n_boot, seed=seed)
    stability = analyze_stability(stab_sub["text_id_kaggle"].tolist(), model=model)
    diagnostics, case_studies = analyze_diagnostics(train, test_sub, scores_r1, records_r1, n_boot=n_boot, seed=seed)

    base_path = RESULTS_DIR / "baselines_and_ceiling.json"
    baselines = json.loads(base_path.read_text(encoding="utf-8")) if base_path.exists() else None

    summary = {
        "model": model,
        "n_test_subset": len(test_sub),
        "n_stability": len(stab_sub),
        "seed": seed,
        "n_bootstrap": n_boot,
        "subset_sha256": subset_sha256(test_sub),
        "baselines_and_ceiling": baselines["metrics"] if baselines else None,
        "primary": primary,
        "stability": stability,
        "diagnostics": diagnostics,
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "metrics_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (RESULTS_DIR / "error_case_studies.json").write_text(
        json.dumps(case_studies, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print_summary_tables(summary, baselines)
    h2 = primary["h2_rubric_detail"]
    h3 = primary["h3_shuffle_mechanism"]
    print(f"\nH2 (Detailed vs Grammar dQWK): detailed={h2['detailed_mean_delta_qwk']:+.3f}, "
          f"grammar={h2['grammar_delta_qwk']:+.3f}, diff={h2['interaction_diff']:+.3f} "
          f"95% CI=[{h2['interaction_ci95'][0]:+.3f}, {h2['interaction_ci95'][1]:+.3f}] -> supported={h2['supported']}")
    print(f"H3 (Shuffled source shift): delta_src_r={h3['macro_delta_src_r']:+.3f} "
          f"95% CI=[{h3['macro_delta_src_ci95'][0]:+.3f}, {h3['macro_delta_src_ci95'][1]:+.3f}], "
          f"delta_own_r={h3['macro_delta_own_r']:+.3f} -> supported={h3['supported']}")
    print(f"Verdicts: {primary['verdicts']}")
    print(f"Saved -> results/metrics_summary.json & results/error_case_studies.json")
    return summary


if __name__ == "__main__":
    run_full_analysis()
