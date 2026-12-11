# ELLIPSE Dataset — Forensic Findings Log (Train-Only Audit; `test.csv` Sealed)

Living log of verified data-quality issues, creation-pipeline leaks, and statistical findings discovered while auditing the **ELLIPSE Corpus** (`data/raw/` + Crossley et al., 2023).

> **Anti-Leakage Policy:** To prevent any test-set peeking before committing `PREREGISTRATION.md`, **every statistic below was computed strictly on `train.csv` (`n = 3,911`) and non-test rows of the raw rater file (`n = 6,316` = `train` + `excluded`)**. The held-out `test.csv` (`n = 2,571`) was checked only for `0` ID overlap (`usecols=["text_id_kaggle"]`) and stays strictly sealed until final evaluation.

---

## 1. Pre-Filtering & Data Collection Findings

### 1.1 Leaky `≥ 75%` English Spelling Pre-Filter (Automated Pipeline Bug)
- **What the paper claims (Section 2.1, p. 9):** Essays entered the `8,890`-essay initial pool only if they *"contained at least 75% correctly spelled words in English."*
- **What we found inside the non-test raw pool (`6,316` rows):** Multiple non-English, punctuation-only, and gibberish rows slipped straight through into human scoring:
  - **Single-character / 1-word entries:** `Row 6994` (`'?'`), `Row 8796` (`'.'`), `Row 8193` (`'Influence '`).
  - **Keyboard smash:** `Row 8611` (`"]'/[;.pl,okmijnuhbygvtfcrdxeszwaq"`).
  - **100% Spanish & Spanglish essays:** `Row 7084` (`289` words pure Spanish), `Row 7189` (`323` words pure Spanish), `Row 8265` (`'no se porque no entendi'`), `Row 7569` (`159` words mostly Spanish).
  - **Phonetic gibberish:** `Row 6496` (`"Yow quern go to do school to coll son bari..."`).
  - **Even inside `train.csv`:** Shortest essay `F69C85F4C3CA` is only **14 whitespace words** (paper reports `17`), a broken fragment where every individual word happens to be valid English (`100%` spelling accuracy).
- **Why this happened (automated bugs vs. human cleanup):**
  1. **Missing `min_words` guard + punctuation-stripping bug:** The initial `600k → 8,890` pre-filter was clearly automated; stripping punctuation from `'?'` or `'.'` leaves `0` alphabetic tokens and `0` spelling errors, passing a naive zero-division fallback as `100%` accurate (and `'Influence '` is `1/1 = 100%`).
  2. **Inconsistent batch filtering / silent failure:** A 323-word pure Spanish essay cannot pass a working `≥ 75%` English dictionary check. Mixed `Filename` formats (`AAAUUP..._OR` vs. numeric IDs like `2021004425`) point to multi-batch ingestion where the filter wasn't applied uniformly or silently passed failing rows.
  3. **Human raters—not the automated filter—cleaned the final release:** Raters assigned `0/0` to these unscorable rows, removing all of them before the published splits.
- **Takeaway for our system:** Never rely on a bare spell-check filter without a `min_words` + language-ID check, and guard our live interview demo explicitly against blank, punctuation-only, keyboard-smash, prompt-copy, and non-English inputs.

### 1.2 Binary State ELL Label & Contamination Split
- ELL identity came strictly from binary U.S. state `Yes/No` flags (no L1, no years-in-U.S. metadata; mixes recent newcomers with near-fluent students and drops strong students who test out of ELL services in higher grades).
- The `≥ 75%` spelling cutoff (where it did fire) silently clipped the weakest beginners, contributing to the scarcity of `1.0–1.5` scores.
- **Contamination risk:** `train.csv` (`3,911` essays, 60%) was released publicly on Kaggle in 2022, whereas `test.csv` (`2,571`, 40%) was placed behind an anti-crawler zip password (`ellipse_test`). Evaluating strictly on sealed `test.csv` after pre-registration protects against both leakage and pretraining contamination.

---

## 2. Human Scoring, MFRM Pruning & Label Noise

