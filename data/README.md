# ELLIPSE Corpus — Dataset Guide & Audit

This directory stores the **ELLIPSE (English Language Learner Insight, Proficiency and Skills Evaluation) Corpus** locally in `data/raw/` (excluded from Git via `.gitignore`).

## 1. Source, License & Download

- **Repository:** https://github.com/scrosseye/ELLIPSE-Corpus
- **Preprint (free):** https://zenodo.org/records/11217937
- **License:** CC BY 4.0 (GitHub repo) / CC BY-NC-SA 4.0 (challenge brief) — non-commercial research use, with attribution.
- **Citation:**
  > Crossley, S. A., Tian, Y., Baffour, P., Franklin, A., Kim, Y., Morris, W., Benner, B., Picou, A., & Boser, U. (2023). Measuring second language proficiency using the English Language Learner Insight, Proficiency and Skills Evaluation (ELLIPSE) Corpus. *International Journal of Learner Corpus Research*, 9(2), 248–269.

Download and unpack all files flat into `data/raw/`:

```bash
uv run python scripts/download_data.py
```

---

## 2. Files in `data/raw/`

| File | Rows × Cols | Size | What It Contains | How to Use It |
|---|---:|---:|---|---|
| `ELLIPSE_Final_github_train.csv` | 3,911 × 26 | ~9.9 MB | Cleaned training essays, final scores (`1.0–5.0`), demographics, and text metrics | Dev / prompt tuning / few-shot examples / fine-tuning |
| `ELLIPSE_Final_github_test.csv` | 2,571 × 26 | ~6.4 MB | Cleaned held-out test essays, final scores (`1.0–5.0`), demographics, and text metrics | **Held-out evaluation split** (lock before experiments) |
| `ellipsis_raw_rater_scores_anon_all_essay.csv` | 8,890 × 21 | ~21.8 MB | Full pre-filtering pool with **separate integer scores (`0–5`) from Rater 1 and Rater 2** | **Human inter-rater reliability ceiling only** (do not train/score on it) |
| `ELL_Rubrics.docx` | 1 table (7×8) | ~17 KB | Official holistic + 6 analytic scoring rubrics (`1–5`) | Source of truth to encode into the JSON rubric |

---

## 3. Column Schema

### A. Final Splits (`ELLIPSE_Final_github_train.csv` & `ELLIPSE_Final_github_test.csv`)

| Column Group | Columns | Type / Range | Notes |
|---|---|---|---|
| **Identifiers & Text** | `text_id_kaggle`, `full_text` | string | 0 overlap between train & test; 0 duplicate essays across all 6,482 rows |
| **Targets (Analytic — 6 criteria)** | `Cohesion`, `Syntax`, `Vocabulary`, `Phraseology`, `Grammar`, `Conventions` | float (`1.0–5.0`, step `0.5`) | Primary scoring targets for this challenge |
| **Target (Holistic)** | `Overall` | float (`1.0–5.0`, step `0.5`) | Holistic proficiency score (included in corpus, not one of the 6 criteria) |
| **Prompt & Split** | `prompt`, `task`, `set` | string | **44 unique prompts** (all 44 appear in both train & test); `task` is always `"Independent"`; `set` is `"train"` or `"test"` |
| **Writer Demographics** | `grade`, `gender`, `race_ethnicity`, `SES` | categorical / int | Grades 8–12; `test.csv` has **1 missing `SES`**, `train.csv` has 0 nulls |
| **Text Statistics** | `num_words`, `num_words2`, `num_words3`, `num_sent`, `num_para`, `num_word_div_para`, `MTLD`, `TTR`, `Type`, `Token` | numeric | Lexical diversity (`MTLD`, `TTR`) and counts. **Warning:** `num_words` has corrupt outliers (see Section 4) |

### B. Raw Individual Rater File (`ellipsis_raw_rater_scores_anon_all_essay.csv`)

