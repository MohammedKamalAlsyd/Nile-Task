"""Recharts-inspired publication figures for ELLIPSE RQ #1 results.

Reads `results/metrics_summary.json` and writes 6 clean PNGs to `results/figures/`.
Matches the crisp Recharts aesthetic: white canvas, despined axes, dashed
CartesianGrid (3, 3), rounded outer bar corners, indigo/slate/amber/emerald
palette, and minimal tooltip-style callouts.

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

from matplotlib.axes import Axes
from matplotlib.container import BarContainer
from matplotlib.figure import Figure
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path as MplPath
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

from model.schemas import CONDITIONS, CRITERIA

ROOT = Path(__file__).resolve().parent.parent
SUMMARY_PATH = ROOT / "results" / "metrics_summary.json"
FIGURES_DIR = ROOT / "results" / "figures"

# --- Recharts-Inspired Light Theme ---
plt.rcParams.update(
    {
        "figure.dpi": 140,
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"],
        "text.color": "#1F2937",
        "axes.labelcolor": "#4B5563",
        "xtick.color": "#6B7280",
        "ytick.color": "#6B7280",
    }
)

COND_LABELS = {"full": "Full Rubric", "names_only": "Names-Only", "shuffled": "Shuffled Rubric"}
# Signature Recharts palette: Indigo (#7570E6 ~ #8884d8), Cool Slate (#94A3B8), Warm Amber (#F5A623)
COND_COLORS = {"full": "#7570E6", "names_only": "#94A3B8", "shuffled": "#F5A623"}
RECHARTS_TEAL = "#2BB694"    # Recharts #00C49F / #82CA9D mint-emerald
RECHARTS_CORAL = "#EF6C6C"   # Soft alert coral-red
RECHARTS_SLATE = "#64748B"   # Muted dark slate
GRID_COLOR = "#E5E7EB"
SPINE_COLOR = "#D1D5DB"

RUBRIC_WORDS = {
    "cohesion": 121,
    "syntax": 99,
    "vocabulary": 122,
    "phraseology": 104,
    "grammar": 34,
    "conventions": 73,
}


def _style_recharts_ax(ax: Axes, grid_axis: str = "y") -> None:
    """Apply clean Recharts axes styling: despine top/right, dashed CartesianGrid, zero ticks."""
    ax.set_facecolor("#FFFFFF")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(SPINE_COLOR)
        ax.spines[side].set_linewidth(0.9)
    ax.grid(False)
    if grid_axis in ("x", "y", "both"):
        ax.grid(True, axis=grid_axis, linestyle=(0, (3, 3)), color=GRID_COLOR, linewidth=0.95)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=6, colors="#6B7280", labelsize=9.0)


def _round_bars(ax: Axes, container: BarContainer, horizontal: bool = False) -> None:
    """Replace flat-top bar rectangles with Recharts-style outer-rounded corner patches."""
    xlim = ax.get_xlim()
    ylim = ax.get_ylim()
    x_span = max(abs(xlim[1] - xlim[0]), 1e-6)
    y_span = max(abs(ylim[1] - ylim[0]), 1e-6)

    lbl = container.get_label()
    container.set_label("_nolegend_")
    labeled = False

    for bar in container.patches:
        x0, y0 = bar.get_x(), bar.get_y()
        w, h = bar.get_width(), bar.get_height()
        fc = bar.get_facecolor()
        zorder = bar.get_zorder()
        bar.set_visible(False)

        if not horizontal:
            if abs(h) < 1e-9:
                continue
            rx = min(abs(w) * 0.24, x_span * 0.012)
            ry = min(abs(h) * 0.35, y_span * 0.022)
            if h >= 0:
                y_top = y0 + h
                verts = [
                    (x0, y0),
                    (x0, y_top - ry),
                    (x0, y_top),
                    (x0 + rx, y_top),
                    (x0 + w - rx, y_top),
                    (x0 + w, y_top),
                    (x0 + w, y_top - ry),
                    (x0 + w, y0),
                    (x0, y0),
                ]
            else:
                y_bot = y0 + h
                verts = [
                    (x0, y0),
                    (x0, y_bot + ry),
                    (x0, y_bot),
                    (x0 + rx, y_bot),
                    (x0 + w - rx, y_bot),
                    (x0 + w, y_bot),
                    (x0 + w, y_bot + ry),
                    (x0 + w, y0),
                    (x0, y0),
                ]
        else:
            if abs(w) < 1e-9:
                continue
            rx = min(abs(w) * 0.35, x_span * 0.022)
            ry = min(abs(h) * 0.28, y_span * 0.028)
            if w >= 0:
                x_end = x0 + w
                verts = [
                    (x0, y0),
                    (x_end - rx, y0),
                    (x_end, y0),
                    (x_end, y0 + ry),
                    (x_end, y0 + h - ry),
                    (x_end, y0 + h),
                    (x_end - rx, y0 + h),
                    (x0, y0 + h),
                    (x0, y0),
                ]
            else:
                x_end = x0 + w
                verts = [
                    (x0, y0),
                    (x_end + rx, y0),
                    (x_end, y0),
                    (x_end, y0 + ry),
                    (x_end, y0 + h - ry),
                    (x_end, y0 + h),
                    (x_end + rx, y0 + h),
                    (x0, y0 + h),
                    (x0, y0),
                ]

        codes = [
            MplPath.MOVETO,
            MplPath.LINETO,
            MplPath.CURVE3,
            MplPath.CURVE3,
            MplPath.LINETO,
            MplPath.CURVE3,
            MplPath.CURVE3,
            MplPath.LINETO,
            MplPath.CLOSEPOLY,
        ]
        patch_lbl = lbl if (not labeled and lbl and not lbl.startswith("_")) else "_nolegend_"
        labeled = labeled or (patch_lbl != "_nolegend_")
        patch = PathPatch(MplPath(verts, codes), facecolor=fc, edgecolor="none", zorder=zorder, label=patch_lbl)
        ax.add_patch(patch)


style_recharts_ax = _style_recharts_ax
round_bars = _round_bars


def _tooltip_box(ax: Axes, text: str, x: float = 0.5, y: float = 0.97, accent: str = "#E5E7EB") -> None:
    """Clean white Recharts tooltip-style floating annotation card."""
    ax.text(
        x,
        y,
        text,
        transform=ax.transAxes,
        ha="center",
        va="top",
        fontsize=8.2,
        color="#374151",
        bbox={"boxstyle": "round,pad=0.45", "fc": "#FFFFFF", "ec": accent, "lw": 1.1},
    )


def _finalize(fig: Figure, out_path: Path | None = None, show: bool = False) -> None:
    """Tighten layout, optionally save PNG to disk, and display once or close cleanly."""
    fig.tight_layout(pad=1.5)
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out_path, dpi=220, bbox_inches="tight", facecolor="#FFFFFF")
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

    axes[0].set_ylim(0, 0.66)
    axes[0].set_xlim(-0.55, len(keys) - 0.45)
    _style_recharts_ax(axes[0], grid_axis="y")

    for idx, cond in enumerate(CONDITIONS):
        vals = np.array([conds[cond][k]["qwk"] for k in keys])
        lo = vals - np.array([conds[cond][k]["qwk_ci95"][0] for k in keys])
        hi = np.array([conds[cond][k]["qwk_ci95"][1] for k in keys]) - vals
        bars = axes[0].bar(
            x + (idx - 1) * w,
            vals,
            width=w * 0.90,
            color=COND_COLORS[cond],
            label=COND_LABELS[cond],
            zorder=3,
        )
        _round_bars(axes[0], bars)
        axes[0].errorbar(
            x + (idx - 1) * w,
            vals,
            yerr=[np.maximum(0, lo), np.maximum(0, hi)],
            fmt="none",
            ecolor="#475569",
            elinewidth=1.0,
            capsize=2.5,
            zorder=4,
        )

    if base:
        axes[0].axhline(
            base["macro"]["tfidf_qwk"], color=RECHARTS_SLATE, ls=(0, (2, 2)), lw=1.4, zorder=2,
            label=f"TF-IDF Floor ({base['macro']['tfidf_qwk']:.3f})",
        )
        axes[0].axhline(
            base["macro"]["human_subset_qwk"], color=RECHARTS_TEAL, ls=(0, (5, 3)), lw=1.6, zorder=2,
            label=f"Human Ceiling ({base['macro']['human_subset_qwk']:.3f})",
        )

    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, rotation=16, ha="right", fontsize=9.0)
    axes[0].set_ylabel("Quadratic Weighted Kappa (QWK)", fontsize=9.5)
    axes[0].set_title("A. Per-Criterion & Macro QWK (95% Paired Bootstrap CI)", fontsize=11.0, fontweight="semibold", pad=12)
    axes[0].legend(fontsize=8.3, ncol=2, loc="upper right", frameon=False)

    # Panel B: Raw QWK vs. Bias-Free Pearson r vs. Exploratory Mean-Aligned QWK
    metrics_keys = [
        ("qwk", "Raw QWK\n(Confirmatory)"),
        ("pearson_r", "Pearson r\n(Bias-Free Rank)"),
        ("calibrated_qwk_exploratory", "Mean-Aligned QWK*\n(Exploratory)"),
    ]
    mx = np.arange(len(metrics_keys))
    axes[1].set_ylim(0, 0.82)
    axes[1].set_xlim(-0.55, len(metrics_keys) - 0.45)
    _style_recharts_ax(axes[1], grid_axis="y")

    for idx, cond in enumerate(CONDITIONS):
        vals = [conds[cond]["macro"][mk] for mk, _ in metrics_keys]
        bars = axes[1].bar(
            mx + (idx - 1) * w,
            vals,
            width=w * 0.90,
            color=COND_COLORS[cond],
            label=COND_LABELS[cond],
            zorder=3,
        )
        _round_bars(axes[1], bars)
        for bar, v in zip(bars, vals):
            axes[1].text(
                bar.get_x() + bar.get_width() / 2,
                v + 0.015,
                f"{v:.3f}",
                ha="center",
                fontsize=8.0,
                color="#374151",
            )

    axes[1].set_xticks(mx)
    axes[1].set_xticklabels([lbl for _, lbl in metrics_keys], fontsize=9.0)
    axes[1].set_ylabel("Macro Metric Value", fontsize=9.5)
    axes[1].set_title("B. Harshness-Bias Confound: Raw QWK vs. Ranking & Alignment", fontsize=11.0, fontweight="semibold", pad=12)
    bias_note = "Signed Bias (pred − human):  " + "  ·  ".join(
        f"{COND_LABELS[c].split()[0]} {conds[c]['macro']['bias']:+.2f}" for c in CONDITIONS
    )
    _tooltip_box(axes[1], bias_note, accent="#CBD5E1")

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
    colors = [RECHARTS_CORAL if c == "grammar" else (RECHARTS_TEAL if c == "conventions" else COND_COLORS["full"]) for c in order]

    axes[0].set_xlim(0, max(deltas + hi) + 0.025)
    axes[0].set_ylim(-0.6, len(order) - 0.4)
    _style_recharts_ax(axes[0], grid_axis="x")
    bars0 = axes[0].barh(y, deltas, color=colors, height=0.56, zorder=3)
    _round_bars(axes[0], bars0, horizontal=True)
    axes[0].errorbar(
        deltas, y, xerr=[np.maximum(0, lo), np.maximum(0, hi)],
        fmt="none", ecolor="#475569", elinewidth=1.1, capsize=3, zorder=4,
    )
    axes[0].axvline(0, color="#9CA3AF", lw=1.0, zorder=2)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([f"{c.capitalize()} ({RUBRIC_WORDS[c]}w)" for c in order], fontsize=9.2)
    axes[0].set_xlabel(r"$\Delta$QWK (Full Rubric $-$ Names-Only) with 95% CI", fontsize=9.5)
    axes[0].set_title(
        f"A. H2 Rubric-Detail Gain (Detailed={h2['detailed_mean_delta_qwk']:+.3f} vs. Grammar={h2['grammar_delta_qwk']:+.3f})",
        fontsize=10.8,
        fontweight="semibold",
        pad=12,
    )

    # Panel B: H3 Shuffled correlation shift toward source s(c) vs. own label c
    y3 = np.arange(len(CRITERIA))
    own_d = [h3["per_criterion"][c]["delta_own_r"] for c in CRITERIA]
    src_d = [h3["per_criterion"][c]["delta_src_r"] for c in CRITERIA]
    h_bar = 0.34

    lo_x = min(min(own_d), min(src_d)) - 0.012
    hi_x = max(max(own_d), max(src_d)) + 0.014
    axes[1].set_xlim(lo_x, hi_x)
    axes[1].set_ylim(-0.6, len(CRITERIA) - 0.4)
    _style_recharts_ax(axes[1], grid_axis="x")

    b_own = axes[1].barh(y3 + h_bar / 2, own_d, height=h_bar * 0.90, color=COND_COLORS["names_only"], label=r"$\Delta r$ with Own Label $c$", zorder=3)
    b_src = axes[1].barh(y3 - h_bar / 2, src_d, height=h_bar * 0.90, color=COND_COLORS["shuffled"], label=r"$\Delta r$ with Shuffled Source $s(c)$", zorder=3)
    _round_bars(axes[1], b_own, horizontal=True)
    _round_bars(axes[1], b_src, horizontal=True)
    axes[1].axvline(0, color="#9CA3AF", lw=1.0, zorder=2)
    axes[1].set_yticks(y3)
    axes[1].set_yticklabels(
        [f"{c.capitalize()} ← {h3['per_criterion'][c]['source_criterion'][:4]}" for c in CRITERIA], fontsize=9.0
    )
    axes[1].set_xlabel(r"Correlation Shift $\Delta r$ (Shuffled $-$ Full)", fontsize=9.5)
    axes[1].set_title(
        f"B. H3 Shuffled Mechanism (Macro $\\Delta r_{{src}}$={h3['macro_delta_src_r']:+.3f}, $\\Delta r_{{own}}$={h3['macro_delta_own_r']:+.3f})",
        fontsize=10.8,
        fontweight="semibold",
        pad=12,
    )
    axes[1].legend(fontsize=8.4, loc="lower right", frameon=False)

    _finalize(fig, out_path, show)


# --- Figure 3: Halo Effect (Human vs. LLM) & MTMM Discriminant Matrix ---


def plot_halo_and_mtmm(summary: dict, out_path: Path | None = None, show: bool = False) -> None:
    halo = summary["diagnostics"]["halo"]
    mtmm_full = summary["diagnostics"]["mtmm"]["full"]
    short = [c[:4].capitalize() for c in CRITERIA]

    fig, axes = plt.subplots(1, 3, figsize=(15.4, 4.55))

    hm_kw = {"annot": True, "fmt": ".2f", "square": True, "linewidths": 1.6, "linecolor": "#FFFFFF", "annot_kws": {"size": 8.6}}

    sns.heatmap(
        np.array(halo["human"]["corr_matrix"]),
        cmap="PuBu", vmin=0.45, vmax=1.0,
        xticklabels=short, yticklabels=short, cbar=False, ax=axes[0], **hm_kw,
    )
    axes[0].set_title(f"A. Human 6×6 Halo\n(mean off-diag r = {halo['human']['mean_off_diag_r']:.2f})", fontsize=10.8, fontweight="semibold", pad=10)
    axes[0].tick_params(length=0, labelsize=9.0)

    sns.heatmap(
        np.array(halo["full"]["corr_matrix"]),
        cmap="PuBu", vmin=0.45, vmax=1.0,
        xticklabels=short, yticklabels=short, cbar=False, ax=axes[1], **hm_kw,
    )
    axes[1].set_title(f"B. LLM Full Rubric 6×6 Halo\n(mean off-diag r = {halo['full']['mean_off_diag_r']:.2f})", fontsize=10.8, fontweight="semibold", pad=10)
    axes[1].tick_params(length=0, labelsize=9.0)

    sns.heatmap(
        np.array(mtmm_full["matrix"]),
        cmap="YlOrRd", vmin=0.40, vmax=0.75,
        xticklabels=short, yticklabels=short, cbar_kws={"shrink": 0.85, "pad": 0.03}, ax=axes[2], **hm_kw,
    )
    for i in range(len(CRITERIA)):
        axes[2].add_patch(Rectangle((i + 0.03, i + 0.03), 0.94, 0.94, fill=False, edgecolor="#047857", lw=2.2))
    axes[2].set_xlabel("Human Criterion", fontsize=9.4)
    axes[2].set_ylabel("LLM (Full) Criterion", fontsize=9.4)
    axes[2].set_title(f"C. MTMM Matrix (Full vs. Human)\n(Diagonal Dominant: {mtmm_full['n_pass_point']}/6)", fontsize=10.8, fontweight="semibold", pad=10)
    axes[2].tick_params(length=0, labelsize=9.0)

    _finalize(fig, out_path, show)


# --- Figure 4: Score-Band Breakdown & Human-Disagreement / Harshness Attribution ---


def plot_error_diagnostics(summary: dict, out_path: Path | None = None, show: bool = False) -> None:
    bands = summary["diagnostics"]["score_bands"]
    var_full = summary["diagnostics"]["human_variation"]["full"]
    harsh_full = summary["diagnostics"]["rater_harshness"]["full"]

    fig, axes = plt.subplots(1, 2, figsize=(13.6, 4.65))

    # Panel A: MAE by score band across all 3 conditions (with signed bias labels)
    b_names = ["Low", "Mid", "High"]
    bx = np.arange(len(b_names))
    w = 0.25
    ymax0 = max(bands["names_only"]["High"]["mae"], bands["full"]["High"]["mae"]) + 0.26
    axes[0].set_ylim(0, ymax0)
    axes[0].set_xlim(-0.55, len(b_names) - 0.45)
    _style_recharts_ax(axes[0], grid_axis="y")

    for idx, cond in enumerate(CONDITIONS):
        maes = [bands[cond][b]["mae"] for b in b_names]
        biases = [bands[cond][b]["bias"] for b in b_names]
        bars = axes[0].bar(bx + (idx - 1) * w, maes, width=w * 0.90, color=COND_COLORS[cond], label=COND_LABELS[cond], zorder=3)
        _round_bars(axes[0], bars)
        for bar, bi in zip(bars, biases):
            axes[0].text(
                bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.025,
                f"{bi:+.2f}", ha="center", fontsize=7.9, color="#374151",
            )
    axes[0].set_xticks(bx)
    axes[0].set_xticklabels([f"{b}\n(n={bands['full'][b]['n']})" for b in b_names], fontsize=9.2)
    axes[0].set_ylabel("Mean Absolute Error (MAE)", fontsize=9.5)
    axes[0].set_title("A. Error & Signed Bias (bar labels) by Human Score Band", fontsize=11.0, fontweight="semibold", pad=12)
    axes[0].legend(fontsize=8.4, loc="upper left", frameon=False)

    # Panel B: 4-Tier Human Disagreement vs. LLM (Full) MAE + Rater-Harshness annotation
    tier_keys = ["0_Exact_Agree", "1_Low_Var", "2_Mod_Var", "3_High_Var"]
    tier_lbls = ["Exact\n(diff=0)", "Low Var\n(1–2)", "Mod Var\n(3–4)", "High Var\n(≥5)"]
    t_vals = [var_full["tiers"][t]["mean_mae"] or 0.0 for t in tier_keys]
    t_ns = [var_full["tiers"][t]["n"] for t in tier_keys]
    axes[1].set_ylim(0, max(t_vals) + 0.30)
    axes[1].set_xlim(-0.55, len(tier_keys) - 0.45)
    _style_recharts_ax(axes[1], grid_axis="y")

    tier_colors = [RECHARTS_CORAL, "#6366F1", "#7570E6", "#8B87EC"]
    bars = axes[1].bar(range(len(tier_keys)), t_vals, color=tier_colors, width=0.52, zorder=3)
    _round_bars(axes[1], bars)
    for bar, v, n in zip(bars, t_vals, t_ns):
        axes[1].text(bar.get_x() + bar.get_width() / 2, v + 0.018, f"{v:.3f}\n(n={n})", ha="center", fontsize=8.3, color="#374151")
    axes[1].set_xticks(range(len(tier_keys)))
    axes[1].set_xticklabels(tier_lbls, fontsize=9.0)
    axes[1].set_ylabel("LLM Full Rubric MAE", fontsize=9.5)
    axes[1].set_title("B. LLM Error Across Human Disagreement Tiers", fontsize=11.0, fontweight="semibold", pad=12)
    note = (
        f"Out-of-sample Rater Harshness vs. Residual:  "
        f"Spearman ρ = {harsh_full['spearman_r_harshness_vs_residual']:+.3f} (p = {harsh_full['p_value']:.3g})\n"
        f"Pooled Exact vs. Disagree MAE: {var_full['pooled_exact_agree_mae']:.3f} vs. {var_full['pooled_disagree_mae']:.3f} "
        f"(p = {var_full['mannwhitney_u_p']:.3g})"
    )
    _tooltip_box(axes[1], note, x=0.52, y=0.97, accent="#CBD5E1")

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
    axes[0].set_ylim(0.65, 1.03)
    axes[0].set_xlim(-0.55, len(keys) - 0.45)
    _style_recharts_ax(axes[0], grid_axis="y")

    for idx, cond in enumerate(CONDITIONS):
        iccs = [stab[cond][k]["icc_2_1"] for k in keys]
        bars = axes[0].bar(x + (idx - 1) * w, iccs, width=w * 0.90, color=COND_COLORS[cond], label=COND_LABELS[cond], zorder=3)
        _round_bars(axes[0], bars)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, rotation=16, ha="right", fontsize=9.0)
    axes[0].set_ylabel("ICC(2,1) Across k=3 Runs (temp=0.2)", fontsize=9.5)
    axes[0].set_title("A. Run-to-Run Consistency (n=50 Stratified Essays)", fontsize=11.0, fontweight="semibold", pad=12)
    axes[0].legend(fontsize=8.4, ncol=3, loc="upper center", frameon=False)

    # Panel B: Recharts-style Area + Line Chart with white-ringed markers
    grid = [f"{1.0 + 0.5 * i:.1f}" for i in range(9)]
    gx = np.arange(len(grid))
    _style_recharts_ax(axes[1], grid_axis="y")

    h_vals = [dist["human"][g] for g in grid]
    axes[1].fill_between(gx, h_vals, color=RECHARTS_TEAL, alpha=0.10, zorder=2)
    axes[1].plot(
        gx, h_vals, marker="o", ms=6.2, mfc="#FFFFFF", mew=2.0, lw=2.3,
        color=RECHARTS_TEAL, label="Human Targets (ELLIPSE)", zorder=4,
    )
    for cond in CONDITIONS:
        c_vals = [dist[cond][g] for g in grid]
        if cond == "full":
            axes[1].fill_between(gx, c_vals, color=COND_COLORS[cond], alpha=0.08, zorder=2)
        axes[1].plot(
            gx, c_vals, marker="o", ms=5.5, mfc="#FFFFFF", mew=1.8, lw=2.0,
            ls="-" if cond == "full" else (0, (4, 3)),
            color=COND_COLORS[cond], label=COND_LABELS[cond], zorder=4,
        )
    axes[1].axvspan(6.6, 8.3, color="#FEE2E2", alpha=0.55, zorder=1, label="Unused Ceiling (4.5–5.0: 0% LLM)")
    axes[1].set_xticks(gx)
    axes[1].set_xticklabels(grid, fontsize=9.0)
    axes[1].set_xlabel("Assigned Score Band (0.5 Increments)", fontsize=9.5)
    axes[1].set_ylabel("Share of All Criterion Scores (%)", fontsize=9.5)
    axes[1].set_title("B. Score Distribution Shift & 4.0 Ceiling Compression", fontsize=11.0, fontweight="semibold", pad=12)
    axes[1].legend(fontsize=8.0, loc="upper right", frameon=False)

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

    axes[0].set_ylim(-1.38, 0.20)
    axes[0].set_xlim(-0.6, len(groups) - 0.4)
    _style_recharts_ax(axes[0], grid_axis="y")

    b_clean = axes[0].bar(px - w / 2, clean_vals, width=w * 0.90, color=COND_COLORS["names_only"], label=f"Clean Essays (n={pii['n_clean']})", zorder=3)
    b_pii = axes[0].bar(px + w / 2, pii_vals, width=w * 0.90, color=RECHARTS_CORAL, label=f"With PII Tags (n={pii['n_with_pii']})", zorder=3)
    _round_bars(axes[0], b_clean)
    _round_bars(axes[0], b_pii)

    for i, (pv, yv) in enumerate(zip(p_vals, pii_vals)):
        star = "*" if pv < 0.05 else "ns"
        axes[0].text(i, min(clean_vals[i], yv) - 0.055, f"p={pv:.3f}\n({star})", ha="center", va="top", fontsize=7.8, color="#374151")

    axes[0].axhline(0, color="#9CA3AF", lw=0.9, zorder=2)
    axes[0].set_xticks(px)
    axes[0].set_xticklabels([lbl for lbl, _, _ in groups], fontsize=8.8)
    axes[0].set_ylabel("Mean Signed Bias (LLM − Human)", fontsize=9.5)
    axes[0].set_title("A. PII Redaction Tag Penalty (Conventions vs. Vocabulary)", fontsize=11.0, fontweight="semibold", pad=12)
    axes[0].legend(fontsize=8.2, loc="lower right", frameon=False)
    len_note = f"Length Bias (Full Macro): Spearman ρ = {length['full']['macro']['spearman_r']:+.3f} (p = {length['full']['macro']['p_value']:.2f}, none)"
    _tooltip_box(axes[0], len_note, accent=RECHARTS_TEAL)

    # Panel B: Per-criterion Exact Verbatim Quote Faithfulness %
    qx = np.arange(len(CRITERIA))
    qw = 0.25
    axes[1].set_ylim(75, 105)
    axes[1].set_xlim(-0.55, len(CRITERIA) - 0.45)
    _style_recharts_ax(axes[1], grid_axis="y")

    for idx, cond in enumerate(CONDITIONS):
        ex_vals = [quotes[cond]["per_criterion"][c]["exact_pct"] for c in CRITERIA]
        bars = axes[1].bar(
            qx + (idx - 1) * qw, ex_vals, width=qw * 0.90, color=COND_COLORS[cond],
            label=f"{COND_LABELS[cond]} ({quotes[cond]['exact_pct']:.1f}%)", zorder=3,
        )
        _round_bars(axes[1], bars)
    axes[1].set_xticks(qx)
    axes[1].set_xticklabels([c.capitalize() for c in CRITERIA], rotation=16, ha="right", fontsize=9.0)
    axes[1].set_ylabel("Exact Verbatim Substring Match (%)", fontsize=9.5)
    axes[1].set_title("B. Verbatim Quote Faithfulness by Criterion (N=200)", fontsize=11.0, fontweight="semibold", pad=12)
    axes[1].legend(fontsize=8.2, loc="upper right", frameon=False)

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