### 2.1 MFRM Two-Tailed Pruning (`Infit ∈ [0.6, 1.4]`) & Unidimensionality Flaw
- Crossley et al. (`Facets v3.83`, pp. 13–14) pruned **`2,408` essays (`27.1%`)** across 2 rounds: `Infit > 1.4` dropped noisy/spiky essays and `Infit < 0.6` dropped overly flat ratings.
- Because MFRM assumes one latent proficiency $\theta_e$ per essay, it threw out valid **"spiky" essays even with 100% human agreement**—e.g. **`Row 6942`**, where both `rater_15` and `rater_12` gave identical scores `[3, 4, 3, 3, 3, 2, 2]` (`Cohesion = 4` vs. `Grammar/Conventions = 2`). Among all `99` full-agreement (`sum_diff == 0`) rows in our non-test raw pool, `14` were excluded: **`13`** are all-zero unscorable texts and **`1`** is `Row 6942`.
- Conversely, **`Row 5342` (`CDA4015E635A`, kept in `train.csv`)** had a single-cell `Overall = 0` slip fixed to `3` (`train.csv` `Overall = 2.5 = (3+2)/2`); all remaining scores sat tightly in `2–3` matching lenient `rater_15` (`3.31` non-test mean) vs. harsher `rater_12` (`3.12`) and trait difficulty (`Vocabulary = 3`, `Grammar = 2`), yielding `Infit ≈ 1.0`.
- **Implication:** Survivorship bias makes the released dataset cleaner and flatter across traits than real classroom essays—and than deliberately perturbed essays in a live interview demo.

