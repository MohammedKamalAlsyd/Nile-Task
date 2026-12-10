# Evaluation Protocol, Statistical Proofs & Project To-Do

This folder defines **how we evaluate the LLM scorer, how we prove every claim statistically**, and the **end-to-end project To-Do list** up to final submission (Sunday 13 Dec 2026, 23:59 Cairo time).

> **How the repo separates concerns:**
> - `analysis/01_ellipse_data_audit.ipynb` — Train-only data exploration and code (`test.csv` sealed).
> - `analysis/02_rq1_results_and_error_analysis.ipynb` — Executed RQ #1 experimental results, statistical proofs, inline figures, and qualitative error audit.
> - `analysis/findings.md` — Verified dataset findings & paper critiques (source material for the **6-page technical report** and **10 slides**).
> - `evaluation/README.md` *(this file)* — Statistical verification tests & remaining **To-Do list**.

---

## 1. Core LLM Evaluation Metrics

Every experiment reports all metrics **per criterion** (`Cohesion`, `Syntax`, `Vocabulary`, `Phraseology`, `Grammar`, `Conventions`) and macro-averaged, anchored between the **floor baselines** (Training Mean `QWK = 0.000`, Word-Count Ridge) and the **dual human ceiling** (Crossley et al. Table 1 pre-adjudication $\kappa$ `0.518–0.599` + split-matched `Rater_1` vs. `Rater_2` QWK & MAE — computed on `train.csv` during development [`0.493–0.538`] and on the sealed `test.csv` strictly *after* `PREREGISTRATION.md` is committed):

| Metric | Role | Why Needed |
|---|---|---|
| **QWK** (on `0.5` grid `2..10`) | **Primary** | Separates real agreement from constant mean-prediction (`Mean MAE ≈ Human MAE` despite `QWK = 0.000`). |
| **MAE** | **Secondary** | Counterbalances the **`Grammar` Kappa Variance Paradox** (QWK inflates on wider-variance criteria). |
| **Signed Bias** `mean(pred − true)` | **Calibration** | Shows whether the LLM acts harsh (`< 0`, like `rater_9`) or lenient (`> 0`, like `rater_19`). |
| **Run-to-Run Consistency** (`SD`, Exact/Adjacent %, ICC) | **Stability** | Measures stochastic variance across repeated runs (`k = 3–5`) on the same essays. |

---

## 2. Statistical Proof & Verification Suite

All four statistical proofs work **together** on top of the **single Research Question** we commit to in `PREREGISTRATION.md` (Tests 1, 2, and 4 require **zero extra API calls** — they run directly on saved experiment outputs):

### Test 1 — Main Experimental Comparison (`Condition A` vs. `Condition B`)
- **Question:** Is the gain from our experimental condition (e.g., Full Rubric vs. Names-Only, or 1-call vs. 6-call) real or just sample noise?
- **Proof:**
  1. **Paired Bootstrap (`10,000` resamples)** on the exact same held-out test essays → **95% CI** for $\Delta\text{QWK}$ and $\Delta\text{MAE}$ per criterion (significant if `0` lies outside the CI).
  2. **Paired Wilcoxon Signed-Rank Test** on per-essay absolute errors $|e_A| - |e_B|$ (non-parametric; does not assume normality on discrete ordinal scores).
  3. **Holm-Bonferroni correction** across the 6 criteria (plus effect sizes alongside every `p`-value).

