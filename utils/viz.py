"""Recharts-inspired visualization and BeautifulTable helpers for the ELLIPSE data audit."""

from __future__ import annotations

import html
from pathlib import Path
import textwrap
from typing import Any, Mapping, Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from beautifultable import BeautifulTable
from matplotlib.figure import Figure

from utils.results_viz import COND_COLORS, RECHARTS_CORAL, RECHARTS_TEAL, round_bars, style_recharts_ax

RECHARTS_INDIGO = COND_COLORS["full"]     # #7570E6
RECHARTS_SLATE = COND_COLORS["names_only"]  # #94A3B8
RECHARTS_AMBER = COND_COLORS["shuffled"]   # #F5A623
RECHARTS_PALETTE = ["#7570E6", "#2BB694", "#F5A623", "#EF6C6C", "#38BDF8", "#A78BFA"]


# =============================================================================
# 0. Table Formatting Helper (BeautifulTable)
# =============================================================================


def _fmt_cell(val: Any, precision: int, wrap_width: int) -> str:
    """Format numbers to fixed precision (no -0.000) and wrap long text on word boundaries."""
    if isinstance(val, (float, np.floating)):
        clean = 0.0 if abs(float(val)) < 0.5 * (10 ** -precision) else float(val)
        return f"{clean:.{precision}f}"
    if isinstance(val, (int, np.integer)):
        return str(int(val))
    text = str(val)
    return textwrap.fill(text, width=wrap_width) if len(text) > wrap_width else text


def show_table(
    data: pd.DataFrame | Sequence[Sequence[Any]],
    headers: Sequence[str] | None = None,
    title: str | None = None,
    precision: int = 3,
    wrap_width: int = 58,
) -> None:
    """Print a DataFrame or list of rows as a clean rounded BeautifulTable."""
    table = BeautifulTable(maxwidth=200)
    table.detect_numerics = False
    table.set_style(getattr(BeautifulTable, "STYLE_BOX_ROUNDED"))
    align_right = getattr(BeautifulTable, "ALIGN_RIGHT")
    align_left = getattr(BeautifulTable, "ALIGN_LEFT")

    if isinstance(data, pd.DataFrame):
        df = data.reset_index() if data.index.name is not None else data.copy()
        cols = list(df.columns)
        table.columns.header = [str(c) for c in cols]
        for row in df.itertuples(index=False, name=None):
            table.rows.append([_fmt_cell(v, precision, wrap_width) for v in row])
        for i, col in enumerate(cols):
            if pd.api.types.is_numeric_dtype(df[col]):
                table.columns.alignment[i] = align_right
            else:
                table.columns.alignment[i] = align_left
    else:
        if headers is not None:
            table.columns.header = [str(h) for h in headers]
        for row in data:
            table.rows.append([_fmt_cell(v, precision, wrap_width) for v in row])
        if data:
            for i, sample_val in enumerate(data[0]):
                is_num = isinstance(sample_val, (int, float, np.number))
                table.columns.alignment[i] = align_right if is_num else align_left

    if title:
        print(f"\n{title}")
    print(table)


_HIGHLIGHT_STYLES: dict[str, tuple[str, str, str]] = {
    # theme: (bg_color, text_color, accent_border)
    "indigo": ("#EEF2FF", "#4338CA", "#7570E6"),
    "amber": ("#FEF3C7", "#B45309", "#F5A623"),
    "coral": ("#FEE2E2", "#B91C1C", "#EF6C6C"),
    "teal": ("#D1FAE5", "#047857", "#2BB694"),
    "slate": ("#F8FAFC", "#475569", "#94A3B8"),
}