#### Why Crossley et al. Chose MFRM — and What Alternatives Existed
- **Why they needed something beyond Cohen's $\kappa$:** Pre-adjudication $\kappa$ on the `8,890` essays failed their `.60` threshold across all 7 scales (`0.518–0.599`). Standard $\kappa$/QWK cannot separate *systematic rater harshness* (`rater_9` vs. `rater_19`) from *erratic scoring* across a sparse design (each essay scored by only 2 of 26 raters).
- **Why MFRM specifically:** In Applied Linguistics / Language Assessment (Crossley's field, aided by psychometrician Sara Cushing, p. 23), **MFRM (`Facets`)** is the traditional gold standard (used in TOEFL/IELTS) because it decomposes every score into $\text{Essay Ability } (\theta_e) - \text{Rater Severity } (\beta_r) - \text{Trait Difficulty } (\delta_c)$, works on sparse rater graphs, and produces one-shot `Infit` diagnostics for raters, traits, and essays—allowing them to salvage reliability without paying for a full re-rating.
- **Where their MFRM usage fell short (half-step critique):** They used a **unidimensional** MFRM purely as a pruning knife (deleting `27.1%` of essays, including valid spiky profiles like `Row 6942`), yet **never applied MFRM's main benefit**—publishing raw unadjusted `(R1 + R2) / 2` averages instead of severity-adjusted **Fair Averages** despite finding `13` distinct rater severity strata, and never re-reporting post-filtering $\kappa$/QWK.
- **Arbitrary thresholds & circular validation (Researcher Degrees of Freedom):**
  - Neither cutoff is a mathematical law: `κ = 0.60` is a rule of thumb (and p. 12 miscites `Cohen, 1992` — a *statistical power* paper — instead of Cohen 1960 / Landis & Koch 1977), and `Infit ∈ [0.6, 1.4]` comes from generic Likert survey rules of thumb (Wright & Linacre, 1994; McNamara et al., 2019).
  - Shifting slightly to Linacre's own *"productive for measurement"* range `[0.5, 1.5]` would have passed all 26 raters immediately (the sole flagged rater was at `1.45`) and preserved far more essays, whereas high-stakes `[0.8, 1.2]` would have wiped out far more. Worse, Rasch guidance treats lower-tail overfit (`Infit < 0.6`) on individual essays as non-degrading, yet they pruned both tails blindly.
  - Iteratively deleting `27.1%` of rows that fail `[0.6, 1.4]` and then re-running MFRM to declare *"all remaining raters and texts now pass `[0.6, 1.4]`"* is **circular**, with zero sensitivity analysis across alternative thresholds.
- **Stronger alternatives they could have used instead (or alongside):**
  1. **Multidimensional Rasch (MIRT) / Bifactor model:** Allows per-trait strengths/weaknesses instead of forcing one single $\theta_e$, avoiding false pruning of spiky essays.
  2. **Ordinal / Linear Mixed-Effects Models (`CLMM` / `LMM` with crossed random effects) or Generalizability Theory (G-Theory):** Decomposes variance cleanly across essay, rater, and trait while **adjusting scores for rater harshness** without throwing away `27%` of the corpus.
  3. **Krippendorff's $\alpha$ (ordinal, sparse-rater native) per criterion:** Measures true reliability per trait across sparse raters without forcing cross-trait unidimensionality.
  4. **Ordinal Dawid-Skene / Latent-Truth Models (NLP crowdsourcing):** Down-weights noisy/biased raters rather than discarding hard essays.
  5. **Targeted 3rd-rater expert adjudication (`|R1 − R2| ≥ 2` only):** Transparent, preserves 100%-agreement spiky essays, and avoids model-imposed homogeneity.

### 2.2 Unadjusted Rater Severity Noise Baked Into Ground Truth
- All **`27 / 27` raters** were kept in `train.csv` (the 1 rater initially at `Infit = 1.45` dropped below `1.4` after pruning the 2,408 essays).
- MFRM found **13 distinct rater severity strata** (rater separation reliability `.99` = 99% of observed between-rater harshness variance is systematic, *not* rater agreement!): in our non-test raw pool (`n ≥ 100` essays), `rater_9` averaged `2.67` vs. `rater_19` at `3.46` (**`0.79`-point systematic gap**).
- Despite measuring this severity gap, the published CSVs still use **raw unadjusted `(R1 + R2) / 2`** averages rather than MFRM Fair Averages.

### 2.3 The `Grammar` Kappa Variance Paradox & Why QWK Must Be Primary
- **Rubric asymmetry:** `ELL_Rubrics.docx` gives `Grammar` only **6–10 words per band** (*"Minimal / Some / Many errors"*) vs. **15–31 words** for `Cohesion`, `Syntax`, `Vocabulary`, and `Phraseology` (integer `1–5` bands only—no `0.5` descriptors—plus minor spacing typos `inappropriatenes s`, `inappropri ately`, `capitalizatio n`).
- **The paradox (non-test raw pool `n = 6,316`):** `Grammar` has the **most `≥ 2`-pt disagreements (`8.61%`)**, the **widest spread (`Raw_Std = 0.897`, `Train_Std = 0.700`)**, and near-worst raw MAE (`0.665`), yet achieves the **highest QWK (`0.460` raw / `0.538` train)**—while narrow `Vocabulary` (`Raw_Std = 0.760`, best raw `MAE = 0.579`, fewest `≥ 2` diffs `5.49%`) has the **lowest QWK (`0.395` raw)**. QWK's chance-variance denominator (`0.897² / 0.760² ≈ 1.39×` larger for Grammar) inflates Grammar's QWK and depresses Vocabulary's.
- **Metric trap (5-fold CV on `train.csv`):** Predicting the constant training mean (`~3.0`) gets `CV_Mean_MAE = 0.447–0.553`, practically matching `train` human-vs-human `MAE = 0.441–0.538` (even beating human MAE on `Cohesion` and `Syntax`!), despite **`QWK = 0.000`** vs. `train` human `QWK = 0.493–0.538`. Always report **QWK primary + MAE secondary** per criterion, anchored between floor baselines and the **dual human ceiling** (Table 1 pre-adjudication $\kappa$ `0.518–0.599` + split-matched `Rater_1` vs. `Rater_2` QWK/MAE).

### 2.4 Halo Effect, Inter-Trait Overlap & Adjudication (`train.csv`, `n = 3,911`)
- `Overall` is rated independently (matches rounded mean of 6 traits only `67.4%` of the time; max gap `1.00` pt), yet human analytic pairs correlate strongly (`r = 0.639–0.735`, highest `Vocabulary ↔ Phraseology = 0.735`), and `34.2%` of `train` essays have a within-essay spread `≤ 0.5` (`9.4% ≥ 1.5`, only `12` essays at `2.0`, `0% ≥ 2.5`)—blending real student skill overlap, MFRM survivorship, and human halo.
- Even inside `train.csv`, `463 / 3,897` matched essays (`11.9%`) originally had a `|R1 − R2| ≥ 2` disagreement on at least one trait (`364` / `9.3%` had `final != (R1 + R2) / 2` after adjudication).

---

## 3. Raw CSV Artifacts & Metadata Quirks (Non-Test Raw Pool & `train.csv`)

- **35 zero-score rows (all 35 in train/excluded; 0 in sealed test):** `7` single-cell slips fixed and kept in `train.csv` (e.g. `Row 5342`), `5` partial slips dropped by MFRM (e.g. `Row 6719`), `13` both-raters-zero unscorable texts (blank/punctuation, Spanish, prompt copy, gibberish), and `10` one-sided borderline rejections.
- **Noisy PII flags & in-text redaction placeholders:** `Identifying_Info = 1` agreement in the non-test raw pool is only **`11.9%` (`16 / 135`)**—88% spotted by only 1 rater; `368` `train.csv` essays contain `Generic_Name` (plus `Generic_City`, `Generic_School`, `PROPER_NAME`, `LOCATION_NAME`, and tag typos like `PROEPR_NAME`)—check in error analysis whether LLMs penalize placeholders under `Conventions` or `Vocabulary`.
- **7 `train` pre/post-anonymization duplicate pairs:** Row 1 = un-anonymized, Row 2 = anonymized & re-rated. The authors' ID merge attached `text_id_kaggle` to Row 1, even though **Row 2 matches `train.csv` `7 / 7`**. For example, on `CC68BA9DCB2F` (`Rows 4949/4950`), re-rating the scrubbed essay across different rater pairs (`rater_3/6` → `rater_19/27`) shifted `Vocabulary` by **`1.0` full point** (`4.5 → 3.5`), and on `DD66EBC605D1` (`Rows 818/819`), `Grammar` shifted **`1.0` full point** (`2.5 → 3.5`).
- **Corrupt `num_words` column in `train.csv`:** Contains severe outliers (e.g. `9725E454418F` reports `2,611` words on a `152`-word essay; `BFB53ACD3DD5` reports `2,554` on `227` words). Always compute word counts directly from `full_text` (or verify against `num_words3`, whose `train` mean is `430.493`).
- **Minor paper-vs-CSV discrepancies:** Abstract typo says `29` prompts (Section 2.1 & `train.csv` have `44`); paper reports `26` raters (`27` rater IDs in CSV); shortest `train` essay is `14` whitespace words (`F69C85F4C3CA`) vs. paper's `17`.

---

## 4. Imbalance, Length Bias & Sampling Scope (`train.csv`, `n = 3,911`)

- **4-axis class imbalance in `train.csv`:** `73.7%` of targets sit in `2.5–3.5` (`Vocabulary = 1.0` has only **2** essays); `15.6×` prompt skew (`Summer projects` `19` vs. `Distance learning` `297`, `0.59`-pt Overall spread `2.871–3.463`; lowest Vocab on everyday school topic `Grades for extracurricular activities` `3.03`); `68.9%` in Grades 11–12 vs. `0.7%` (`26` essays) in Grade 9; `70.7%` Hispanic/Latino and `69.3%` economically disadvantaged.
- **Grade 8 > Grade 12 `Grammar` dip:** Grade 8 averages `3.166` on `Grammar` vs. Grade 12 at `2.901` (`-0.265` pts), consistent with strong ELLs exiting ELL status in higher grades plus later age-of-arrival (Birdsong, 2005).
- **Weak human length bias in `train.csv`:** Actual word-count correlation is only `r = 0.080` (`Grammar`) to `0.271` (`Vocabulary`); the longest `train.csv` essay (`3814F9116CD1`, `1,260` words) scored only `3.0` Overall / `3.5` Cohesion.
- **CAF scope caveat:** ELLIPSE intentionally measures **Complexity & Accuracy only** (no Fluency or pragmatic persuasiveness), so LLM prompts must anchor tightly to the rubric rather than grading argument persuasiveness.

---

## 5. Held-Out Test Confirmation (`N = 200`, Post-Preregistration)

- **Dual human ceiling on locked `N = 200` (`seed = 42`, `sha256 = b7e5c86d61b5`):** `Rater_1` vs. `Rater_2` `Macro QWK = 0.511`, `Macro MAE = 0.476` (vs. Paper Table 1 `Macro κ = 0.562`); floor baselines: Mean `QWK = 0.000 / MAE = 0.484`, Word-Count Ridge `QWK = 0.004`, TF-IDF Ridge `QWK = 0.360 / MAE = 0.401`.
- **Direct test-set confirmation of our MFRM critique:** Out-of-sample human rater harshness (computed strictly from `train.csv`) correlates significantly with held-out LLM signed residuals (`LLM − Human`) across all three conditions (`Full`: `Spearman ρ = +0.338, p = 9.54 × 10⁻⁷`; `Names-Only`: `ρ = +0.391, p = 9.94 × 10⁻⁹`; `Shuffled`: `ρ = +0.295, p = 2.17 × 10⁻⁵`).
- **Hidden PII-tag penalty confirmed:** Despite System Rule #5 instructing the LLM to ignore redaction tokens, `test` essays containing PII placeholders (`n = 23` vs. `n = 177` clean) receive a statistically significant extra `-0.21` penalty on `Conventions` (`Full p = 0.042`, `Names-Only p = 0.046`, `Shuffled p = 0.017`) while `Vocabulary` (`p = 0.56–0.89`) and essay length (`ρ = -0.044, p = 0.54`) show zero bias.
- *(Full experimental proofs, figures, and qualitative quote audits are documented in `analysis/02_rq1_results_and_error_analysis.ipynb` and `report/technical_report.pdf`.)*
