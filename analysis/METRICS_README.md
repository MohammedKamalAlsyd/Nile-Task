# Metrics & Statistical Tests Guide (Equations, Intuition & Where Used)

Quick reference for every evaluation metric, statistical test, reliability measure, and psychometric diagnostic used across `analysis/01_ellipse_data_audit.ipynb`, `analysis/02_rq1_results_and_error_analysis.ipynb`, `evaluation/analyze_results.py`, `evaluation/perturbation_test.py`, and `report/technical_report.pdf`.

## Quick Map: Where Each Metric Is Used in Our Experiment

| Metric / Test | Exact Role in Our Experiment | Headline Result |
|---|---|---|
| **QWK ($\kappa_w$)** | Primary metric for `H1a`, `H1b`, `H2`, baselines & human ceiling | `Full = 0.345`, `Names = 0.260`, `Shuf = 0.402`, `Human = 0.511` |
| **MAE & Signed Bias** | Secondary point-error & harshness check (`LLM − Human`) | `Full MAE = 0.745`, `Bias = -0.715` vs. `TF-IDF MAE = 0.401` |
| **Pearson $r$ & `Cal_QWK*`** | Unlocks `H1b` twist (ranking vs. harshness offset) & tests `H3` | `Full r = 0.632` (#1 on 6/6); `Cal_QWK* = 0.588` (> human) |
| **Paired Bootstrap (10k)** | 95% CIs for QWK/MAE/$r$ and paired differences (`H1a`, `H1b`, `H2`, `H3`) | `H1a ΔQWK = +0.085 [+0.068, +0.102]`; `H2 diff = +0.033 [+0.0001, +0.065]` |
| **Paired Wilcoxon + `r_rb`** | Tests paired essay errors (`H1a/H1b`) & target vs. spillover (`Break Conv`) | `H1a: p < 10⁻¹⁰, r_rb = -0.871`; `Perturb: p = 3.6×10⁻⁴, r_rb = +0.910` |
| **Holm-Bonferroni (`p_Holm`)** | Controls false positives across the 6 simultaneous trait Wilcoxon tests | All 6 `H1a` traits remain `p_Holm < 10⁻¹⁰` |
| **Spearman $\rho$** | Out-of-sample human rater-harshness attribution & length-bias audit | `Rater harshness ρ = +0.338 (p = 9.5e-7)`; `Length ρ = -0.044 (p = 0.54)` |
| **Mann-Whitney U** | Unpaired comparison: PII-tagged (`n=23`) vs. clean (`n=177`) test essays | Hidden `-0.21` PII penalty on `Conventions` (`p = 0.042`); `Vocab p = 0.56` |
| **`ICC(2,1)` & `Run_SD`** | Multi-run stochastic reliability (`n = 50, k = 3, T = 0.2`) | `Full` most stable (`ICC = 0.874, SD = 0.101`) vs. `Shuf (0.844, 0.125)` |
| **Halo $r$ & MTMM** | Checks whether LLM separates the 6 traits or collapses them | Halo amplified `0.65 → 0.80`; `Full` wins `3/6` MTMM (`Conv` CI > 0) |
| **Selectivity & Quotes** | Causal isolation (`Break Conventions`, `n=20`) & anti-hallucination audit | `3.36×` selectivity (`-1.025 / 0.305`); `88.9%` exact verbatim quotes |

---

## 1. Agreement, Accuracy & Calibration Metrics

### 1.1 Quadratic Weighted Kappa (QWK, $\kappa_w$) — *Primary Metric*
- **What it measures:** Chance-corrected ordinal agreement between two sets of discrete scores (e.g., LLM vs. Human, or Human Rater 1 vs. Human Rater 2), where **larger errors are penalized quadratically** (being off by `2.0` hurts `4×` more than being off by `1.0`).
- **Direction & Range:** **Higher is better ($\uparrow$)**; `1.0` = perfect agreement, `0.0` = no better than random chance / predicting a constant mean, `< 0` = worse than chance.
- **Equation** (on $K$ ordered score levels, e.g., $K = 9$ half-point bands `1.0, 1.5, ..., 5.0` mapped to integers `2..10`):
  $$\kappa_w = 1 - \frac{\sum_{i=1}^{K}\sum_{j=1}^{K} w_{ij}\, O_{ij}}{\sum_{i=1}^{K}\sum_{j=1}^{K} w_{ij}\, E_{ij}}, \qquad w_{ij} = \frac{(i - j)^2}{(K - 1)^2}$$
  where $O_{ij}$ is the observed fraction of essays with true score $i$ and predicted score $j$, and $E_{ij} = p_i q_j$ is the fraction expected purely by chance from the marginal distributions.
- **Key Equivalence (Why the Grammar Paradox & Calibration Confound happen):**
  $$\kappa_w = \frac{2\,\text{Cov}(y, \hat{y})}{\text{Var}(y) + \text{Var}(\hat{y}) + (\bar{y} - \bar{\hat{y}})^2}$$
  - **Denominator Variance Effect (*Grammar Paradox*):** Wider score variance ($\text{Var}(y) = \text{SD}^2$) makes the denominator larger, inflating QWK even when raw errors are worse (`Grammar SD = 0.897` vs. `Vocabulary SD = 0.760` $\Rightarrow 1.39\times$ variance ratio).
  - **Mean-Offset Penalty (*Harshness Confound*):** The squared bias term $(\bar{y} - \bar{\hat{y}})^2$ heavily penalizes a constant harshness shift (`-0.715` in `Full`), even when ranking ($\text{Cov}$) is strong.
- **How used in our experiment:**
  - **Notebook 01 (`train.csv`):** Established the dual human ceiling (`Train_Human_QWK = 0.493–0.538` vs. Paper Table 1 `0.518–0.593`) and uncovered the Grammar Paradox.
  - **Notebook 02 (`test.csv`, `N = 200`):** Primary confirmatory metric for **`H1a`** (`Full 0.345 > Names 0.260`), **`H1b`** (`Shuffled 0.402 > Full 0.345`—refuted on raw QWK), **`H2`** (`+0.097` detailed vs. `+0.064` Grammar), and floor baselines (`Mean 0.000`, `Word-Count 0.004`, `TF-IDF 0.360`).

### 1.2 Mean Absolute Error (MAE) — *Secondary Accuracy Metric*
- **What it measures:** Average absolute point gap between predicted and reference scores on the `1.0–5.0` scale.
- **Direction & Range:** **Lower is better ($\downarrow$)**; `0.0` = exact match on every essay.
- **Equation:**
  $$\text{MAE} = \frac{1}{N}\sum_{i=1}^{N} |\hat{y}_i - y_i|$$
- **Watch-Out (*MAE Trap*):** On ELLIPSE, `73.7%` of scores sit in `2.5–3.5`, so a dumb constant `3.0` predictor achieves `MAE = 0.484` (nearly matching human-vs-human `|R1 - R2| = 0.476`), despite `QWK = 0.000`. Never use MAE alone.
- **How used in our experiment:** Secondary metric in Table 1 (`Full = 0.745`, `Names = 0.924`, `Shuffled = 0.640` vs. `TF-IDF = 0.401`), Score-Band breakdown (`Low / Mid / High`), and the essay-level error vector fed into our Paired Wilcoxon tests.

### 1.3 Signed Bias (Harshness / Leniency Offset)
- **What it measures:** Systematic direction of error—negative means the LLM grades **harsher** (lower) than humans; positive means more **lenient**.
- **Direction:** Closer to **`0.0`** is better.
- **Equation:**
  $$\text{Bias} = \frac{1}{N}\sum_{i=1}^{N} (\hat{y}_i - y_i)$$
- **In our results:** `Full = -0.715`, `Names-Only = -0.912`, `Shuffled = -0.578`.

### 1.4 Pearson Correlation ($r$) — *Scale-Invariant Construct Ranking*
- **What it measures:** Linear rank/order agreement between LLM and human scores **completely immune to any constant harshness shift or scale compression**.
- **Direction & Range:** **Higher is better ($\uparrow$)**; `[-1, +1]`.
- **Equation:**
  $$r = \frac{\sum_{i=1}^{N} (\hat{y}_i - \bar{\hat{y}})(y_i - \bar{y})}{\sqrt{\sum_{i=1}^{N} (\hat{y}_i - \bar{\hat{y}})^2} \sqrt{\sum_{i=1}^{N} (y_i - \bar{y})^2}}$$
- **In our results:** Proved `Full (0.632) > Names-Only (0.626) > Shuffled (0.609)` across **6/6 criteria**, separating true construct ranking from the harshness-bias confound.

### 1.5 Exploratory Mean-Aligned QWK (`Cal_QWK*`)
- **What it measures:** Diagnostic upper-bound check asking *"what happens to QWK if we remove only the scalar harshness offset without changing any essay ranking?"*
- **Equation:**
  $$\hat{y}_i^{\text{cal}} = \text{snap}_{0.5}\!\left(\hat{y}_i - \text{Bias}\right), \qquad \text{Cal\_QWK}^* = \text{QWK}(y, \hat{y}^{\text{cal}})$$
- **Caveat:** Marked `*` (*exploratory / post-hoc*) because `Bias` is estimated on the same `N = 200` test essays; a production calibrator must fit this shift strictly on `train.csv`.

### 1.6 Spearman Rank Correlation ($\rho$)
- **What it measures:** Monotonic correlation on **ranked** values—robust to outliers and non-normal distributions.
- **Equation** (Pearson $r$ computed on ranks $R(x), R(y)$):
  $$\rho = \text{Pearson}\!\big(R(x), R(y)\big)$$
- **Where used:**
  - **Rater-Harshness Attribution:** Correlating out-of-sample `train.csv` human pair harshness vs. held-out test residuals (`LLM - Human`) $\Rightarrow \rho = +0.338, \; p = 9.54 \times 10^{-7}$.
  - **Length / Verbosity Bias:** Correlating essay word count vs. signed residuals $\Rightarrow \rho = -0.044, \; p = 0.54$ (no length bias).

---

## 2. Uncertainty & Statistical Hypothesis Tests

### 2.1 Paired Bootstrap 95% Confidence Interval (`10,000` Resamples)
- **What it measures:** Non-parametric uncertainty interval for QWK, MAE, Pearson $r$, or **paired differences** (e.g., $\Delta \text{QWK} = \text{QWK}_{\text{Full}} - \text{QWK}_{\text{Names}}$) without assuming normality.
- **How it works:** Draw $B = 10{,}000$ samples of size $N = 200$ *with replacement* using the **same essay indices** for both conditions on each resample $b$:
  $$\Delta^{(b)} = M(\hat{y}_A^{(b)}, y^{(b)}) - M(\hat{y}_B^{(b)}, y^{(b)}), \qquad \text{CI}_{95\%} = \big[Q_{0.025}(\Delta),\; Q_{0.975}(\Delta)\big]$$
- **Decision Rule:** If `0` lies strictly outside $\text{CI}_{95\%}$ (e.g., `H1a`: `[+0.068, +0.102]`), the difference is statistically significant at $\alpha = 0.05$.
- **How used in our experiment:**
  - **Notebook 01 (Cell 2c):** `400`-resample train-only bootstrap justified locking **`N = 200`** (first size with single-trait 95% QWK CI `< ±0.10`, i.e., `±0.099`).
  - **Notebook 02 (`evaluation/analyze_results.py`):** `10,000`-resample paired bootstrap produced every 95% CI in Tables 1–4 (`H1a`, `H1b`, `H2`, `H3`) and MTMM diagonal dominance margins (`Conventions` CI > 0).

### 2.2 Paired Wilcoxon Signed-Rank Test
- **What it measures:** Non-parametric paired test comparing two measurements taken on the **exact same essays** (preferred over a paired $t$-test because half-point essay errors `0.0, 0.5, 1.0, ...` are discrete and skewed, not Gaussian).
- **How it works:** Compute $d_i = x_{A,i} - x_{B,i}$ for all essays with $d_i \neq 0$, rank $|d_i|$ from $1$ to $n_{\text{nz}}$, and sum the ranks of positive ($W^+$) vs. negative ($W^-$) differences:
  $$W = \min(W^+, W^-), \qquad W^+ = \sum_{d_i > 0} \text{rank}(|d_i|), \quad W^- = \sum_{d_i < 0} \text{rank}(|d_i|)$$
- **Exactly how we used it in our experiment (2 places):**
  1. **Confirmatory Condition Comparison (`H1a` & `H1b`, `N = 200` essays, `evaluation/analyze_results.py`):**
     - For each essay $i \in \{1,\dots,200\}$ and criterion $c$ (e.g., `Cohesion`), we compute two absolute errors on that **same essay**:
       $$e_{\text{Full},i} = |\text{Full}_{i,c} - \text{Human}_{i,c}|, \qquad e_{\text{Names},i} = |\text{Names}_{i,c} - \text{Human}_{i,c}|$$
     - Example: on an essay where Human = `3.0`, Full = `2.5` ($e_{\text{Full}} = 0.5$) and Names = `2.0` ($e_{\text{Names}} = 1.0$), the paired difference is $d_i = 0.5 - 1.0 = -0.5$ (`Full` won by `0.5` pt).
     - We pass both length-200 error vectors to `scipy.stats.wilcoxon(e_full, e_names)` for each of the 6 criteria (plus the essay-level macro error).
     - **Result (`H1a`):** `Full` beat `Names-Only` on **6/6 criteria** (`p_Holm < 10⁻¹⁰`, macro `r_rb = -0.871`).
  2. **Causal Perturbation Selectivity (`Break Conventions`, `n = 20` essays, `evaluation/perturbation_test.py`):**
     - For each perturbed essay $i \in \{1,\dots,20\}$, we pair its **target drop** $a_i = \text{Orig\_Conv}_i - \text{Mod\_Conv}_i$ (mean `1.025`) against its **other-5 spillover drop** $b_i = \frac{1}{5}\sum_{c \neq \text{Conv}}(\text{Orig}_{i,c} - \text{Mod}_{i,c})$ (mean `0.305`) and run `scipy.stats.wilcoxon(a, b)`.
     - **Result:** **`p = 3.60 × 10⁻⁴`, `r_rb = +0.910`** — proving the Conventions drop significantly exceeds collateral spillover across the 20 essays.

### 2.3 Rank-Biserial Correlation ($r_{\text{rb}}$) — *Paired Effect Size*
- **What it measures:** Standardized effect size paired with the Wilcoxon test, answering *"how big is the practical win, not just is $p < 0.05$?"*
- **Range:** `[-1, +1]`; magnitudes `~0.1` small, `~0.3` medium, `≥ 0.5` large.
- **Equation:**
  $$r_{\text{rb}} = \frac{W^+ - W^-}{W^+ + W^-}$$
- **Sign Note:** Because we test $e_{\text{Full}} - e_{\text{Names}}$, **negative $r_{\text{rb}}$** (`-0.871` for `H1a`) means `Full` had *smaller error* than `Names-Only` on almost every non-tied essay! For `Break Conventions`, we test `target_drop - spillover_drop`, so **positive $r_{\text{rb}} = +0.910$** means the target drop cleanly exceeded spillover.

### 2.4 Holm-Bonferroni Multiple-Comparison Correction (`p_Holm`)
- **What it measures:** Controls the **Family-Wise Error Rate (FWER $\le 0.05$)** when running $m = 6$ simultaneous hypothesis tests (one per criterion)—without correction, testing 6 criteria inflates false-positive risk from `5%` to $1 - 0.95^6 = 26.5\%$.
- **Equation:** Sort the $m$ raw $p$-values $p_{(1)} \le p_{(2)} \le \dots \le p_{(m)}$, then adjust step-down:
  $$p_{(k)}^{\text{Holm}} = \min\!\Big(1,\; \max_{j \le k}\big[(m - j + 1)\, p_{(j)}\big]\Big)$$
- **Why Holm over plain Bonferroni?** Strictly more powerful (less conservative) while preserving the exact same FWER guarantee.
- **How used in our experiment:** Applied across the 6 per-criterion Wilcoxon $p$-values in Table 2 (`evaluation/analyze_results.py`, `holm_bonferroni(raw_ps)`). All 6 `Full vs. Names-Only` tests remained highly significant (`p_Holm < 10⁻¹⁰`) even after adjustment.

### 2.5 Mann-Whitney U Test (Two Independent Groups)
- **What it measures:** Non-parametric equivalent of the two-sample $t$-test comparing two **unpaired** groups of essays.
- **Equation:** Counts how often values in Group 1 exceed values in Group 2 via pooled ranks $R_1$:
  $$U_1 = R_1 - \frac{n_1(n_1 + 1)}{2}, \qquad U = \min(U_1,\; n_1 n_2 - U_1)$$
- **How used in our experiment (2 places in `evaluation/analyze_results.py`):**
  1. **PII Placeholder Penalty Audit:** Compared signed residuals (`LLM - Human`) on PII-tagged test essays (`n = 23`) vs. clean test essays (`n = 177`) $\Rightarrow$ confirmed a hidden **`-0.21` penalty on `Conventions`** (`p = 0.042` in `Full`, `0.046` in `Names-Only`, `0.017` in `Shuffled`), with **zero effect on `Vocabulary`** (`p = 0.56–0.89`).
  2. **Human Exact-Agreement vs. Disagreement Tiers:** Compared LLM absolute error on essay-traits where humans agreed (`|R1 - R2| = 0`) vs. disagreed (`|R1 - R2| ≥ 1`).

---

## 3. Reliability, Trait Separation & Faithfulness Metrics

### 3.1 Repeated-Run Stability (`Run_SD`, `Exact_%`, `Adj ≤ 0.5_%`, `ICC(2,1)`)
Evaluated on a stratified $n = 50$ essay subsample repeated $k = 3$ times at `temperature = 0.2` (following **Koo & Li, 2016**: $n \ge 30, k \ge 3$).
- **Within-Essay `Run_SD` ($\downarrow$):** Sample standard deviation across the $k = 3$ runs for each essay-criterion, averaged across all $50 \times 6 = 300$ pairs (`Full = 0.101`, `Shuffled = 0.125`).
- **`Pair_Exact_%` & `Pair_Adj ≤ 0.5_%` ($\uparrow$):** Share of the $3$ run pairs (`2–3`, `2–4`, `3–4`) across $300$ scores ($900$ total comparisons) agreeing exactly (`0.0`) or within `±0.5` (`Full = 76.9% exact / 99.8% adjacent`).
- **Intraclass Correlation Coefficient `ICC(2,1)` ($\uparrow$):** Two-way random-effects, single-measure, **absolute-agreement** reliability:
  $$\text{ICC}(2,1) = \frac{\text{MS}_R - \text{MS}_E}{\text{MS}_R + (k - 1)\,\text{MS}_E + \frac{k}{n}(\text{MS}_C - \text{MS}_E)}$$
  where $\text{MS}_R$ = between-essay mean square, $\text{MS}_C$ = between-run mean square, and $\text{MS}_E$ = residual error mean square. (`< 0.5` poor, `0.5–0.75` moderate, `0.75–0.90` good, `> 0.90` excellent; **`Full = 0.874`** vs. `Shuffled = 0.844`).

### 3.2 Halo Effect (`Mean_OffDiag_r`) & Within-Essay Spread (`max - min`)
- **Halo `r`:** Mean Pearson correlation across all $15$ distinct off-diagonal trait pairs ($c \neq c'$) within a scorer's own predictions:
  $$\text{Halo } r = \frac{1}{15}\sum_{1 \le i < j \le 6} r(\hat{y}_{\cdot,i},\, \hat{y}_{\cdot,j})$$
  Higher values indicate stronger halo collapse (`Human N=200 = 0.65`, `LLM Full = 0.80`).
- **Within-Essay Spread:** $\max_c s_{i,c} - \min_c s_{i,c}$ for essay $i$ (`90.6%` of `train.csv` essays sit $\le 1.0$).

### 3.3 MTMM Diagonal Dominance (Multi-Trait Multi-Method)
- **What it measures:** Discriminant validity—build the $6 \times 6$ cross-correlation matrix $M_{c, c'} = r(\text{LLM}_c,\, \text{Human}_{c'})$. Criterion $c$ **passes MTMM diagonal dominance** if the LLM's score for $c$ correlates **more strongly with Human $c$ than with any other Human criterion $c' \neq c$**:
  $$\text{Margin}_c = M_{c, c} - \max_{c' \neq c} M_{c, c'} > 0$$
- **In our results:** `Full` passes `3/6` point checks (`1/6` statistically significant CI > 0 on `Conventions`), ahead of `Names-Only` and `Shuffled` (`2/6`).

### 3.4 Causal Perturbation Selectivity (`Break Conventions`, $n = 20$)
- **What it measures:** Whether degrading *only* mechanics (stripping capitalization & punctuation) drops the **target** trait (`Conventions`) sharply while leaving the other 5 traits largely intact:
  $$\text{Selectivity} = \frac{|\overline{\Delta_{\text{target}}}|}{\frac{1}{5}\sum_{c \neq \text{target}} |\overline{\Delta_c}|}$$
- **In our results:** `|-1.025| / 0.305 = 3.36×` selectivity (Wilcoxon `p = 3.60 × 10⁻⁴`, `r_rb = +0.910`).

### 3.5 Quote Faithfulness (`Exact_%` & `Norm_%`)
- **What it measures:** Grounding / anti-hallucination audit checking whether each verbatim `quote` returned by the LLM actually appears as a substring of the original essay (`Exact` = character-for-character; `Norm` = whitespace/case/smart-quote normalized).
- **In our results:** `Full = 88.9%` exact (`90.8%` normalized).

---

## 4. Psychometric Audit Concepts (Crossley et al., 2023)

### 4.1 Many-Facet Rasch Model (MFRM) & Infit Mean-Square
- **What it models:** Decomposes the log-odds of receiving score category $k$ over $k-1$ into three additive facets:
  $$\ln\!\left(\frac{P_{erck}}{P_{erc(k-1)}}\right) = \theta_e - \beta_r - \delta_c - \tau_k$$
  where $\theta_e$ = single **unidimensional** essay proficiency, $\beta_r$ = rater severity, $\delta_c$ = criterion difficulty, and $\tau_k$ = rating-scale threshold.
- **Infit Mean-Square:** Information-weighted average of squared standardized residuals ($\mathbb{E}[\text{Infit}] = 1.0$). Crossley et al. pruned `2,408` essays (`27.1%`) outside **`Infit ∈ [0.6, 1.4]`**, which deleted `97.7%` of raw essays with cross-trait spread `≥ 2.0` (including 100%-agreed spiky essays like `Row 6942`), while publishing raw `(R1 + R2) / 2` averages without adjusting for the `13` rater severity strata (`0.79`-pt gap between `rater_9` and `rater_19`).