def show_annotated_table(
    data: pd.DataFrame | Sequence[Sequence[Any]],
    headers: Sequence[str] | None = None,
    title: str | None = None,
    highlights: Mapping[tuple[str, str], str] | None = None,
    footer_spans: Sequence[tuple[int, str, str]] | None = None,
    col_labels: Mapping[str, str] | None = None,
    precision: int = 3,
) -> None:
    """Render a Recharts-styled HTML table in Jupyter with cell highlights and merged footer notes.

    Args:
        data: DataFrame (index shown as first column if named) or sequence of row sequences.
        headers: Column names when ``data`` is a sequence of rows.
        title: Optional bold heading above the table.
        highlights: Optional mapping {(row_key, col_name): theme} where theme is one of
            'indigo', 'amber', 'coral', 'teal', 'slate'.
        footer_spans: Optional list of (colspan, text, theme) tuples rendered as a merged bottom row.
        col_labels: Optional display-header overrides {col_name: display_text} (e.g. adding ↑ / ↓).
        precision: Decimal places for floating-point cells.
    """
    from IPython.display import HTML, display

    if isinstance(data, pd.DataFrame):
        view = data.reset_index() if data.index.name is not None else data.copy()
        cols = [str(c) for c in view.columns]
        rows = [tuple(r) for r in view.itertuples(index=False, name=None)]
        is_num_col = [bool(pd.api.types.is_numeric_dtype(view.iloc[:, i])) for i in range(len(cols))]
    else:
        rows = [tuple(r) for r in data]
        cols = [str(h) for h in headers] if headers is not None else [f"Col {i}" for i in range(len(rows[0]) if rows else 0)]
        is_num_col = [
            bool(rows and isinstance(rows[0][i], (int, float, np.number)))
            for i in range(len(cols))
        ]

    hl = highlights or {}
    lbl_map = col_labels or {}

    parts: list[str] = [
        '<div style="background:#FFFFFF;color:#1F2937;padding:12px 14px;border:1px solid #E5E7EB;'
        'border-radius:10px;font-family:-apple-system,BlinkMacSystemFont,\'Segoe UI\',Roboto,sans-serif;'
        'font-size:12.5px;margin:6px 0;display:inline-block;max-width:100%;">'
    ]
    if title:
        parts.append(
            f'<div style="font-weight:600;font-size:13.5px;color:#111827;margin-bottom:8px;">'
            f"{html.escape(title)}</div>"
        )

    parts.append('<table style="border-collapse:collapse;width:100%;background:#FFFFFF;color:#1F2937;">')
    parts.append("<thead><tr>")
    for i, col in enumerate(cols):
        align = "right" if is_num_col[i] and i > 0 else "left"
        disp_col = lbl_map.get(col, col)
        parts.append(
            f'<th style="padding:7px 12px;text-align:{align};background:#F8FAFC;color:#374151;'
            f'font-weight:600;border-bottom:2px solid #E5E7EB;white-space:nowrap;">'
            f"{html.escape(disp_col)}</th>"
        )
    parts.append("</tr></thead><tbody>")

    for row_vals in rows:
        row_key = str(row_vals[0])
        parts.append("<tr>")
        for i, (col, val) in enumerate(zip(cols, row_vals)):
            is_num = isinstance(val, (int, float, np.number))
            align = "right" if is_num and i > 0 else "left"
            formatted = _fmt_cell(val, precision=precision, wrap_width=120)
            theme = hl.get((row_key, col))
            if theme and theme in _HIGHLIGHT_STYLES:
                bg, fg, _ = _HIGHLIGHT_STYLES[theme]
                style = (
                    f"padding:6px 12px;text-align:{align};border-bottom:1px solid #F1F5F9;"
                    f"background:{bg};color:{fg};font-weight:700;font-variant-numeric:tabular-nums;"
                )
            else:
                weight = "font-weight:600;" if i == 0 else ""
                style = (
                    f"padding:6px 12px;text-align:{align};border-bottom:1px solid #F1F5F9;"
                    f"{weight}color:#1F2937;font-variant-numeric:tabular-nums;"
                )
            parts.append(f'<td style="{style}">{html.escape(formatted)}</td>')
        parts.append("</tr>")

    if footer_spans:
        parts.append("<tr>")
        for span, note, theme in footer_spans:
            bg, fg, accent = _HIGHLIGHT_STYLES.get(theme, _HIGHLIGHT_STYLES["slate"])
            parts.append(
                f'<td colspan="{int(span)}" style="padding:8px 11px;text-align:left;vertical-align:top;'
                f"background:{bg};color:{fg};border-top:2.5px solid {accent};"
                f'border-right:1px solid #FFFFFF;font-size:11.5px;line-height:1.4;">'
                f"{html.escape(note)}</td>"
            )
        parts.append("</tr>")

    parts.append("</tbody></table></div>")
    display(HTML("".join(parts)))