### Test 2 — Criterion Separation vs. Halo Effect (`MTMM` Discriminant Validity)
- **Question:** Does the LLM genuinely distinguish the 6 rubric criteria, or is it just outputting one holistic impression with cosmetic variation?
- **Proof (0 extra API calls):**
  1. Compare the LLM's `6×6` inter-criterion correlation matrix against the human matrix (`r = 0.639–0.735` on `train.csv`) and compare within-essay score spread (`max − min`).
  2. **Multitrait-Multimethod (MTMM) Diagonal Check:** For each criterion $c$, use **Paired Bootstrap** (or **Steiger's Z-test**) to test whether $r(\text{LLM}_c, \text{Human}_c) > \max_{k \neq c} r(\text{LLM}_c, \text{Human}_k)$. Failing this proves halo/construct blur even when raw QWK looks acceptable.

### Test 3 — Causal Single-Criterion Perturbation Check
- **Question:** If we deliberately break **only one criterion** in an essay (or modify a single word/token), does the LLM drop **only that target criterion** without collapsing unrelated traits?
- **Proof ($n = 30\text{–}50$ paired essays):**
  - Apply controlled single-trait edits (e.g., strip punctuation/capitalization to hit `Conventions`, shuffle connectors/paragraphs to hit `Cohesion`, or perturb a single non-essential word to check surface-shortcut fragility).
  - Run a **Paired Wilcoxon Test** comparing the target score drop $|\Delta_{\text{target}}|$ against the mean non-target drift $|\Delta_{\text{other}}|$ (+ exact effect size).

### Test 4 — Rater-Harshness Label-Noise Attribution (Validating Our MFRM Critique)
- **Question:** Does the unadjusted human rater harshness we uncovered in MFRM (`13` strata, `0.79`-pt spread between `rater_9` and `rater_19`, raw `(R1+R2)/2` labels) measurably explain part of the LLM's apparent error on `test.csv`?
- **Proof (0 extra API calls):**
  1. Join `test.csv` predictions back to `ellipsis_raw_rater_scores_anon_all_essay.csv` to get each test essay's assigned pair (`Rater_1`, `Rater_2`) and their mean training-set severity.
  2. Compute **Spearman `r` + `p`-value** between **human rater harshness** and **LLM signed residual** `(y_LLM − y_human)`. A significant positive correlation (LLM scoring higher than harsh raters like `rater_9`, and lower than lenient raters like `rater_19`) statistically proves that part of the observed error is **human rater-severity noise** rather than LLM failure.
  3. Split `test.csv` into **exact human agreement** (`|R1 − R2| == 0`) vs. **human disagreement** (`|R1 − R2| ≥ 1`) and compare LLM MAE via **Mann-Whitney U test**.

### Additional Built-In Diagnostic Audits (0 Extra API Calls)
- **Length / Verbosity Bias:** `Spearman r(word_count, y_LLM − y_human)` (humans have weak length correlation `r = 0.080–0.271` on `train.csv`; verify the LLM isn't fooled by long weak essays).
- **PII Placeholder Penalty:** Mann-Whitney U test comparing `Conventions` and `Vocabulary` residuals on essays containing `Generic_Name` / `LOCATION_NAME` / `PROEPR_NAME` vs. clean essays.
- **Score-Band Error Breakdown:** Group targets into **Low (`≤ 2.0`)**, **Mid (`2.5–3.5`)**, and **High (`≥ 4.0`)** (avoiding tiny `n = 2` tail bands) with bootstrap CIs.
- **Demographic Fairness Slice:** Slice LLM signed bias & MAE by `SES`, `gender`, and `grade` (checking whether the LLM introduces bias that wasn't present in human scores).
- **Quote Faithfulness (if evidence quotes are produced):** Automated substring / fuzzy-match rate checking whether quoted spans actually appear verbatim in `full_text`.

---

## 3. Master Project To-Do List

### Phase A — Data & Rubric Setup
- [x] Download ELLIPSE corpus flat into `data/raw/` via `scripts/download_data.py`
- [x] Complete train-only data audit (`analysis/01_ellipse_data_audit.ipynb`, `test.csv` sealed)
- [x] Document verified dataset leaks, MFRM critique & paper audit in `analysis/findings.md`
- [x] Survey Kaggle FB3 winning approaches in `model/README.md`
- [x] Encode `data/raw/ELL_Rubrics.docx` into clean machine-readable `rubric/ellipse_rubric.json` via `scripts/build_rubric.py`

### Phase B — Experimental Lock & Pre-Registration *(Committed BEFORE Experiments!)*
- [x] Incorporate Dr. Mohamed's reply (free tiers only, published split + justified reproducible subset, explicit shuffled rubric definition)
- [x] Pick **ONE** Research Question (**RQ #1: Rubric-Aware Prompting**)
- [x] Lock held-out **stratified evaluation split** from `test.csv` (`N = 200`, `seed = 42`, `sha256 = b7e5c86d61b5` in `evaluation/data_split.py`)
- [x] Write and **Git-commit `PREREGISTRATION.md`** (`63c3394`) strictly before generating any experimental results

### Phase C — Implementation & Experiments
- [x] Implement reproducible floor baselines (Mean, Word-Count Ridge, TF-IDF Ridge) & dual human ceiling (`evaluation/run_experiment.py`)
- [x] Implement structured JSON LLM scorer (`model/schemas.py`, `utils/text_utils.py`, `model/scorer.py`) with verbatim quotes & disk caching
- [x] Run all pre-registered experimental conditions (`600/600` primary `N = 200` + `450/450` stability `n = 50, k = 3` = `1,050/1,050` cached)
- [x] Run **statistical proofs** (`H1/H2/H3`, Paired Bootstrap `10,000`, Wilcoxon + Holm + rank-biserial $r$) + diagnostic audits (Halo/MTMM, Rater-Harshness, 4-Tier Variation, Score Bands, Length/PII bias, Quote Faithfulness & Case Studies) in `evaluation/analyze_results.py`
- [x] Build publication figures (`utils/results_viz.py`) and one-command offline reproduction (`reproduce.py`)
- [ ] Run lightweight single-criterion perturbation check (`evaluation/perturbation_test.py`)

### Phase D — Live Demo & Final Deliverables (Due: Sun 13 Dec 2026, 23:59 Cairo)
- [ ] Build & stress-test live interview demo (hardened against blank, `'?'`, keyboard smash, non-English Spanish/Arabic, prompt-copy, and single-criterion modified essays)
- [ ] Write **Technical Report** (PDF, max **6 pages**) integrating `analysis/findings.md` + experimental proofs + error analysis + threats to validity
- [ ] Build **Presentation Slides** (PDF, max **10 slides**, timed for 15-min talk)
- [ ] Write **AI Tools Declaration** (explicitly documenting every AI tool used and for what)
- [ ] Final clean repo check (`README.md`, reproduction test, Git history verifying pre-registration preceded results) & submit email reply
