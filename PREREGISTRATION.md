# Pre-Registration — RQ #1: Rubric-Aware Prompting for Criterion-Level Essay Scoring

- **Candidate:** Mohammed Kamal
- **Challenge:** CIS-AI-MER-01 — One-Week Take-Home Research Challenge (Center for Informatics Science, Nile University)
- **Date Locked:** 10 December 2026
- **Status:** **LOCKED (Pre-Registered — Committed Before Any Experiment or `test.csv` Evaluation)**
- **Corpus:** ELLIPSE Corpus (Crossley et al., 2023; `train.csv` = `3,911`, `test.csv` = `2,571`, strictly sealed prior to this commit)
- **Rubric File:** `rubric/ellipse_rubric.json` (generated reproducibly from `data/raw/ELL_Rubrics.docx` via `scripts/build_rubric.py`)

---

## 1. Research Question & Choice Rationale

### Selected Research Question (RQ #1)
> **Does rubric-aware prompting improve criterion-level LLM essay scoring on the ELLIPSE corpus?**

Specifically, we compare three single-factor prompting conditions on the six ELLIPSE analytic criteria (`cohesion`, `syntax`, `vocabulary`, `phraseology`, `grammar`, `conventions`):
1. **`Full Rubric`** — each criterion paired with its official `1–5` ELLIPSE descriptors.
2. **`Names-Only`** — the six criterion names only, with no rubric descriptors.
3. **`Shuffled Rubric`** — a deterministic **cross-criterion derangement** pairing each criterion name with a *different*, conceptually distant criterion's `1–5` descriptors.

### Why RQ #1 — and Why Not RQs #2–#5?

| RQ | Summary | Priority | Decision & Justification |
|---|---|---:|---|
| **RQ #1** | **Rubric-aware prompting** *(Full vs. Names-Only vs. Shuffled)* | **#1** | **SELECTED.** Highest priority in the brief; directly tests a concrete mechanistic prediction from our train-only audit (`Grammar` has only `6–10` words/band vs. `15–31` for `Cohesion`/`Vocabulary`/`Phraseology`/`Syntax`); clean single-factor design requiring only **3 API calls/essay**, fitting comfortably within strict free-tier API quotas and a fast live demo. |
| RQ #2 | Criterion separation *(1 call vs. 6 separate calls)* | #2 | **Not selected.** Requires **7 API calls/essay** (`2.3×` the quota of RQ #1), making large samples and repeated runs vulnerable to free-tier daily/RPM limits and slowing the 5-minute live interview demo. *(Note: we still diagnose criterion separation & Halo Effect on RQ #1 outputs for free via MTMM and correlation analysis.)* |
| RQ #3 | Manipulation robustness *(Original vs. Padded / Prompt-Injected / Vocab-Inflated)* | #3 | **Not selected.** Lower priority, and automated vocabulary-inflation carries high risk of **construct confounding** (accidentally breaking `Grammar`/`Phraseology` during synonym replacement), requiring manual verification beyond our 20–25h budget. *(We still include a lightweight single-criterion perturbation check and harden our live demo against manipulation.)* |
| RQ #4 | Evidence-grounded scoring *(Quote first vs. Direct score)* | #4 | **Not selected.** Lower priority (#4) and less directly connected to our strongest ELLIPSE audit insights (`Grammar` rubric vagueness, MFRM spiky-essay pruning). *(Our RQ #1 scorer still outputs verbatim quotes per Step 4 and audits quote faithfulness.)* |
| RQ #5 | Small fine-tuned model (1–3B LoRA) vs. larger prompted LLM | #5 | **Not selected.** Lowest priority (#5); local/free-GPU QLoRA fine-tuning introduces high storage, compute, and debugging risk within one week and risks degrading strict JSON + verbatim quote compliance on 1–3B models. |

---

## 2. Hypotheses & Explicit Refutation Criteria

All hypotheses are derived from our train-only audit (`analysis/01_ellipse_data_audit.ipynb`, `analysis/findings.md`) prior to seeing any `test.csv` scores or LLM outputs.