def _finalize_figure(fig: Figure, save_path: str | Path | None = None) -> None:
    """Tighten layout, optionally save to disk, and display once in Jupyter."""
    fig.tight_layout(pad=1.4)
    if save_path is not None:
        out = Path(save_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="#FFFFFF")
    plt.show()


# =============================================================================
# 1. MFRM Filtering & Rater Severity Plots
# =============================================================================


def plot_mfrm_and_raters(
    sum_excl: pd.DataFrame,
    rater_stats: pd.DataFrame,
    save_path: str | Path | None = None,
) -> None:
    """Plot exclusion rate (with exact excluded counts) and rater harshness spread."""
    fig, axes = plt.subplots(1, 2, figsize=(13.8, 4.6))

    # --- Panel A: Exclusion rate + exact excluded counts (group >=10 cleanly into '10+') ---
    lo_df = sum_excl.loc[sum_excl.index < 10].copy()
    hi_df = sum_excl.loc[sum_excl.index >= 10]
    labels = [str(int(i)) for i in lo_df.index]
    rates = lo_df["excl_rate"].to_numpy(dtype=float).tolist()
    excl_counts = [int(round(n * r / 100.0)) for n, r in zip(lo_df["n"], lo_df["excl_rate"])]
    if len(hi_df) > 0:
        hi_n = int(hi_df["n"].sum())
        hi_excl = int(round((hi_df["n"] * hi_df["excl_rate"] / 100.0).sum()))
        labels.append("10+")
        rates.append(100.0 * hi_excl / hi_n if hi_n else 0.0)
        excl_counts.append(hi_excl)

    x = np.arange(len(labels))
    bar_colors = [RECHARTS_CORAL if r >= 99.5 else (RECHARTS_AMBER if i == 0 else RECHARTS_INDIGO) for i, r in enumerate(rates)]

    axes[0].set_ylim(0, 118)
    axes[0].set_xlim(-0.55, len(labels) - 0.45)
    style_recharts_ax(axes[0], grid_axis="y")
    bars = axes[0].bar(x, rates, color=bar_colors, width=0.64, zorder=3)
    round_bars(axes[0], bars)
    axes[0].axhline(100, color=RECHARTS_CORAL, ls=(0, (4, 3)), lw=1.2, alpha=0.75, zorder=2)

    for xi, rate, cnt in zip(x, rates, excl_counts):
        axes[0].text(
            xi,
            rate + 2.2,
            f"{rate:.0f}%\n({cnt})",
            ha="center",
            va="bottom",
            fontsize=7.6,
            color="#374151",
        )

    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, fontsize=8.8)
    axes[0].set_title("A. MFRM Exclusion Rate & Count vs. Total Disagreement", fontsize=10.8, fontweight="semibold", pad=12)
    axes[0].set_xlabel("Sum of |Rater_1 − Rater_2| Across All 7 Scores", fontsize=9.3)
    axes[0].set_ylabel("Excluded Share (%)  [bar label = excluded n]", fontsize=9.3)

    # --- Panel B: Rater harshness vs. exclusion rate across all 27 raters ---
    style_recharts_ax(axes[1], grid_axis="both")
    axes[1].scatter(
        rater_stats["mean_overall"],
        rater_stats["excluded_pct"],
        s=rater_stats["essays"] * 0.28,
        c=rater_stats["mean_overall"],
        cmap="coolwarm_r",
        edgecolors="#FFFFFF",
        linewidths=1.2,
        alpha=0.90,
        zorder=3,
    )
    highlight_offsets = {
        "rater_9": (0.045, 2.8, True, "left"),
        "rater_8": (-0.065, -2.1, False, "right"),
        "rater_11": (0.048, 2.2, False, "left"),
        "rater_27": (0.042, 0.6, False, "left"),
        "rater_5": (0.038, 1.2, False, "left"),
        "rater_6": (0.052, -2.0, False, "left"),
        "rater_19": (-0.005, 5.2, True, "center"),
    }
    mo_arr = rater_stats["mean_overall"].to_numpy(dtype=float)
    ep_arr = rater_stats["excluded_pct"].to_numpy(dtype=float)
    for name, mo, ep in zip(rater_stats.index, mo_arr, ep_arr):
        key = str(name)
        if key in highlight_offsets:
            dx, dy, show_val, align = highlight_offsets[key]
            lbl = f"{key} ({mo:.2f})" if show_val else key
            axes[1].annotate(
                lbl,
                xy=(float(mo), float(ep)),
                xytext=(float(mo) + dx, float(ep) + dy),
                ha=align,
                va="center",
                fontsize=8.3,
                fontweight="semibold" if show_val else "normal",
                color="#1F2937",
                arrowprops={"arrowstyle": "-", "color": "#94A3B8", "lw": 0.95, "shrinkA": 2, "shrinkB": 6},
            )
    axes[1].set_xlim(float(np.min(mo_arr)) - 0.06, float(np.max(mo_arr)) + 0.09)
    axes[1].set_ylim(20.5, 59.0)
    axes[1].set_title("B. Human Rater Harshness vs. Exclusion Rate (27 Raters)", fontsize=10.8, fontweight="semibold", pad=12)
    axes[1].set_xlabel("Mean Overall Score Assigned (Train + Excluded)", fontsize=9.3)
    axes[1].set_ylabel("Excluded Share Among Non-Test Pool (%)", fontsize=9.3)

    _finalize_figure(fig, save_path)


