# ELLIPSE Corpus — Dataset Guide & Train-Only Reference Benchmarks

This directory stores the **ELLIPSE (English Language Learner Insight, Proficiency and Skills Evaluation) Corpus** locally in `data/raw/` (excluded from Git via `.gitignore`).

> **Anti-Leakage Policy:** `ELLIPSE_Final_github_test.csv` (`2,571` essays) is kept **strictly sealed** prior to committing `PREREGISTRATION.md`. All statistics and benchmarks below are computed strictly on `ELLIPSE_Final_github_train.csv` (`3,911` essays) and non-test rows of the raw rater file (`6,316` rows = `train` + `excluded`); `test.csv` was checked only for `0` ID overlap (`usecols=["text_id_kaggle"]`).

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
| `ELLIPSE_Final_github_train.csv` | 3,911 × 26 | ~9.9 MB | Cleaned training essays, final scores (`1.0–5.0`), demographics, and text metrics | EDA / prompt tuning / few-shot examples / 5-fold CV / fine-tuning |
| `ELLIPSE_Final_github_test.csv` | 2,571 × 26 | ~6.4 MB | Password-protected (`ellipse_test`) held-out evaluation essays & scores | **Strictly sealed held-out evaluation split** (touch only *after* committing `PREREGISTRATION.md`) |
| `ellipsis_raw_rater_scores_anon_all_essay.csv` | 8,890 × 21 | ~21.8 MB | Pre-filtering pool (`ellipse_raw_data`) with separate integer scores (`0–5`) from Rater 1 & Rater 2 | Human inter-rater ceiling & post-hoc error attribution (mask `test` IDs during EDA!) |
| `ELL_Rubrics.docx` | 1 table (7×8) | ~17 KB | Official holistic + 6 analytic scoring rubrics (`1–5` integers) | Source of truth to encode into `rubric/ellipse_rubric.json` |

---

## 3. Column Schema

### A. Final Splits (`ELLIPSE_Final_github_train.csv` & `ELLIPSE_Final_github_test.csv`)

| Column Group | Columns | Type / Range | Notes |
|---|---|---|---|
| **Identifiers & Text** | `text_id_kaggle`, `full_text` | string | `0` ID overlap between train & test; `0` duplicate essays and `0` nulls in `train.csv` |
| **Targets (Analytic — 6 criteria)** | `Cohesion`, `Syntax`, `Vocabulary`, `Phraseology`, `Grammar`, `Conventions` | float (`1.0–5.0`, step `0.5`) | Primary scoring targets for this challenge |
| **Target (Holistic)** | `Overall` | float (`1.0–5.0`, step `0.5`) | Holistic proficiency score (rated independently, not one of the 6 criteria) |
| **Prompt & Split** | `prompt`, `task`, `set` | string | **44 unique prompts** in `train.csv`; `task` is always `"Independent"`; `set` is `"train"` or `"test"` |
| **Writer Demographics** | `grade`, `gender`, `race_ethnicity`, `SES` | categorical / int | Grades 8–12 (`0` nulls in `train.csv`) |
| **Text Statistics** | `num_words`, `num_words2`, `num_words3`, `num_sent`, `num_para`, `num_word_div_para`, `MTLD`, `TTR`, `Type`, `Token` | numeric | Lexical diversity (`MTLD`, `TTR`) and counts. **Warning:** `num_words` has corrupt outliers (always compute word count from `full_text`) |

### B. Raw Individual Rater File (`ellipsis_raw_rater_scores_anon_all_essay.csv`)

| Column | Type / Values | Meaning |
|---|---|---|
| `Filename` | string | Original internal essay filename from state testing |
| `text_id_kaggle` | string | Populated only for essays kept after MFRM filtering (excluded rows are `NaN`) |
| `Text` | string | Raw essay text |
| `Rater_1`, `Rater_2` | `rater_1` … `rater_27` | **Assignment slot** (*first* / *second* judge on that essay), not two fixed people (`Rater_1 == Rater_2` never occurs) |
| `Overall_1..Conventions_1` | int (`0–5`) | Individual integer scores from the 1st assigned rater |
| `Overall_2..Conventions_2` | int (`0–5`) | Individual integer scores from the 2nd assigned rater |
| `Identifying_Info_1`, `Identifying_Info_2` | binary (`0` or `1`) | Flag indicating whether each rater spotted PII (`11.9%` agreement in non-test raw pool) |

---

## 4. Key Data Hygiene Notes (Verified on `train.csv` + Non-Test Raw Pool)

See `analysis/findings.md` and `analysis/01_ellipse_data_audit.ipynb` for full forensic evidence. Key operational guardrails:
1. **Always read `text_id_kaggle` as `str`** (`dtype={"text_id_kaggle": str}`) so hex IDs are never parsed as numbers.
2. **Never trust `num_words`:** Corrupt outliers exist in `train.csv` (e.g., `9725E454418F` reports `2,611` words on a `152`-word essay). Compute word count directly from `full_text` (or cross-check `num_words3`).
3. **Resolve duplicate `Filename` pairs via Row 2:** `7` `train` essays appear twice consecutively in `raw` (Row 1 = un-anonymized pass with `text_id_kaggle`; Row 2 = anonymized pass with `NaN` ID whose scores match `train.csv` `7/7`).
4. **Watch PII redaction tags:** `368` `train.csv` essays contain `Generic_Name` (plus `Generic_City`, `PROPER_NAME`, `LOCATION_NAME`, and tag typos like `PROEPR_NAME`).
5. **Central tendency & skew:** `73.7%` of `train.csv` scores fall in `2.5–3.5` (`Vocabulary = 1.0` has only `2` essays), prompts vary `15.6×` (`19` to `297`), and `68.9%` of essays come from Grades 11–12 (`Grade 9` has only `26` essays).

---

## 5. Train-Only Reference Benchmarks (`test.csv` Sealed)

### A. Human Inter-Rater Reliability (`Rater_1` vs. `Rater_2`) & 5-Fold CV Floor

Computed strictly on `train.csv` (`3,897 / 3,911` matched by ID) and the non-test raw pool (`6,316` rows = `train` + `excluded`):

| Criterion | Paper Table 1 Pre-Adj $\kappa$ | Non-Test Raw (n = 6,316) QWK | Train Matched (n = 3,897) QWK | Train Human MAE | Train 5-Fold CV Mean MAE (`QWK = 0`) | Train 5-Fold CV WC QWK |
|---|---:|---:|---:|---:|---:|---:|
| **Cohesion** | 0.562 | 0.416 | **0.493** | **0.538** | 0.521 | 0.054 |
| **Syntax** | 0.559 | 0.423 | **0.518** | **0.493** | 0.486 | 0.010 |
| **Vocabulary** | 0.518 | 0.395 | **0.494** | **0.441** | 0.447 | 0.178 |
| **Phraseology** | 0.561 | 0.418 | **0.520** | **0.498** | 0.512 | 0.062 |
| **Grammar** | 0.593 | 0.460 | **0.538** | **0.525** | 0.553 | -0.003 |
| **Conventions** | 0.580 | 0.458 | **0.524** | **0.510** | 0.518 | 0.003 |

*Held-out `test.csv` (`n = 2,571`) floor baselines and human ceiling will be computed strictly after `PREREGISTRATION.md` is committed.*

### B. Inter-Criterion Pearson Correlations (`train.csv`, `n = 3,911`)

Human analytic scores in `train.csv` correlate between `r = 0.639` (`Cohesion ↔ Grammar`) and `r = 0.735` (`Vocabulary ↔ Phraseology`), serving as our reference baseline against LLM Halo Effect.
