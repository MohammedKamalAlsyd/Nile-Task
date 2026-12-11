# Criterion-Level Essay Scoring on the ELLIPSE Corpus (RQ #1)

**Candidate:** Mohammed Kamal · **Submission:** CIS-AI-MER-01 Take-Home Research Challenge (*Research Assistant — AI*)

A pre-registered, single-factor controlled experiment investigating whether rubric-aware prompting improves criterion-level LLM essay scoring on the **ELLIPSE Corpus** across six analytic traits (`cohesion`, `syntax`, `vocabulary`, `phraseology`, `grammar`, `conventions`).

> **Pre-Registration Integrity:** [`PREREGISTRATION.md`](PREREGISTRATION.md) and [`rubric/ellipse_rubric.json`](rubric/ellipse_rubric.json) were committed at Git SHA `63c3394` strictly **before** any model execution or `test.csv` evaluation.

---

## Key Results Summary (`N = 200` Stratified Held-Out Test Subset, `seed = 42`)

- **Model:** `gemini-3.5-flash-lite` (Google AI Studio Free Tier, `$0`, native structured JSON output)
- **Cached Runs:** `1,050` main calls (`600` primary at `temp = 0.0` + `450` stability on `n = 50, k = 3` at `temp = 0.2`) + `20` controlled mechanics perturbation calls (`0` schema/range errors; `100.0%` live-vs-cache match on `36` audited criterion scores)

| Model / Benchmark | Macro QWK (95% CI) | Macro MAE | Signed Bias | Pearson $r$ | Cal\_QWK\* | Run ICC(2,1) |
|---|---:|---:|---:|---:|---:|---:|
| Mean Baseline | `0.000` | `0.484` | — | — | — | — |
| Word-Count Ridge | `0.004` | `0.491` | — | — | — | — |
| TF-IDF + Ridge | `0.360` | `0.401` | — | — | — | — |
| **LLM — Full Rubric** (`1,567` tok) | `0.345` `[0.295, 0.392]` | `0.745` | `-0.715` | **`0.632`** | **`0.588`** | **`0.874`** |
| **LLM — Names-Only** (`710` tok) | `0.260` `[0.216, 0.304]` | `0.924` | `-0.912` | `0.626` | `0.589` | `0.858` |
| **LLM — Shuffled Rubric** (`1,567` tok) | **`0.402`** `[0.349, 0.451]` | **`0.640`** | `-0.578` | `0.609` | `0.584` | `0.844` |
| Human Ceiling (`R1` vs `R2`, `N=200`) | `0.511` | `0.476` | — | — | — | — |
| Paper Table 1 $\kappa$ (Crossley 2023) | `0.562` | — | — | — | — | — |

\* *`Cal_QWK*` is an exploratory post-hoc mean-aligned diagnostic isolating construct ranking from zero-shot harshness bias.*

**Headline Takeaways:**
1. **`H1a` Supported (`6/6` criteria):** `Full Rubric` beats `Names-Only` by **`+0.085` QWK** (`p_Holm < 10⁻¹⁰`, `r_rb = -0.871`) and yields the highest stability (`ICC = 0.874`).
2. **`H1b` Honestly Refuted on Raw QWK — Harshness-Bias Calibration Confound:** `Shuffled` wins raw QWK (`0.402` vs `0.345`) despite *worse* construct ranking on all `6/6` criteria (`r = 0.609` vs `0.632`) and worse stability (`0.844` vs `0.874`), because semantic conflict softens extreme harshness (`-0.58` vs `-0.72`) across correlated human traits (`Halo r = 0.65`). Removing only the scalar offset lifts `Full` to `0.588` (above both human ceilings).
3. **`H2` Borderline Supported:** Detailed criteria (`99–122` rubric words) gain `+0.097` vs `+0.064` on 34-word `Grammar` (`diff = +0.033`, 95% CI `[+0.0001, +0.0650]`).
4. **Diagnostics & Perturbation:** Out-of-sample human rater harshness predicts test residuals (`Spearman ρ = +0.338, p = 9.54 × 10⁻⁷`), PII redaction tags trigger a hidden `-0.21` `Conventions` penalty (`p = 0.042`), verbatim quote accuracy is `88.9%` exact (`90.8%` normalized), and controlled `Break Conventions` perturbation (`n = 20`) achieves **`3.36×` selectivity** (`-1.025` target vs `0.305` other-5 spillover, Wilcoxon `p = 3.60 × 10⁻⁴`, `r_rb = +0.910`).