| Column | Type / Values | Meaning |
|---|---|---|
| `Filename` | string | Original internal essay filename from state testing |
| `text_id_kaggle` | string (6,482 non-null, **2,408 null**) | Populated **only** for essays that survived into the final 6,482-essay corpus |
| `Text` | string | Raw essay text |
| `Rater_1`, `Rater_2` | `rater_1` … `rater_27` | **Assignment slot**, not a person's name (see Section 4.1) |
| `Overall_1..Conventions_1` | int (`0–5`) | Individual integer scores from the essay's 1st assigned rater |
| `Overall_2..Conventions_2` | int (`0–5`) | Individual integer scores from the essay's 2nd assigned rater |
| `Identifying_Info_1`, `Identifying_Info_2` | binary (`0` or `1`) | Flag indicating whether each rater spotted personally identifying info (PII) in the essay (`63` flagged by Rater 1; `146` by Rater 2) |

---

## 4. Data Quality Audit & Notable Value Quirks

Directly inspecting all three CSVs surfaced several important quirks to account for before modeling and to document under **Threats to Validity / Error Analysis**:

### 4.1 Why `Rater_2` Contains Values Like `rater_3`, `rater_11`, `rater_27`
- The column headers **`Rater_1`** and **`Rater_2`** represent **evaluation slots** (*"first assigned rater"* and *"second assigned rater"*), **not** two fixed individuals.
- The cell values (`rater_1` through `rater_27`) are the **anonymized IDs of 27 distinct human raters** in the pool.
- Every essay is scored by **two different raters** (`Rater_1 == Rater_2` occurs **0 times**). The top rows of the CSV happen to be paired as `rater_1` and `rater_2`, which makes later rows like `Rater_2 = rater_3` look confusing at first glance in Excel—even though it simply means *"the second evaluator on this essay was person #3."*

### 4.2 `2,408` Missing `text_id_kaggle` Values & `10` Duplicate `Filename` Rows in Raw
- `8,890 − 2,408 = 6,482`: almost all rows with `text_id_kaggle = NaN` are the essays excluded from the final release during reliability / Many-Facet Rasch Measurement (MFRM) filtering.
- **Exception — 10 duplicate `Filename` pairs (pre- vs. post-anonymization):** 10 essays appear on **two consecutive rows** in the raw file. Checking the text diffs across **all 10 pairs** reveals why: row 1 is an earlier un-anonymized pass (containing real names/places like `John`, `Pablo`, `El Salvador`, `George Mason University`, `VCU`) rated by an earlier rater batch (`rater_2..rater_7`), while row 2 is the **PII-anonymized version** (`PROPER_NAME`, `LOCATION_NAME`, `SCHOOL_NAME`) sent through rating a second time. In **all 10 cases**, the corpus authors' ID-merge attached `text_id_kaggle` to row 1 and left row 2 blank (`NaN`)—even though **row 2's anonymized text and averaged scores match `train`/`test` 7-for-7** (e.g., `A559A96650EC` shifted by `1.5` points on Cohesion/Phraseology/Conventions purely from changing rater pairs!).

### 4.3 Score `0` Values in Raw (and 4 Adjudicated Survivors in Train)
- Between **18 and 31 rows per trait** in `raw` contain a score of **`0`** (missed/unscorable rating from one rater).
- Most were excluded from the final dataset, but **4 essays** where one rater gave `Overall = 0` while still rating other traits (e.g., `67E711AF87A2`: `Overall_1=0, Overall_2=3, Cohesion_1=3, Cohesion_2=3`) were **adjudicated and kept in `train.csv`** (none in `test.csv`).

### 4.4 Final Score = Average `(R1 + R2) / 2` (~98%) vs. Adjudicated (~2%)
- Across the `6,468` matched final essays, human pairs agreed within `≤ 1` point on **97.4%–99.7%** of essays.
- Roughly **0.6%–2.1%** of rows per trait (`40`–`136` essays) have `final_score != (R1 + R2) / 2` due to adjudication / MFRM adjustment when raters disagreed by `> 1` point.

### 4.5 In-Text PII Anonymization Placeholders (Including Typos!)
- Over **600 essays** contain manual PII-redaction placeholders inside `full_text`:
  - Most common: `Generic_Name` (2,046 occurrences), `Generic_City` (411), `Generic_School` (172), `STUDENT_NAME` (61), `LOCATION_NAME` (55), `PROPER_NAME` (53), `TEACHER_NAME` (27), `SCHOOL_NAME` (26).
  - Even includes annotator typos in redaction tags (`PROEPR_NAME`, `Genric_Name`, `Generic_Names`).