### H1 — Main Rubric Effect & Non-Placebo Ordering (Primary)
- **H1a (Rubric Benefit):** **`Full Rubric` will achieve higher macro-averaged QWK and lower macro-averaged MAE than `Names-Only`** across the 6 analytic criteria, because the official descriptors anchor band thresholds and ELL-specific expectations (Complexity & Accuracy rather than argument persuasiveness).
- **H1b (Non-Placebo Control):** **`Full Rubric` will achieve higher macro-averaged QWK than `Shuffled Rubric`**, ruling out that any gain over `Names-Only` is merely a prompt-length or formatting placebo.
- **What would refute H1:**
  - **H1a is refuted** if $\Delta\text{QWK}_{\text{macro}}(\text{Full} - \text{Names-Only}) \le 0$, **or** its 10,000-resample paired bootstrap 95% confidence interval includes `0` (and fewer than 3 of 6 individual criteria improve after Holm-Bonferroni correction).
  - **H1b is refuted** if $\Delta\text{QWK}_{\text{macro}}(\text{Full} - \text{Shuffled}) \le 0$, **or** its 95% paired bootstrap CI includes `0`.

### H2 — Rubric-Detail Interaction (Audit-Driven Mechanistic Prediction)
- **Motivation:** Our audit of `ELL_Rubrics.docx` (`rubric/ellipse_rubric.json`) revealed sharp rubric asymmetry: `Cohesion` (`121` total words across bands 1–5), `Vocabulary` (`122`), `Phraseology` (`104`), and `Syntax` (`99`) specify concrete linguistic devices, whereas **`Grammar` has only `34` words total (`6–10` words/band: *"Minimal / Some / Many errors in grammar and usage"*)**.
- **Expected direction:** The rubric gain $\Delta\text{QWK}(\text{Full} - \text{Names-Only})$ will be **strictly larger on the detailed-rubric criteria** (mean of `Cohesion`, `Syntax`, `Vocabulary`, `Phraseology`) than on **`Grammar`**.
- **What would refute H2:** Refuted if $\Delta\text{QWK}_{\text{Grammar}}(\text{Full} - \text{Names-Only}) \ge \text{mean}\big(\Delta\text{QWK}_{\text{detailed}}\big)$, **or** the 95% paired bootstrap CI of $(\text{mean detailed gain} - \text{Grammar gain})$ includes `0`.

### H3 — Cross-Criterion Shuffle Mechanism (Rubric Following vs. Name Prior)
- **Expected direction:** Under `Shuffled Rubric` (where criterion label $c$ receives the `1–5` rubric of a conceptually distant source criterion $s(c)$), if the LLM genuinely reads and follows the rubric descriptors, its `Shuffled` score for label $c$ will **shift toward the source criterion $s(c)$**—specifically, $r(\text{Shuffled}_c, \text{Human}_{s(c)}) - r(\text{Full}_c, \text{Human}_{s(c)}) > 0$ on average and $r(\text{Shuffled}_c, \text{Human}_c)$ will drop relative to `Full Rubric`.
- **What would refute H3 (evidence of Name-Prior Dominance):** Refuted if mean correlation with the shuffled source criterion does not increase ($\le 0$) and `Shuffled` continues to align with label $c$ as closely as `Full Rubric` does—which would demonstrate that the LLM largely ignores rubric text and grades from criterion-name priors.

---

## 3. Experimental Conditions (Single-Factor Design)

**Only the rubric specification block varies across the three conditions.** Every other prompt element, decoding setting, essay text, and JSON output schema is held strictly identical.

| Condition | Rubric Block Provided to LLM | Exact Rubric Words | What It Tests / Controls For |
|---|---|---:|---|
| **`full`** | Official ELLIPSE `1–5` descriptors for all 6 criteria (`rubric/ellipse_rubric.json`) | `553` | Full rubric-aware scoring (treatment condition). |
| **`names_only`** | The 6 criterion names (`Cohesion`, `Syntax`, `Vocabulary`, `Phraseology`, `Grammar`, `Conventions`) with the `1.0–5.0` scale range only—no band descriptors | `6` | Baseline LLM knowledge from criterion names alone (tests whether adding the rubric helps). |
| **`shuffled`** | **Deterministic 1-to-1 Cross-Criterion Bijection** (`target_to_source` in `rubric/ellipse_rubric.json`): `cohesion ← conventions`, `conventions ← phraseology`, `phraseology ← grammar`, `grammar ← cohesion`, `syntax ← vocabulary`, `vocabulary ← syntax` | `553` | **Exact control for prompt length, token budget, academic rubric phrasing, JSON formatting, and `1→5` ordinal polarity**, while breaking semantic alignment between each criterion name and its rubric text (zero fixed points; every label gets a distant construct). |

