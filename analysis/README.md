# Analysis Plan & Findings Roadmap

This folder holds our exploratory data audit of the **ELLIPSE Corpus** (Crossley et al., 2023) before locking our pre-registration and running LLM scoring experiments:

- **`01_ellipse_data_audit.ipynb`** — Executed data audit, charts, and bias analysis.
- **`ellipsis_raw_audit.xlsx`** — Color-highlighted inspection workbook for raw anomalies (`Info`, `PII_Flagged`, `Duplicate_Pairs`, `Zero_Scores`, `All_Raw_Rows`).

Below is the structured list of topics currently covered and **new findings/checks from the paper & rubric** queued to be added once reading is complete.

---

## 1. Topics Currently Covered in `01_ellipse_data_audit.ipynb` `[Done]`

1. **Corpus Creation Overview:** 4-stage pipeline (`~600,000` state essays → `8,890` ELL candidates → MFRM pruning → `6,482` final essays: `3,911` train / `2,571` test).
2. **MFRM Selection & Rater Severity:** `Rater_1`/`Rater_2` slots vs. 27 rater IDs; `0.79`-pt harshness gap (`rater_9` vs. `rater_19`); exclusion rates (`15.8%–43.8%`); `100%` exclusion at `sum_diff ≥ 10`; case studies (`Row 5342` kept vs. `Row 6719` & `Row 6942` excluded).
3. **Score Distributions & Metric Choice:** ~74% central tendency in `2.5–3.5`; why mean-baseline MAE (`0.44–0.52`) matches human-vs-human MAE despite `QWK = 0.000`, making **QWK** the primary metric.
4. **Inter-Trait Correlations & Halo Effect:** `Overall` rated independently (`68.2%` match to mean of 6 traits); high human collinearity (`r = 0.628–0.733`); within-essay spread (`34.4% ≤ 0.5`, `0% ≥ 2.5`).
5. **Raw Data Artifacts:** 4 categories of `Zero_Scores` (`35` rows), noisy `Identifying_Info` (`11.2%` agreement) + post-scoring PII scrubbing (`Generic_Name`, typos), `10` pre/post-anonymization `Duplicate_Pairs` (including `Pair_10`'s `1.5`-pt rater-severity drop), and corrupted `num_words`.
6. **Length, Prompts, Demographics & Rubric Scale:** Weak length correlation (`r = 0.080–0.271`), Grade 12 dip, `44` shared prompts, demographic skew (`71.5%` Hispanic, `69.5%` low-SES), and integer `1–5` rubric vs. `0.5` labels.

---

## 2. New Topics & Findings to Add `[Planned — Collecting While Reading]`

### A. The `Grammar` Paradox (Rubric Vagueness + Kappa Variance Effect)
- **Shortest, most vague rubric column:** Every band in `Grammar` is only **6–9 words** (*"few or no errors"* → *"Minimal"* → *"Some"* → *"Many"* → *"throughout"*) with no concrete rules or error thresholds—unlike detailed `Phraseology` (*idioms, collocations, lexical bundles*) or `Cohesion`.
- **Kappa Variance Paradox in raw data (`n = 8,890`):**
  - As expected from its vague rubric, `Grammar` actually has the **highest score variance** (`raw std = 0.862`, `final std = 0.689`), the **worst raw MAE (`0.622`)**, and the **most `|R1 − R2| ≥ 2` disagreements (`604` essays / `6.8%`)**.
  - Yet `Grammar` shows the **highest QWK (`0.475` raw / `0.522` test)** while `Vocabulary`—which has the **lowest raw MAE (`0.542`)** and **fewest `≥ 2` disagreements (`377` / `4.2%`)**—has the **lowest QWK (`0.413` raw / `0.469` test)**.
  - **Why:** QWK divides disagreement by chance-expected variance; `Grammar`'s wider spread (`0.862² / 0.735² ≈ 1.38×` larger denominator than `Vocabulary`) inflates its QWK, while `Vocabulary`'s tight clustering around `3.0` depresses its QWK.
  - **Effect of adjudication + MFRM:** Drops `Grammar` MAE from `0.622` (raw) to `0.518` (test) and `std` from `0.862` to `0.689`.
- **Why `Grammar` stays uncorrelated with essay length (`r = 0.080`):** Two opposite forces cancel out—longer essays create more opportunities for mistakes, but stronger writers write longer essays and trained raters judge *error density/rate* rather than raw error count.
- **Experimental implication:** Always report **both QWK and MAE** per criterion (never QWK alone), and watch whether full-rubric prompting (e.g., RQ #1) helps detailed traits (`Phraseology`, `Cohesion`) more than vague `Grammar`.

### B. Exact MFRM Pruning Rule, Survivorship Bias & Dual Ceiling (Crossley et al., 2023, pp. 12–14)
- **What MFRM is:** A psychometric model that separates each score into 3 independent "facets" — **essay ability**, **rater harshness**, and **criterion difficulty** — and flags unexpected ratings using an **`Infit`** consistency statistic (ideal = `1.0`).
- **Two-tailed `Infit` cutoff (`[0.6, 1.4]` via Facets v3.83):**
  - `Infit > 1.4` removes noisy/spiky essays (`>40%` excess variation, e.g., `Row 6719`, `Row 6942`).
  - `Infit < 0.6` removes overly flat/non-independent ratings (explaining why even some low-disagreement essays were excluded).
- **Selective-filtering / survivorship bias & unidimensionality flaw:** Two MFRM iterations dropped **2,408 essays (27% of the raw pool)** (`8,890 → 6,482`), making the final dataset cleaner and more homogeneous across traits than real-world classroom essays. Because MFRM assumes one underlying ability $\theta_e$ per essay, it unfairly pruned valid, high-signal **"spiky" essays** where raters agreed 100% (e.g., `Row 6942`: `Cohesion = 4` vs. `Grammar/Conventions = 2`)—removing exactly the examples that best teach/test cross-criterion separation and creating a domain gap on deliberately modified essays.
- **Published MFRM strata, rater inclusion & unadjusted labels:** Essays `0.94` (`4` strata); Scales `1.00` (`14` strata — hardest = `Syntax` `3.04`, easiest = `Vocabulary` `3.24`); **Raters `0.99` (`13` severity strata, `−1.21` to `+1.67`)**. Critically, high rater strata/reliability means **13 statistically distinct harshness levels** (not agreement!). All **27/27 raters were kept** (none removed—pruning the 2,408 texts pulled the one `1.45`-infit rater below `1.4`), yet the published labels still use **raw unadjusted averages `(R1 + R2) / 2`** instead of severity-adjusted MFRM Fair Averages, leaving rater-harshness noise inside the ground truth.
- **Dual Human Ceiling comparison:** Show **published pre-adjudication Cohen’s $\kappa$** (Table 1, p. 12: `0.518–0.599`, all `< 0.60`, never re-reported post-filtering!) side by side with **test-split `Rater_1` vs. `Rater_2` QWK & MAE** computed directly from the raw CSV.

### C. Data Collection, Multi-Axis Class Imbalance & Sampling Biases (Crossley et al., 2023, pp. 3–9, 14–22)
- **Multi-axis class & sampling imbalance (4 dimensions):**
  1. **Target score classes:** Severe central clustering (~74% in `2.5–3.5`), extreme rarity at tails (`Vocabulary = 1.0` has only `2` essays; `Grammar = 1.0` has `9`; `5.0` has `28–56` per trait).
  2. **Prompt classes (13× imbalance):** `Distance learning` (`n = 489`) vs. `Summer projects` (`n = 38`, mean `147.3`, SD `110.7`), driven by test-administration frequency (top 10 prompts are all Grades 9–12; smallest are mostly Grade 8–only) with a `0.56`-pt score spread (`2.905` to `3.466`). Note: familiar school topics (`Grades for extracurricular activities`, `Cell phones at school`) actually had the *lowest* `Vocabulary` means (`3.01–3.05`) because everyday school words are basic vocabulary.
  3. **Grade classes:** Grades 11–12 account for `69.3%`, Grade 8 is `25.1%`, Grade 10 is `5.1%`, and Grade 9 is only **`0.5%`** (`32` essays).
  4. **Demographic classes:** `71.5%` Hispanic/Latino vs. `<1%` Native/Multiracial; `69.5%` economically disadvantaged (external-validity/generalization scope limit for university/adult EFL, though internal human-scoring SES gap is negligible: `3.092` vs. `3.133`, `d = +0.065` — still worth checking LLM SES/dialect fairness!); `56.1%` Male vs. `43.9%` Female.
  *Action:* Stratify any evaluation/dev subsample by score band & prompt, and aggregate tail score bands (Low `≤ 2.0`, Mid `2.5–3.5`, High `≥ 4.0`) for stable bootstrap CIs.
- **Binary state ELL label bias:** Relies solely on state `Yes/No` administrative flags (inconsistent state entry/exit cutoffs; mixes 6-month newcomers with near-native bilinguals; no L1 or years-in-U.S. metadata; drops strong ELLs as they test out in higher grades).
- **≥ 75% English spelling pre-filter:** Silently clips the lowest-proficiency beginners before human scoring, contributing to the scarcity of `1.0–1.5` scores.
- **Grade 8 > Grade 12 Grammar effect:** Document both hypotheses—ELL exit selection *and* the authors' **higher age-of-arrival** hypothesis (Birdsong, 2005, p. 22).
- **CAF scope (Complexity & Accuracy only):** ELLIPSE intentionally excludes *Fluency* and *pragmatic/communicative context* (argument persuasiveness, social tone). Flag the risk that LLMs default to grading argument quality unless anchored tightly to the rubric.
- **Rater pool & blind-rating demographic check (pp. 11–12, 17):** 24/26 raters were Applied Linguistics students at one university (only 2 held completed Master’s degrees); essays were rated blind without student metadata after 50+ min of Implicit Bias training, and overall demographic score gaps were negligible (`d < 0.20`, $\eta^2 < 0.01$). However, rater demographics are skewed (`81%` female, `50%` White vs. students `72%` Hispanic), rater IDs lack individual demographic labels (preventing direct same-gender/race checks), and essay text itself can leak **proxy cues** (L1 Spanish words, country/immigration mentions).
- **Contamination & paper-vs-CSV notes:** 60% of the final corpus (`train.csv`) was published on Kaggle in 2022 → evaluate on password-protected `test.csv`. Also log minor paper-vs-CSV discrepancies (`29` abstract typo vs. `44` actual prompts; `26` reported raters vs. `27` CSV IDs; `num_words3` matches paper mean `427.793`).

### D. Rubric Structure & Automated Human-Label Sanity Checks
Analyze `ELL_Rubrics.docx` overlaps (`Vocabulary ↔ Phraseology` = single words vs. multi-word chunks; `Grammar ↔ Syntax` blur; `Conventions` = mechanics + distraction level; spacing typos to clean during JSON encoding) and run **5 sanity checks** on `train.csv` / `test.csv`:
1. **Logical `Overall` bounds:** Any essay where `Overall > max(6 traits)` or `Overall < min(6 traits)`.
2. **`Conventions` vs. objective mechanics:** High `Conventions` (`≥ 4.5`) with heavy spelling/capitalization/punctuation errors, or `≤ 1.5` with clean mechanics.
3. **`Cohesion` vs. organization:** Single-paragraph walls of text (`num_para == 1`) or minimal connectives scoring `Cohesion ≥ 4.5`.
4. **`Vocabulary` vs. lexical diversity:** High `Vocabulary` (`≥ 4.5`) paired with very low `MTLD` / unique word count (`Type`).
5. **Surviving high-disagreement pairs:** Audit the ~1–2% of kept essays where raw `|R1 − R2| ≥ 2` or `final != (R1 + R2) / 2`.

### E. Statistical Audit of Crossley et al. Section 2.2.3 (p. 17) — Re-Checked on CSV
Re-computing the paper's demographic tests directly on `n = 6,482` reveals 5 statistical/reporting issues (useful lessons for our own rigor):
1. **Self-contradiction / typo on Grade × `Grammar`:** Paper calls `partial η² < .01` *"no meaningful effect"* for race, then calls Grade × `Grammar` *"a small effect (`partial η² < .01`)"*. Actual CSV value is **`η² = 0.0229`** (`> .01`; Grade 8 `3.165` vs. Grade 12 `2.898`, `+0.267`-pt gap). Also Race × `Syntax` is **`η² = 0.0109`** (`> .01`).
2. **Inaccurate *"significant across all scales"* claim:** On the actual CSV, `Grammar` is **not significant** for gender (`t = +0.66, p = 0.510`) or SES (`t = +1.05, p = 0.294`).
3. **Missing exact stats & multiple-testing correction:** 28 univariate tests run with zero exact `t`/`F`/`p`/effect-size values reported and no Holm/Bonferroni correction (under Bonferroni `α ≈ 0.0018`, none of the 7 SES tests survive).
4. **Parametric assumptions + extreme imbalance:** Treating 9 discrete ordinal score bands as "normally distributed" without normality checks and running 1-way ANOVAs across `200×` (race: `4,635` vs. `23`) and `71×` (grade: `2,280` vs. `32`) group imbalances instead of Welch/Kruskal-Wallis/bootstrap.
5. **Uncontrolled confounding:** Univariate grade ANOVA ignores that Grade 8 and Grade 12 wrote **different prompts** and faced raters with a `0.79`-pt harshness spread.