- **Implication for LLM scoring:** An LLM scorer may falsely penalize placeholders like `Generic_Name` under *Conventions* or *Vocabulary* unless handled/analyzed in error analysis.

### 4.6 Corrupt `num_words` Column in Final CSVs
- Some rows have badly inflated `num_words` values (e.g., essay `83495163981C` has `num_words = 2812`, while its actual text has only **113 words**, matching `num_words3 = 113` and `num_words2 = Token = 114`).
- **Rule:** Never rely on `num_words`; compute word counts directly from `full_text` (or verify against `num_words3`).

### 4.7 Score, Demographic & Prompt Distributions
- **Prompts:** **44 unique prompts** (note: some secondary summaries mention 29, but the released CSVs contain 44, all shared across train and test).
- **Central tendency (extreme rarity at ends):** ~72–76% of essays score in `2.5–3.5`. For example, in `Vocabulary` across all 6,482 essays, only **2 essays** score `1.0` and **18** score `1.5`, while **2,481 (38.3%)** score `3.0`.
- **Demographics:** Strongly concentrated in `Hispanic/Latino` (~71.5%), `Economically disadvantaged` (~69.5%), and Grades 11 (35.2%), 12 (34.1%), and 8 (25.1%) — Grade 9 has only **32 essays total** (0.5%).

---

## 5. Reference Benchmarks Computed Directly from the Raw Data

### A. Human Inter-Rater Reliability (`Rater_1` vs. `Rater_2`)

Single-rater vs. single-rater agreement computed directly from `ellipsis_raw_rater_scores_anon_all_essay.csv`:

| Criterion | Raw All (n = 8,890) QWK | Final Matched (n = 6,468) QWK | Test Split (n = 2,571) QWK | Test Split MAE | Test Exact Agreement | Test Adjacent (`≤ 1`) |
|---|---:|---:|---:|---:|---:|---:|
| *Overall (Holistic)* | 0.521 | 0.589 | 0.579 | 0.408 | 59.5% | 99.8% |
| **Cohesion** | 0.437 | 0.497 | **0.505** | **0.505** | 51.7% | 97.8% |
| **Syntax** | 0.442 | 0.511 | **0.501** | **0.485** | 53.7% | 97.8% |
| **Vocabulary** | 0.413 | 0.484 | **0.469** | **0.450** | 56.2% | 98.8% |
| **Phraseology** | 0.437 | 0.511 | **0.496** | **0.507** | 51.1% | 98.1% |
| **Grammar** | 0.475 | 0.532 | **0.522** | **0.518** | 50.6% | 97.7% |
| **Conventions** | 0.471 | 0.519 | **0.511** | **0.511** | 51.4% | 97.5% |

*Note: These are single-rater vs. single-rater metrics (`Rater_1` vs. `Rater_2`). Crossley et al. (2023) also reports pre-adjudication κ (~0.52–0.60) and reliability for averaged 2-rater scores—check both when framing the human ceiling.*

### B. Inter-Criterion Pearson Correlations (Final Corpus, n = 6,482)

Human analytic scores are strongly correlated (`r = 0.628` to `0.733`), with `Vocabulary ↔ Phraseology` (`0.733`) and `Syntax ↔ Phraseology` (`0.720`) highest, and `Cohesion ↔ Grammar` (`0.628`) lowest:

| Criterion | Cohesion | Syntax | Vocabulary | Phraseology | Grammar | Conventions |
|---|---:|---:|---:|---:|---:|---:|
| **Cohesion** | 1.000 | 0.691 | 0.663 | 0.682 | 0.628 | 0.659 |
| **Syntax** | 0.691 | 1.000 | 0.678 | 0.720 | 0.702 | 0.688 |
| **Vocabulary** | 0.663 | 0.678 | 1.000 | 0.733 | 0.651 | 0.656 |
| **Phraseology** | 0.682 | 0.720 | 0.733 | 1.000 | 0.713 | 0.660 |
| **Grammar** | 0.628 | 0.702 | 0.651 | 0.713 | 1.000 | 0.662 |
| **Conventions** | 0.659 | 0.688 | 0.656 | 0.660 | 0.662 | 1.000 |