---

## 4. Controlled Variables (Fixed Across All Conditions)

| Variable | Fixed Setting | Rationale |
|---|---|---|
| **LLM Provider & Exact Model** | **Google AI Studio Free Tier — `gemini-3.5-flash-lite`** (`15 RPM`, `250K TPM`, `500 RPD`, `$0`, no credit card) | Strictly **$0 free tier only** per challenge rules; no `200K TPD` token wall (unlike Groq Free, which caps `gpt-oss-120b`/`qwen3.8-27b` at `~44` essays/day); supports native Structured JSON Output (`response_schema`) and runs fast in the live demo. |
| **Temperature & Seed** | Primary run: `temperature = 0.0` (fixed `seed = 42` where supported). Repeated-run stability subset (`k = 3` runs): `temperature = 0.2` (`seeds = 42, 43, 44`). | Maximizes reproducibility on the primary comparison while quantifying genuine stochastic variance on repeated runs. |
| **Output Schema (Step 4)** | Strict JSON object containing all 6 criteria; for each criterion: `score` (`float` in `[1.0, 5.0]`, step `0.5`), `confidence` (`float` in `[0.0, 1.0]`), `quote` (exact verbatim substring copied from the essay), and `justification` (1 concise sentence linking the quote to the rubric). | Matches Step 4 brief requirements identically across all 3 conditions so output format never confounds comparisons. |
| **Score Granularity** | `1.0` to `5.0` in **`0.5` increments** (9-level ordinal grid). | Matches ELLIPSE's published target grid (`1.0, 1.5, ..., 5.0`); integer vs. half-point frequency is audited in error analysis. |
| **Essay Preprocessing** | Verbatim `full_text` with **exact paragraph breaks (`\n\n`) preserved** and **zero truncation** (max length easily fits context window). | Kaggle FB3 audit (`model/README.md`) showed stripping newlines harms `Cohesion` and truncating loses conclusions. |
| **CAF Scope Anchor** | System prompt explicitly states to score **English language proficiency (Complexity & Accuracy)**—not argument persuasiveness or personal opinion. | Matches ELLIPSE's documented CAF scope (`analysis/findings.md` Section 4). |
| **Few-Shot Examples** | **Zero-shot** (`0` few-shot examples) across all 3 conditions. | Keeps the comparison a pure single-factor test of the rubric text without introducing few-shot selection confounds. |
| **Caching & Retries** | Every raw API response is cached to disk keyed by `(essay_id, condition, model, run_id)` before parsing; malformed JSON triggers up to 2 deterministic retries and is logged as a parse-error rate. | Enables one-command offline reproduction (`reproduce.py`) without re-spending free-tier quota. |

---

## 5. Data Split, Locked Test Subset & Reference Benchmarks