### Experimental Budget & Sample-Size Rationale (`N = 200`, `n = 50`, `k = 3` → `1,050` Calls)
- **Why `N = 200` stratified essays (not 100 or 500):** Train-only 400-resample bootstrap power checks (`analysis/01_ellipse_data_audit.ipynb`, Section 2c) showed `N = 200` is the first sample size whose single-trait 95% QWK CI half-width drops below `±0.10` (`±0.099`) while covering `> 90%` of the `15.6×`-skewed prompts (`41.0/44` expected; `39/44` realized in `test.csv`) and preserving rare `Low ≤ 2.0` (`19`) and `High ≥ 4.0` (`33`) score bands via stratification.
- **Why `k = 3` repeated runs (not 2 or 5):** Follows the **Koo & Li (2016)** ICC reliability guideline (`k ≥ 3` repeated measurements). Unlike `k = 2` (`df = 1`, where a single outlier is indistinguishable from systematic drift), `k = 3` yields `df = 2` within-essay SDs, valid `ICC(2,1)` estimates, and 3 pairwise checks per score without burning extra quota (`+150` calls per additional `k`).
- **Why `n = 50` stability subsample (25% of `N = 200`):** Exceeds Koo & Li's `n ≥ 30` minimum by `67%`, preserves rare `Low`/`High` strata (`~5` Low / `~37` Mid / `~8` High essays), and produces **`300` criterion-level SD estimates** (`50 × 6`) and **`900` pairwise comparisons** (`50 × 6 × 3`) per condition while avoiding the `1,800`-call overhead of repeating all 200 essays 3 times.
- **Why `1,050` total calls (`600 + 450`):** Primary evaluation runs **`200 × 3 × 1 = 600` calls at `T = 0.0, seed = 42`** for exact reproducibility (`100.0%` live-vs-cache match), while stability runs **`50 × 3 × 3 = 450` separate calls at `T = 0.2`** (`seeds 102–104`) so deterministic (`T = 0.0`) and stochastic (`T = 0.2`) variances are never mixed.

---

## Repository Structure

```text
.
├── PREREGISTRATION.md                         # Locked RQ #1 hypotheses & design (commit 63c3394)
├── AI_TOOLS_DECLARATION.md                    # Transparent declaration of all AI tools used
├── reproduce.py                               # One-command reproduction (offline, --verify-live, --live)
├── analysis/
│   ├── 01_ellipse_data_audit.ipynb            # Executed train-only audit (test.csv sealed)
│   ├── 02_rq1_results_and_error_analysis.ipynb# Executed RQ #1 results, proofs & quote audit
│   └── findings.md                            # Verified dataset & MFRM audit log
├── data/
│   ├── README.md                              # ELLIPSE provenance & schema
│   └── raw/                                   # Downloaded corpus CSVs & rubric (gitignored)
├── demo/
│   └── app.py                                 # Streamlit live scorer + 2-column Diff Lab
├── evaluation/
│   ├── data_split.py                          # Stratified N=200 split (seed=42) & raw-rater join
│   ├── run_experiment.py                      # Baselines, human ceiling & resumable Gemini runner
│   ├── analyze_results.py                     # 10k bootstrap, Wilcoxon+Holm, ICC, Halo/MTMM, audits
│   └── perturbation_test.py                   # Controlled Break-Conventions perturbation (n=20)
├── model/
│   ├── schemas.py                             # Pydantic JSON output schemas & RQ #1 constants
│   └── scorer.py                              # Gemini scorer, prompt builder, pacing & caching
├── report/
│   ├── technical_report.tex                   # Publication-grade 6-page LaTeX technical report
│   ├── technical_report.pdf                   # Compiled 6-page report PDF
│   ├── references.bib                         # Verified BibTeX references
│   └── build_report.py                        # Compiles report via tectonic or pdflatex
├── results/
│   ├── cache/                                 # All 1,050 primary + stability JSON responses
│   ├── cache_perturb_conventions/             # 20 controlled perturbation JSON responses
│   ├── figures/                               # 6 high-DPI figures (fig1..fig6.png)
│   ├── baselines_and_ceiling.json             # Floor baselines & dual human ceiling
│   ├── metrics_summary.json                   # Complete statistical summary JSON
│   ├── error_case_studies.json                # Worst/best essay qualitative evidence audit
│   └── perturbation_summary.json              # Causal perturbation Wilcoxon summary
├── rubric/
│   └── ellipse_rubric.json                    # Clean JSON rubric + shuffled bijection map
├── scripts/
│   ├── download_data.py                       # Downloads & extracts ELLIPSE corpus + rubric
│   └── build_rubric.py                        # Parses ELL_Rubrics.docx into JSON
├── slides/
│   ├── build_slides.py                        # Generates the 10-slide light-mode PowerPoint deck
│   ├── presentation.pptx                      # Editable 10-slide presentation (with speaker notes)
│   └── presentation.pdf                       # Submission-ready 10-slide PDF export
└── utils/
    ├── text_utils.py                          # Score snapping, guardrails, forensics & HTML diff
    ├── viz.py                                 # Recharts-styled audit plots & annotated HTML table helpers
    └── results_viz.py                         # 6 publication figures (headless + Jupyter)
```