# =============================================================================
# 2. Score Distribution, Baselines & Grammar Paradox Plots
# =============================================================================


def plot_scores_and_grammar_paradox(
    train: pd.DataFrame,
    bench_df: pd.DataFrame,
    raw_stats: pd.DataFrame,
    traits: list[str],
    n_raw: int,
    save_path: str | Path | None = None,
) -> None:
    """Show train score clustering, MAE-vs-QWK floor/ceiling, and the Grammar Paradox."""
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 4.7))

    # --- Panel A: Recharts line + soft area score distribution ---
    melted = train[traits].melt(var_name="Criterion", value_name="Score")
    pct_grid = pd.crosstab(melted["Score"], melted["Criterion"], normalize="columns") * 100
    gx = np.arange(len(pct_grid.index))
    style_recharts_ax(axes[0], grid_axis="y")
    for idx, col in enumerate(traits):
        vals = pct_grid[col].to_numpy(dtype=float)
        c = RECHARTS_PALETTE[idx % len(RECHARTS_PALETTE)]
        axes[0].plot(gx, vals, marker="o", ms=4.8, mfc="#FFFFFF", mew=1.7, lw=1.9, color=c, label=col, zorder=3)
    axes[0].set_xticks(gx)
    axes[0].set_xticklabels([f"{float(v):.1f}" for v in pct_grid.index], fontsize=8.5)
    axes[0].set_title(f"A. Train Score Distribution (n = {len(train):,})", fontsize=10.6, fontweight="semibold", pad=12)
    axes[0].set_ylabel("Share of Essays (%)", fontsize=9.2)
    axes[0].set_xlabel("Score Band (0.5 Increments)", fontsize=9.2)
    axes[0].legend(fontsize=7.8, ncol=2, frameon=False, loc="upper right")

    # --- Panel B: Constant Mean (3.0) MAE ~= Human MAE while QWK separates chance from humans ---
    x = np.arange(len(traits))
    w = 0.26
    axes[1].set_ylim(0, 0.68)
    axes[1].set_xlim(-0.55, len(traits) - 0.45)
    style_recharts_ax(axes[1], grid_axis="y")
    b1 = axes[1].bar(x - w, bench_df["Const_Mean_MAE"], width=w * 0.90, label="Constant Mean (3.0) MAE", color=RECHARTS_SLATE, zorder=3)
    b2 = axes[1].bar(x, bench_df["Train_Human_MAE"], width=w * 0.90, label="Train Human MAE", color=RECHARTS_AMBER, zorder=3)
    b3 = axes[1].bar(x + w, bench_df["Train_Human_QWK"], width=w * 0.90, label="Train Human QWK (Mean=0)", color=RECHARTS_INDIGO, zorder=3)
    round_bars(axes[1], b1)
    round_bars(axes[1], b2)
    round_bars(axes[1], b3)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(traits, rotation=20, ha="right", fontsize=8.6)
    axes[1].set_title("B. Why QWK Must Be Primary (Mean ≈ Human MAE)", fontsize=10.6, fontweight="semibold", pad=12)
    axes[1].set_ylabel("Metric Value", fontsize=9.2)
    axes[1].legend(fontsize=7.8, loc="upper center", ncol=1, frameon=False)

    # --- Panel C: Grammar Kappa Variance Paradox (Raw Train + Excluded) ---
    style_recharts_ax(axes[2], grid_axis="both")
    sc = axes[2].scatter(
        raw_stats["Raw_MAE"],
        raw_stats["Raw_QWK"],
        s=(raw_stats["Raw_Std"] ** 2) * 320,
        c=raw_stats["Raw_Std"],
        cmap="viridis",
        edgecolors="#FFFFFF",
        linewidths=1.4,
        alpha=0.92,
        zorder=3,
    )
    offsets = {
        "Vocabulary": (0.014, 0.002, "left"),
        "Syntax": (-0.015, 0.008, "right"),
        "Conventions": (-0.014, 0.009, "right"),
        "Phraseology": (0.002, 0.017, "center"),
        "Cohesion": (-0.006, -0.017, "center"),
        "Grammar": (-0.006, 0.014, "center"),
    }
    raw_mae = raw_stats["Raw_MAE"].to_numpy(dtype=float)
    raw_qwk = raw_stats["Raw_QWK"].to_numpy(dtype=float)
    raw_std = raw_stats["Raw_Std"].to_numpy(dtype=float)
    for trait, mae_v, qwk_v, std_v in zip(raw_stats.index, raw_mae, raw_qwk, raw_std):
        dx, dy, align = offsets.get(str(trait), (0.006, 0.006, "left"))
        axes[2].annotate(
            f"{trait}\n(std={float(std_v):.2f})",
            xy=(float(mae_v), float(qwk_v)),
            xytext=(float(mae_v) + dx, float(qwk_v) + dy),
            ha=align,
            va="center",
            fontsize=8.1,
            fontweight="semibold" if str(trait) == "Grammar" else "normal",
            color="#1F2937",
            arrowprops={"arrowstyle": "-", "color": "#94A3B8", "lw": 0.95, "shrinkA": 2, "shrinkB": 8},
        )
    axes[2].set_title(f"C. Grammar Paradox (Raw n = {n_raw:,})", fontsize=10.6, fontweight="semibold", pad=12)
    axes[2].set_xlabel("Raw Human MAE (Higher = Worse)", fontsize=9.2)
    axes[2].set_ylabel("Raw Human QWK (Inflated by Std²)", fontsize=9.2)
    axes[2].set_xlim(float(np.min(raw_mae)) - 0.015, float(np.max(raw_mae)) + 0.025)
    axes[2].set_ylim(float(np.min(raw_qwk)) - 0.018, float(np.max(raw_qwk)) + 0.028)
    plt.colorbar(sc, ax=axes[2], fraction=0.046, pad=0.04, label="Raw Score Std")

    _finalize_figure(fig, save_path)