- **Published Split Used:** Official GitHub ELLIPSE `ELLIPSE_Final_github_train.csv` (`3,911` essays) and `ELLIPSE_Final_github_test.csv` (`2,571` essays). `train.csv` is used strictly for EDA, baseline fitting, and prompt sanity debugging; `test.csv` has remained **strictly sealed** (`0` test scores or texts read during EDA).
- **Deterministic Stratified Test Subset (`N = 200` essays from `test.csv`, `seed = 42`):**
  - Selected reproducibly inside our evaluation code using **stratified sampling with fixed `seed = 42`** (no extra ID-list files needed; reproducible bit-for-bit under `uv.lock`).
  - **Why Stratified (`seed = 42`) rather than pure random:** Pure random sampling on `N = 200` risks dropping small prompts (15× prompt imbalance) and under-sampling rare tails (`Low ≤ 2.0`, `High ≥ 4.0`). Stratifying jointly by `Overall` score band (**Low `≤ 2.0`**, **Mid `2.5–3.5`**, **High `≥ 4.0`**) and prompt ensures balanced coverage across all 44 prompts (~4.5 essays/prompt) and stable tail counts (`~25` Low, `~28` High).
  - **Why `N = 200` (Statistical Precision + Free-Tier Quota Justification):**
    1. *Train-Only Precision Simulation (`analysis/01_ellipse_data_audit.ipynb`, Cell `2d`; zero test peeking):* Bootstrapping `Rater_1` vs. `Rater_2` QWK on `train.csv` across candidate sizes (`seed = 42`) showed `N = 100` (`±0.135`) and `N = 150` (`±0.122`) leave overly wide single-trait 95% CIs, whereas **`N = 200`** tightens single-trait 95% CIs below **`±0.10` (`±0.099`)** and macro-QWK CIs to **`~±0.06`** (with diminishing $1/\sqrt{N}$ returns beyond `200` relative to a `13×` call increase for all `2,571` essays).
    2. *Free-Tier Quota Fit (`500 RPD` on `Gemini 3.5 Flash Lite`):* Primary evaluation (`200 × 3` conditions = `600` calls) plus repeated-run stability (`k = 3` on a stratified `n = 50` sub-sample × `3` conditions = `+300` extra calls) totals **`900` API calls**, fitting cleanly into **two daily quota windows** (`450` calls/day + `50` retry buffer), leaving Day 3's full `500 RPD` free for our single-criterion perturbation check and live demo verification before the Sunday deadline. (`N = 300` would require `1,200` calls across 3 full quota days, squeezing reporting and demo time.)
    3. *Stated Limitation:* Evaluating `200 / 2,571` (`7.8%`) of `test.csv` is explicitly declared as a limitation, with `10,000`-resample bootstrap CIs quantifying sampling uncertainty.
- **Floor Baselines** *(fit strictly on `train.csv`, evaluated on the exact locked `test` subset)*:
  1. **Training-Mean Constant Predictor** (`QWK = 0.000`, exposes the MAE central-tendency trap).
  2. **Word-Count Ridge Regressor** (computes word count from `full_text`, never corrupt `num_words`).
  3. **TF-IDF + Ridge Linear Baseline** (fast, non-LLM supervised text reference).
- **Dual Human Ceiling:**
  1. Published Crossley et al. (2023) Table 1 pre-adjudication $\kappa$ (`0.518–0.599`).
  2. Exact `Rater_1` vs. `Rater_2` QWK and MAE computed on the exact locked `test` subset from `ellipsis_raw_rater_scores_anon_all_essay.csv` (resolving duplicate `Filename` pairs to Row 2).

---

## 6. Metrics & Statistical Analysis Plan

### Primary & Secondary Metrics (Per Criterion + Macro-Average)
1. **Primary Metric — QWK (Quadratic Weighted Kappa):** Computed on the 9-level `0.5` ordinal grid (`round(score * 2)` mapped to integers `2..10`, `labels=range(2, 11)`, `weights="quadratic"`). Required because constant mean-prediction achieves human-level MAE despite `QWK = 0.000`.
2. **Secondary Metric — MAE (Mean Absolute Error):** Reported alongside QWK on every criterion to guard against the **`Grammar` Kappa Variance Paradox** (where wider score variance inflates QWK).
3. **Calibration — Signed Bias:** `mean(y_pred − y_true)` to diagnose systematic LLM leniency (`> 0`) vs. harshness (`< 0`).
4. **Stability — Run-to-Run Consistency** *(on `n = 50`, `k = 3` runs)*: Mean within-essay `SD`, exact agreement %, adjacent (`≤ 0.5`) agreement %, and ICC across runs.

### Confirmatory Statistical Tests
1. **Condition Comparisons (`Full vs. Names-Only`, `Full vs. Shuffled`, `Names-Only vs. Shuffled`):**
   - **Paired Bootstrap (`10,000` resamples, `seed = 42`)** on the exact same `N` essays → **95% percentile CIs** for $\Delta\text{QWK}$ and $\Delta\text{MAE}$ (per criterion and macro-averaged).
   - **Paired Wilcoxon Signed-Rank Test** on per-essay absolute errors $|e_A| - |e_B|$ (non-parametric; avoids normality assumptions on discrete ordinal scores) + rank-biserial effect size.
   - **Holm-Bonferroni correction** across the 6 criteria ($\alpha = 0.05$).