---

## Setup & How to Run

### 1. Install Dependencies & Download ELLIPSE Corpus
```bash
uv sync
uv run python scripts/download_data.py
```

### 2. Configure API Key *(Only Required for Live Modes or Live Demo)*
Copy `.env.example` to `.env` and add your free-tier Google AI Studio key:
```bash
GEMINI_API_KEY="your-google-ai-studio-key"
```

### 3. One-Command Reproduction (`reproduce.py`)
`reproduce.py` supports **three transparent modes**:

1. **Offline Full Reproduction (default — ~11s, 0 API calls, no key needed):**
   Re-verifies `rubric/ellipse_rubric.json`, recomputes all baselines & human ceiling from `data/raw/`, runs all `10,000`-resample statistical tests and error diagnostics from committed `results/cache/`, and regenerates all 6 figures in `results/figures/`:
   ```bash
   uv run python reproduce.py
   ```
2. **Live Reproducibility Drift Audit (requires `.env`):**
   Re-scores `N` test essays live at `temperature=0.0, seed=42` (`use_cache=False`, leaving committed cache untouched) and prints an exact diff table comparing live scores against cached scores:
   ```bash
   uv run python reproduce.py --verify-live 2
   ```
3. **Full Live Execution (requires `.env`):**
   Executes any uncached Gemini API calls up to `--max-calls`, then runs full analysis and figure generation (delete `results/cache/` first to re-score all `1,050` calls from scratch across free-tier daily windows):
   ```bash
   uv run python reproduce.py --live --max-calls 450
   ```

### 4. Run the Live Interview Demo (Streamlit)
```bash
uv run streamlit run demo/app.py
```
Features input guardrails (empty, short, keyboard smash, non-English/Spanish/Arabic, prompt-injection & PII forensics), random/preset `train.csv` loaders, single-essay & `Full vs. Names-Only` scoring with verbatim quote highlighting, and a 2-column **Original vs. Modified Diff Lab** with token-level visual diffing and target-vs-spillover metrics.

### 5. Re-Run Perturbation Check, Recompile Report, or Rebuild Slides
```bash
uv run python -m evaluation.perturbation_test
uv run python report/build_report.py
uv run python slides/build_slides.py
```

---

## Dataset Attribution

This project uses the **ELLIPSE Corpus** ([scrosseye/ELLIPSE-Corpus](https://github.com/scrosseye/ELLIPSE-Corpus), CC BY-NC-SA 4.0):

> Crossley, S. A., Tian, Y., Baffour, P., Franklin, A., Kim, Y., Morris, W., Benner, B., Picou, A., & Boser, U. (2023). Measuring second language proficiency using the ELLIPSE Corpus. *International Journal of Learner Corpus Research*, 9(2), 248–269.