# =============================================================================
# 3. Halo Effect & Within-Essay Spread Plots
# =============================================================================


def plot_halo_and_spread(
    final: pd.DataFrame,
    traits: list[str],
    all_scores: list[str],
    save_path: str | Path | None = None,
) -> None:
    """Plot human inter-trait correlation heatmap and within-essay trait spread."""
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 4.6))

    # --- Panel A: Pearson correlation heatmap across Overall + 6 traits ---
    sns.heatmap(
        pd.DataFrame(final[all_scores]).corr(),
        annot=True,
        fmt=".2f",
        cmap="PuBu",
        vmin=0.55,
        vmax=1.0,
        square=True,
        linewidths=1.5,
        linecolor="#FFFFFF",
        annot_kws={"size": 8.6},
        cbar_kws={"shrink": 0.85},
        ax=axes[0],
    )
    axes[0].set_title(f"A. Train Inter-Trait Pearson r (n = {len(final):,})", fontsize=10.8, fontweight="semibold", pad=12)
    axes[0].tick_params(length=0, labelsize=8.8)

    # --- Panel B: Within-essay score spread (max - min) with % and counts ---
    spread = final[traits].max(axis=1) - final[traits].min(axis=1)
    spread_cnt = spread.value_counts().sort_index()
    spread_pct = spread_cnt / len(final) * 100.0
    sx = np.arange(len(spread_pct))

    axes[1].set_ylim(0, float(spread_pct.max()) + 10.0)
    axes[1].set_xlim(-0.55, len(spread_pct) - 0.45)
    style_recharts_ax(axes[1], grid_axis="y")
    bars = axes[1].bar(sx, spread_pct.to_numpy(dtype=float), color=RECHARTS_INDIGO, width=0.58, zorder=3)
    round_bars(axes[1], bars)
    for xi, pct, cnt in zip(sx, spread_pct.to_numpy(dtype=float), spread_cnt.to_numpy(dtype=int)):
        axes[1].text(xi, pct + 1.0, f"{pct:.1f}%\n({cnt})", ha="center", va="bottom", fontsize=8.2, color="#374151")
    axes[1].set_xticks(sx)
    axes[1].set_xticklabels([f"{float(v):.1f}" for v in spread_pct.index], fontsize=9.0)
    axes[1].set_title("B. Within-Essay Score Spread (max − min)", fontsize=10.8, fontweight="semibold", pad=12)
    axes[1].set_xlabel("Score Spread Across the 6 Criteria", fontsize=9.3)
    axes[1].set_ylabel("Share of Essays (%)  [label = count]", fontsize=9.3)

    _finalize_figure(fig, save_path)