2. **H2 Rubric-Detail Interaction Test:** Paired bootstrap (`10,000` resamples) on the difference between the mean QWK gain across detailed criteria (`Cohesion`, `Syntax`, `Vocabulary`, `Phraseology`) and the QWK gain on `Grammar`.
3. **H3 Shuffled-Source Shift Test:** Compare `Shuffled` vs. `Full` Pearson/Spearman correlation with both the labeled criterion $c$ and the shuffled rubric source $s(c)$ via paired bootstrap CIs.

### Pre-Planned Error Analysis & Diagnostic Audits *(Zero Extra Main-Experiment API Calls)*
1. **MTMM Criterion Separation / Halo Matrix:** Compare LLM `6×6` inter-criterion correlations and within-essay spread (`max − min`) against human scores; verify diagonal dominance $r(\text{LLM}_c, \text{Human}_c) > \max_{k \neq c} r(\text{LLM}_c, \text{Human}_k)$.
2. **Human Rater-Harshness Error Attribution & 4-Tier Variation Slicing:** Post-hoc join of `test` predictions to raw human raters (`Rater_1`, `Rater_2`) to test whether LLM signed residuals `(LLM − Human)` correlate with human rater harshness (`Spearman r`) and whether LLM MAE rises across the 4 human-disagreement tiers (`0_Exact_Agreement` → `3_High_Variation`).
3. **Score-Band Error Breakdown:** MAE & signed bias grouped into **Low (`≤ 2.0`)**, **Mid (`2.5–3.5`)**, and **High (`≥ 4.0`)** bands.
4. **Length / Verbosity Bias:** `Spearman r(wc_actual, y_pred − y_true)` checking whether the LLM rewards long weak essays.
5. **PII Placeholder Penalty Check:** Mann-Whitney U test comparing `Conventions` and `Vocabulary` residuals on essays containing redaction tags (`Generic_Name`, `PROEPR_NAME`, etc.) vs. clean essays.
6. **Quote Faithfulness Audit:** Automated exact-substring and normalized-substring verification rate + manual inspection of a sample of low/high-error justifications to confirm quotes genuinely support assigned scores.
7. **Exploratory Perturbation Stress-Test (Live Demo Validation):** Controlled single-criterion edits on a small `n = 20–30` sample (e.g., breaking `Conventions` mechanics only, plus adversarial blank/non-English/prompt-copy inputs) evaluated via paired Wilcoxon test on $|\Delta_{\text{target}}|$ vs. $|\Delta_{\text{other}}|$.

---

## 7. Threats to Validity & Planned Mitigations

1. **Data Leakage / Pretraining Contamination:** `train.csv` (60%) was public on Kaggle in 2022, so modern LLMs may have seen training essays. **Mitigation:** Evaluate strictly on the password-protected, previously sealed `test.csv` (`ellipse_test`); declare residual contamination risk honestly.
2. **Human Ground-Truth Noise & MFRM Survivorship Bias:** Our audit showed `13` MFRM rater severity strata (`0.79`-pt spread), raw unadjusted `(R1+R2)/2` labels, and MFRM deletion of spiky 100%-agreement essays (`Row 6942`). **Mitigation:** Bound results by the dual human ceiling and run post-hoc rater-harshness error attribution.
3. **Subset Sampling Variance (`N = 200` / `2,571`):** Evaluating a subset introduces sampling uncertainty. **Mitigation:** Fixed reproducible stratified sampling prior to experiments, `10,000`-resample bootstrap CIs, and explicit disclosure as a limitation.
4. **Prompt & Schema Sensitivity:** Results can depend on prompt wording, JSON instructions, or a single model family. **Mitigation:** Vary strictly one factor (the rubric block), commit exact prompt templates in code, and log parse failures; if free-tier time allows, validate the headline finding on a second free open-weight model.
5. **External Validity:** ELLIPSE reflects U.S. Grade 8–12 public-school ELLs (`70.7%` Hispanic, `69.3%` economically disadvantaged in `train.csv`) and assesses Complexity & Accuracy only (no Fluency/Pragmatics). Findings may not generalize directly to university IELTS/TOEFL or adult EFL writing.
