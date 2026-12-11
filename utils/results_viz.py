"""Publication-grade matplotlib figures for ELLIPSE RQ #1 results.

Reads `results/metrics_summary.json` and writes 6 clean PNGs to `results/figures/`.
Works both headless (`show=False`, used by `reproduce.py`) and inline in Jupyter
(`show=True`, used by `analysis/02_rq1_results_and_error_analysis.ipynb`).

Usage:
  uv run python -m utils.results_viz
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

if "ipykernel" not in sys.modules:
    matplotlib.use("Agg")  # Safe headless backend for CLI and reproduce.py

from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

from model.schemas import CONDITIONS, CRITERIA

ROOT = Path(__file__).resolve().parent.parent
SUMMARY_PATH = ROOT / "results" / "metrics_summary.json"
FIGURES_DIR = ROOT / "results" / "figures"

sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams["figure.dpi"] = 140

COND_LABELS = {"full": "Full Rubric", "names_only": "Names-Only", "shuffled": "Shuffled Rubric"}
COND_COLORS = {"full": "#1E88E5", "names_only": "#78909C", "shuffled": "#FB8C00"}
RUBRIC_WORDS = {
    "cohesion": 121,
    "syntax": 99,
    "vocabulary": 122,
    "phraseology": 104,
    "grammar": 34,
    "conventions": 73,
}


def _finalize(fig: Figure, out_path: Path | None = None, show: bool = False) -> None:
    """Tighten layout, optionally save PNG to disk, and display once or close cleanly."""
    fig.tight_layout()
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out_path, dpi=220, bbox_inches="tight")
    if show:
        plt.show()
    else:
        plt.close(fig)


# --- Figure 1: Main QWK Comparison + Calibration vs. Ranking Decomposition ---


def plot_main_comparison(summary: dict, out_path: Path | None = None, show: bool = False) -> None:
    conds = summary["primary"]["conditions"]
    base = summary.get("baselines_and_ceiling") or {}

    fig, axes = plt.subplots(1, 2, figsize=(14.5, 4.9), gridspec_kw={"width_ratios": [1.55, 1.0]})

    # Panel A: Per-criterion + Macro QWK with 95% bootstrap CIs
    keys = list(CRITERIA) + ["macro"]
    labels = [c.capitalize() for c in CRITERIA] + ["MACRO"]
    x = np.arange(len(keys))
    w = 0.25

    for idx, cond in enumerate(CONDITIONS):
        vals = np.array([conds[cond][k]["qwk"] for k in keys])
        lo = vals - np.array([conds[cond][k]["qwk_ci95"][0] for k in keys])
        hi = np.array([conds[cond][k]["qwk_ci95"][1] for k in keys]) - vals
        axes[0].bar(
            x + (idx - 1) * w,
            vals,
            width=w,
            color=COND_COLORS[cond],
            label=COND_LABELS[cond],
            yerr=[np.maximum(0, lo), np.maximum(0, hi)],
            capsize=2.5,
            error_kw={"lw": 1.0, "ecolor": "#263238"},
        )

    if base:
        axes[0].axhline(
            base["macro"]["tfidf_qwk"], color="#546E7A", ls=":", lw=1.4,
            label=f"TF-IDF Floor ({base['macro']['tfidf_qwk']:.3f})",
        )
        axes[0].axhline(
            base["macro"]["human_subset_qwk"], color="#2E7D32", ls="--", lw=1.5,
            label=f"Human Ceiling ({base['macro']['human_subset_qwk']:.3f})",
        )

    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, rotation=18, ha="right", fontsize=9)
    axes[0].set_ylim(0, 0.65)
    axes[0].set_ylabel("Quadratic Weighted Kappa (QWK)")
    axes[0].set_title("A. Per-Criterion & Macro QWK (95% Paired Bootstrap CI)")
    axes[0].legend(fontsize=8, ncol=2, loc="upper right")

    # Panel B: Raw QWK vs. Bias-Free Pearson r vs. Exploratory Mean-Aligned QWK
    metrics_keys = [
        ("qwk", "Raw QWK\n(Confirmatory)"),
        ("pearson_r", "Pearson r\n(Bias-Free Rank)"),
        ("calibrated_qwk_exploratory", "Mean-Aligned QWK*\n(Exploratory)"),
    ]
    mx = np.arange(len(metrics_keys))
    for idx, cond in enumerate(CONDITIONS):
        vals = [conds[cond]["macro"][mk] for mk, _ in metrics_keys]
        bars = axes[1].bar(mx + (idx - 1) * w, vals, width=w, color=COND_COLORS[cond], label=COND_LABELS[cond])
        for bar, v in zip(bars, vals):
            axes[1].text(bar.get_x() + bar.get_width() / 2, v + 0.012, f"{v:.3f}", ha="center", fontsize=7.8)

    axes[1].set_xticks(mx)
    axes[1].set_xticklabels([lbl for _, lbl in metrics_keys], fontsize=8.8)
    axes[1].set_ylim(0, 0.80)
    axes[1].set_ylabel("Macro Metric Value")
    axes[1].set_title("B. Harshness-Bias Confound: Raw QWK vs. Ranking & Alignment")
    bias_note = "Signed Bias (pred - human):\n" + " | ".join(
        f"{COND_LABELS[c].split()[0]}={conds[c]['macro']['bias']:+.2f}" for c in CONDITIONS
    )
    axes[1].text(
        0.5, 0.97, bias_note, transform=axes[1].transAxes, ha="center", va="top",
        fontsize=8.0, bbox={"boxstyle": "round,pad=0.35", "fc": "#FFF8E1", "ec": "#FFB300"},
    )

    _finalize(fig, out_path, show)


# --- Figure 2: H2 (Rubric Detail Gain) & H3 (Shuffled Rubric Mechanism) ---


def plot_h2_and_h3(summary: dict, out_path: Path | None = None, show: bool = False) -> None:
    h1_fn = summary["primary"]["h1_pairwise"]["full_vs_names_only"]
    h2 = summary["primary"]["h2_rubric_detail"]
    h3 = summary["primary"]["h3_shuffle_mechanism"]

    fig, axes = plt.subplots(1, 2, figsize=(13.8, 4.7))

    # Panel A: H2 delta QWK (Full - Names-Only) sorted by rubric word count
    order = sorted(CRITERIA, key=lambda c: RUBRIC_WORDS[c])
    y = np.arange(len(order))
    deltas = np.array([h1_fn[c]["delta_qwk"] for c in order])
    lo = deltas - np.array([h1_fn[c]["delta_qwk_ci95"][0] for c in order])
    hi = np.array([h1_fn[c]["delta_qwk_ci95"][1] for c in order]) - deltas
    colors = ["#E53935" if c == "grammar" else ("#8E24AA" if c == "conventions" else "#1E88E5") for c in order]

    axes[0].barh(
        y, deltas, color=colors, height=0.58,
        xerr=[np.maximum(0, lo), np.maximum(0, hi)], capsize=3, error_kw={"lw": 1.1},
    )
    axes[0].axvline(0, color="#263238", lw=1.0)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([f"{c.capitalize()} ({RUBRIC_WORDS[c]}w)" for c in order], fontsize=9)
    axes[0].set_xlabel(r"$\Delta$QWK (Full Rubric $-$ Names-Only) with 95% CI")
    axes[0].set_title(
        f"A. H2 Rubric-Detail Gain (Detailed={h2['detailed_mean_delta_qwk']:+.3f} vs. Grammar={h2['grammar_delta_qwk']:+.3f})"
    )

    # Panel B: H3 Shuffled correlation shift toward source s(c) vs. own label c
    y3 = np.arange(len(CRITERIA))
    own_d = [h3["per_criterion"][c]["delta_own_r"] for c in CRITERIA]
    src_d = [h3["per_criterion"][c]["delta_src_r"] for c in CRITERIA]
    h_bar = 0.34
    axes[1].barh(y3 + h_bar / 2, own_d, height=h_bar, color="#546E7A", label=r"$\Delta r$ with Own Label $c$")
    axes[1].barh(y3 - h_bar / 2, src_d, height=h_bar, color="#FB8C00", label=r"$\Delta r$ with Shuffled Source $s(c)$")
    axes[1].axvline(0, color="#263238", lw=1.0)
    axes[1].set_yticks(y3)
    axes[1].set_yticklabels(
        [f"{c.capitalize()} <- {h3['per_criterion'][c]['source_criterion'][:4]}" for c in CRITERIA], fontsize=8.8
    )
    axes[1].set_xlabel(r"Correlation Shift $\Delta r$ (Shuffled $-$ Full)")
    axes[1].set_title(
        f"B. H3 Shuffled Mechanism (Macro $\\Delta r_{{src}}$={h3['macro_delta_src_r']:+.3f}, $\\Delta r_{{own}}$={h3['macro_delta_own_r']:+.3f})"
    )
    axes[1].legend(fontsize=8.2, loc="lower left")

    _finalize(fig, out_path, show)


# --- Figure 3: Halo Effect (Human vs. LLM) & MTMM Discriminant Matrix ---


def plot_halo_and_mtmm(summary: dict, out_path: Path | None = None, show: bool = False) -> None:
    halo = summary["diagnostics"]["halo"]
    mtmm_full = summary["diagnostics"]["mtmm"]["full"]
    short = [c[:4].capitalize() for c in CRITERIA]

    fig, axes = plt.subplots(1, 3, figsize=(15.4, 4.5))

    sns.heatmap(
        np.array(halo["human"]["corr_matrix"]),
        annot=True, fmt=".2f", cmap="YlGnBu", vmin=0.45, vmax=1.0,
        xticklabels=short, yticklabels=short, square=True, cbar=False, ax=axes[0],
    )
    axes[0].set_title(f"A. Human 6x6 Halo\n(mean off-diag r = {halo['human']['mean_off_diag_r']:.2f})")

    sns.heatmap(
        np.array(halo["full"]["corr_matrix"]),
        annot=True, fmt=".2f", cmap="YlGnBu", vmin=0.45, vmax=1.0,
        xticklabels=short, yticklabels=short, square=True, cbar=False, ax=axes[1],
    )
    axes[1].set_title(f"B. LLM Full Rubric 6x6 Halo\n(mean off-diag r = {halo['full']['mean_off_diag_r']:.2f})")

    sns.heatmap(
        np.array(mtmm_full["matrix"]),
        annot=True, fmt=".2f", cmap="OrRd", vmin=0.40, vmax=0.75,
        xticklabels=short, yticklabels=short, square=True, ax=axes[2],
    )
    for i in range(len(CRITERIA)):
        axes[2].add_patch(Rectangle((i, i), 1, 1, fill=False, edgecolor="#1B5E20", lw=2.2))
    axes[2].set_xlabel("Human Criterion")
    axes[2].set_ylabel("LLM (Full) Criterion")
    axes[2].set_title(f"C. MTMM Matrix (Full vs. Human)\n(Diagonal Dominant: {mtmm_full['n_pass_point']}/6)")

    _finalize(fig, out_path, show)


# --- Figure 4: Score-Band Breakdown & Human-Disagreement / Harshness Attribution ---


def plot_error_diagnostics(summary: dict, out_path: Path | None = None, show: bool = False) -> None:
    bands = summary["diagnostics"]["score_bands"]
    var_full = summary["diagnostics"]["human_variation"]["full"]
    harsh_full = summary["diagnostics"]["rater_harshness"]["full"]

    fig, axes = plt.subplots(1, 2, figsize=(13.6, 4.6))

    # Panel A: MAE by score band across all 3 conditions (with signed bias labels)
    b_names = ["Low", "Mid", "High"]
    bx = np.arange(len(b_names))
    w = 0.25
    for idx, cond in enumerate(CONDITIONS):
        maes = [bands[cond][b]["mae"] for b in b_names]
        biases = [bands[cond][b]["bias"] for b in b_names]
        bars = axes[0].bar(bx + (idx - 1) * w, maes, width=w, color=COND_COLORS[cond], label=COND_LABELS[cond])
        for bar, bi in zip(bars, biases):
            axes[0].text(
                bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.025,
                f"{bi:+.2f}", ha="center", fontsize=7.6,
            )
    axes[0].set_xticks(bx)
    axes[0].set_xticklabels([f"{b}\n(n={bands['full'][b]['n']})" for b in b_names], fontsize=9)
    axes[0].set_ylim(0, max(bands["names_only"]["High"]["mae"], bands["full"]["High"]["mae"]) + 0.25)
    axes[0].set_ylabel("Mean Absolute Error (MAE)")
    axes[0].set_title("A. Error & Signed Bias (bar labels) by Human Score Band")
    axes[0].legend(fontsize=8.2, loc="upper left")

    # Panel B: 4-Tier Human Disagreement vs. LLM (Full) MAE + Rater-Harshness annotation
    tier_keys = ["0_Exact_Agree", "1_Low_Var", "2_Mod_Var", "3_High_Var"]
    tier_lbls = ["Exact\n(diff=0)", "Low Var\n(1-2)", "Mod Var\n(3-4)", "High Var\n(>=5)"]
    t_vals = [var_full["tiers"][t]["mean_mae"] or 0.0 for t in tier_keys]
    t_ns = [var_full["tiers"][t]["n"] for t in tier_keys]
    bars = axes[1].bar(range(len(tier_keys)), t_vals, color="#455A64", width=0.55)
    for bar, v, n in zip(bars, t_vals, t_ns):
        axes[1].text(bar.get_x() + bar.get_width() / 2, v + 0.015, f"{v:.3f}\n(n={n})", ha="center", fontsize=8.2)
    axes[1].set_xticks(range(len(tier_keys)))
    axes[1].set_xticklabels(tier_lbls, fontsize=8.8)
    axes[1].set_ylim(0, max(t_vals) + 0.25)
    axes[1].set_ylabel("LLM Full Rubric MAE")
    axes[1].set_title("B. LLM Error Across Human Disagreement Tiers")
    note = (
        f"Out-of-sample Rater Harshness vs. Residual:\n"
        f"Spearman rho = {harsh_full['spearman_r_harshness_vs_residual']:+.3f} (p = {harsh_full['p_value']:.3g})\n"
        f"Pooled Exact vs. Disagree MAE: {var_full['pooled_exact_agree_mae']:.3f} vs. {var_full['pooled_disagree_mae']:.3f} "
        f"(p = {var_full['mannwhitney_u_p']:.3g})"
    )
    axes[1].text(
        0.5, 0.96, note, transform=axes[1].transAxes, ha="center", va="top",
        fontsize=7.9, bbox={"boxstyle": "round,pad=0.35", "fc": "#ECEFF1", "ec": "#607D8B"},
    )

    _finalize(fig, out_path, show)


# --- Figure 5: Run-to-Run Stability (ICC) & Score Distribution (Ceiling Compression) ---


def plot_stability_and_distribution(summary: dict, out_path: Path | None = None, show: bool = False) -> None:
    stab = summary["stability"]
    dist = summary["diagnostics"]["score_distribution"]

    fig, axes = plt.subplots(1, 2, figsize=(14.0, 4.7))

    # Panel A: Per-criterion + Macro ICC(2,1) across k=3 stochastic runs (temp=0.2, n=50)
    keys = list(CRITERIA) + ["macro"]
    labels = [c.capitalize() for c in CRITERIA] + ["MACRO"]
    x = np.arange(len(keys))
    w = 0.25
    for idx, cond in enumerate(CONDITIONS):
        iccs = [stab[cond][k]["icc_2_1"] for k in keys]
        axes[0].bar(x + (idx - 1) * w, iccs, width=w, color=COND_COLORS[cond], label=COND_LABELS[cond])
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, rotation=18, ha="right", fontsize=8.8)
    axes[0].set_ylim(0.65, 0.98)
    axes[0].set_ylabel("ICC(2,1) Across k=3 Runs (temp=0.2)")
    axes[0].set_title("A. Run-to-Run Consistency (n=50 Stratified Essays)")
    axes[0].legend(fontsize=8.2, loc="lower left")

    # Panel B: Score distribution across 1.0..5.0 showing 4.0 ceiling compression & harshness shift
    grid = [f"{1.0 + 0.5 * i:.1f}" for i in range(9)]
    gx = np.arange(len(grid))
    axes[1].plot(gx, [dist["human"][g] for g in grid], marker="o", lw=2.3, color="#2E7D32", label="Human Targets (ELLIPSE)")
    for cond in CONDITIONS:
        axes[1].plot(
            gx, [dist[cond][g] for g in grid], marker="s", lw=1.8, ls="--" if cond != "full" else "-",
            color=COND_COLORS[cond], label=COND_LABELS[cond],
        )
    axes[1].axvspan(6.6, 8.3, color="#FFEBEE", alpha=0.65, label="Unused Ceiling (4.5-5.0: 0% LLM)")
    axes[1].set_xticks(gx)
    axes[1].set_xticklabels(grid, fontsize=8.8)
    axes[1].set_xlabel("Assigned Score Band (0.5 Increments)")
    axes[1].set_ylabel("Share of All Criterion Scores (%)")
    axes[1].set_title("B. Score Distribution Shift & 4.0 Ceiling Compression")
    axes[1].legend(fontsize=7.8, loc="upper right")

    _finalize(fig, out_path, show)


# --- Figure 6: PII Placeholder Penalty, Length Bias & Quote Faithfulness ---


def plot_bias_and_quotes(summary: dict, out_path: Path | None = None, show: bool = False) -> None:
    pii = summary["diagnostics"]["pii_penalty"]
    length = summary["diagnostics"]["length_bias"]
    quotes = summary["diagnostics"]["quote_faithfulness"]

    fig, axes = plt.subplots(1, 2, figsize=(14.0, 4.7))

    # Panel A: PII placeholder penalty on Conventions vs Vocabulary across all 3 conditions
    groups = [
        ("Full\nConv", "full", "conventions"),
        ("Names\nConv", "names_only", "conventions"),
        ("Shuf\nConv", "shuffled", "conventions"),
        ("Full\nVocab", "full", "vocabulary"),
        ("Names\nVocab", "names_only", "vocabulary"),
    ]
    px = np.arange(len(groups))
    w = 0.34
    clean_vals = [pii[c][tr]["clean_mean_bias"] for _, c, tr in groups]
    pii_vals = [pii[c][tr]["pii_mean_bias"] for _, c, tr in groups]
    p_vals = [pii[c][tr]["mannwhitney_p"] for _, c, tr in groups]

    axes[0].bar(px - w / 2, clean_vals, width=w, color="#90A4AE", label=f"Clean Essays (n={pii['n_clean']})")
    axes[0].bar(px + w / 2, pii_vals, width=w, color="#E53935", label=f"With PII Tags (n={pii['n_with_pii']})")
    for i, (pv, yv) in enumerate(zip(p_vals, pii_vals)):
        star = "*" if pv < 0.05 else "ns"
        axes[0].text(i, min(clean_vals[i], yv) - 0.055, f"p={pv:.3f}\n({star})", ha="center", va="top", fontsize=7.6)

    axes[0].axhline(0, color="#263238", lw=0.8)
    axes[0].set_xticks(px)
    axes[0].set_xticklabels([lbl for lbl, _, _ in groups], fontsize=8.6)
    axes[0].set_ylim(-1.35, 0.16)
    axes[0].set_ylabel("Mean Signed Bias (LLM - Human)")
    axes[0].set_title("A. PII Redaction Tag Penalty (Conventions vs. Vocabulary)")
    axes[0].legend(fontsize=8.0, loc="lower right")
    len_note = f"Length Bias (Full Macro): Spearman rho = {length['full']['macro']['spearman_r']:+.3f} (p = {length['full']['macro']['p_value']:.2f}, none)"
    axes[0].text(
        0.5, 0.97, len_note, transform=axes[0].transAxes, ha="center", va="top",
        fontsize=7.8, bbox={"boxstyle": "round,pad=0.3", "fc": "#E8F5E9", "ec": "#43A047"},
    )

    # Panel B: Per-criterion Exact Verbatim Quote Faithfulness %
    qx = np.arange(len(CRITERIA))
    qw = 0.25
    for idx, cond in enumerate(CONDITIONS):
        ex_vals = [quotes[cond]["per_criterion"][c]["exact_pct"] for c in CRITERIA]
        axes[1].bar(
            qx + (idx - 1) * qw, ex_vals, width=qw, color=COND_COLORS[cond],
            label=f"{COND_LABELS[cond]} ({quotes[cond]['exact_pct']:.1f}%)",
        )
    axes[1].set_xticks(qx)
    axes[1].set_xticklabels([c.capitalize() for c in CRITERIA], rotation=18, ha="right", fontsize=8.8)
    axes[1].set_ylim(75, 105)
    axes[1].set_ylabel("Exact Verbatim Substring Match (%)")
    axes[1].set_title("B. Verbatim Quote Faithfulness by Criterion (N=200)")
    axes[1].legend(fontsize=8.0, loc="upper right")

    _finalize(fig, out_path, show)


def generate_all_figures(summary_path: Path = SUMMARY_PATH, out_dir: Path = FIGURES_DIR) -> list[Path]:
    """Generate all 6 RQ #1 results figures from `metrics_summary.json`."""
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    specs = [
        ("fig1_main_comparison.png", plot_main_comparison),
        ("fig2_h2_h3_mechanisms.png", plot_h2_and_h3),
        ("fig3_halo_mtmm.png", plot_halo_and_mtmm),
        ("fig4_error_diagnostics.png", plot_error_diagnostics),
        ("fig5_stability_and_calibration.png", plot_stability_and_distribution),
        ("fig6_bias_audits_and_quotes.png", plot_bias_and_quotes),
    ]
    paths = []
    for fname, fn in specs:
        p = out_dir / fname
        fn(summary, out_path=p, show=False)
        paths.append(p)
    print(f"Saved {len(paths)} figures -> {out_dir.relative_to(ROOT)}/")
    return paths


if __name__ == "__main__":
    generate_all_figures()