# =============================================================================
# 4. Multi-Axis Class Imbalance & Length Bias Plots
# =============================================================================


def plot_imbalance_and_length(
    final: pd.DataFrame,
    traits: list[str],
    save_path: str | Path | None = None,
) -> None:
    """4-panel Recharts overview of length bias, prompt skew, grade dip, and demographic skew."""
    fig, axes = plt.subplots(2, 2, figsize=(13.8, 8.3))

    # --- Panel A: Weak word-count correlation across the 6 criteria ---
    wc_s = pd.Series(final["wc_actual"], dtype=float)
    wc_corrs = pd.Series({t: wc_s.corr(pd.Series(final[t], dtype=float)) for t in traits})
    ya = np.arange(len(wc_corrs))
    axes[0, 0].set_xlim(0, 0.34)
    axes[0, 0].set_ylim(-0.6, len(wc_corrs) - 0.4)
    style_recharts_ax(axes[0, 0], grid_axis="x")
    bars = axes[0, 0].barh(ya, wc_corrs.to_numpy(dtype=float), color=RECHARTS_TEAL, height=0.56, zorder=3)
    round_bars(axes[0, 0], bars, horizontal=True)
    for yi, val in zip(ya, wc_corrs.to_numpy(dtype=float)):
        axes[0, 0].text(val + 0.007, yi, f"{val:.3f}", va="center", fontsize=8.6, color="#374151")
    axes[0, 0].set_yticks(ya)
    axes[0, 0].set_yticklabels(list(wc_corrs.index), fontsize=9.0)
    axes[0, 0].set_title("A. Weak Word-Count Correlation with Human Scores", fontsize=10.6, fontweight="semibold", pad=10)
    axes[0, 0].set_xlabel("Pearson r (Word Count vs. Score)", fontsize=9.2)

    # --- Panel B: Prompt count imbalance (top 6 vs. bottom 6 of 44) with counts ---
    p_cnt = final["prompt"].value_counts()
    p_show = pd.concat([p_cnt.head(6), p_cnt.tail(6)])
    p_vals = p_show.to_numpy(dtype=int)[::-1]
    p_lbls = [str(s) for s in p_show.index[::-1]]
    yb = np.arange(len(p_vals))
    colors = [RECHARTS_CORAL] * 6 + [RECHARTS_INDIGO] * 6
    axes[0, 1].set_xlim(0, int(p_vals.max()) + 42)
    axes[0, 1].set_ylim(-0.6, len(p_vals) - 0.4)
    style_recharts_ax(axes[0, 1], grid_axis="x")
    pbars = axes[0, 1].barh(yb, p_vals, color=colors, height=0.62, zorder=3)
    round_bars(axes[0, 1], pbars, horizontal=True)
    for yi, val in zip(yb, p_vals):
        axes[0, 1].text(val + 5, yi, str(val), va="center", fontsize=8.0, color="#374151")
    axes[0, 1].set_yticks(yb)
    axes[0, 1].set_yticklabels(p_lbls, fontsize=8.0)
    axes[0, 1].set_title("B. 15.6× Prompt Skew in Train (Top 6 vs. Bottom 6)", fontsize=10.6, fontweight="semibold", pad=10)
    axes[0, 1].set_xlabel("Essay Count", fontsize=9.2)

    # --- Panel C: Grade 8 > Grade 12 Grammar dip & Grade 9 rarity ---
    g_stats = final.groupby("grade").agg(
        n=("Overall", "count"), Overall=("Overall", "mean"), Grammar=("Grammar", "mean")
    )
    gx = np.arange(len(g_stats))
    axes[1, 0].set_ylim(2.75, 3.34)
    axes[1, 0].set_xlim(-0.55, len(g_stats) - 0.45)
    style_recharts_ax(axes[1, 0], grid_axis="y")
    g1 = axes[1, 0].bar(gx - 0.18, g_stats["Overall"], width=0.33, label="Overall", color=RECHARTS_INDIGO, zorder=3)
    g2 = axes[1, 0].bar(gx + 0.18, g_stats["Grammar"], width=0.33, label="Grammar", color=RECHARTS_CORAL, zorder=3)
    round_bars(axes[1, 0], g1)
    round_bars(axes[1, 0], g2)
    for xi, ov, gr in zip(gx, g_stats["Overall"], g_stats["Grammar"]):
        axes[1, 0].text(xi - 0.18, float(ov) + 0.012, f"{float(ov):.2f}", ha="center", fontsize=7.6, color="#374151")
        axes[1, 0].text(xi + 0.18, float(gr) + 0.012, f"{float(gr):.2f}", ha="center", fontsize=7.6, color="#374151")
    axes[1, 0].set_xticks(gx)
    axes[1, 0].set_xticklabels([f"G{g}\n(n={int(n)})" for g, n in zip(g_stats.index, g_stats["n"])], fontsize=8.8)
    axes[1, 0].set_title("C. Grade 8 > Grade 12 Grammar Dip & Grade 9 Rarity", fontsize=10.6, fontweight="semibold", pad=10)
    axes[1, 0].set_ylabel("Mean Score", fontsize=9.2)
    axes[1, 0].legend(fontsize=8.4, frameon=False, loc="upper right")

    # --- Panel D: Demographic and grade sampling skew ---
    def _share_pct(mask: Any) -> float:
        return float(np.mean(np.asarray(mask, dtype=float))) * 100.0

    demo = pd.Series({
        "Hispanic/Latino": _share_pct(final["race_ethnicity"] == "Hispanic/Latino"),
        "Economically Disadv.": _share_pct(final["SES"] == "Economically disadvantaged"),
        "Grades 11–12": _share_pct(final["grade"].isin([11, 12])),
        "Male": _share_pct(final["gender"] == "Male"),
        "Asian/Pac. Islander": _share_pct(final["race_ethnicity"] == "Asian/Pacific Islander"),
        "Grade 9 Only": _share_pct(final["grade"] == 9),
    })
    yd = np.arange(len(demo))
    d_vals = demo.to_numpy(dtype=float)[::-1]
    d_lbls = list(demo.index[::-1])
    axes[1, 1].set_xlim(0, 88)
    axes[1, 1].set_ylim(-0.6, len(demo) - 0.4)
    style_recharts_ax(axes[1, 1], grid_axis="x")
    d_bars = axes[1, 1].barh(yd, d_vals, color=RECHARTS_SLATE, height=0.56, zorder=3)
    round_bars(axes[1, 1], d_bars, horizontal=True)
    for yi, val in zip(yd, d_vals):
        axes[1, 1].text(val + 1.4, yi, f"{val:.1f}%", va="center", fontsize=8.6, color="#374151")
    axes[1, 1].set_yticks(yd)
    axes[1, 1].set_yticklabels(d_lbls, fontsize=9.0)
    axes[1, 1].set_title("D. Train Sampling & Demographic Skew (%)", fontsize=10.6, fontweight="semibold", pad=10)
    axes[1, 1].set_xlabel("Share of Train Split (%)", fontsize=9.2)

    _finalize_figure(fig, save_path)
