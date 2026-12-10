# Modeling Landscape — Kaggle Winning Solutions & Discussion Insights

This folder holds our modeling notes, baselines, and scorer implementations. Before committing to a research question and building our scorer, this outline summarizes what worked (and what failed) in the **Kaggle *Feedback Prize – English Language Learning* (FB3)** competition—which used the **exact `3,911`-essay `ELLIPSE_Final_github_train.csv` split**—and maps those lessons to our challenge.

---

## 1. Competition Context vs. Our Challenge

| Aspect | Kaggle FB3 (2022) | Our Research Challenge |
|---|---|---|
| **Data** | `train.csv` (3,911 essays, 60% of ELLIPSE); no `prompt` or demographic columns provided | Full GitHub ELLIPSE (`3,911` train + `2,571` test + raw raters + `ELL_Rubrics.docx`) |
| **Targets** | Same 6 analytic criteria (`1.0–5.0`, step `0.5`) | Same 6 analytic criteria (`1.0–5.0`) |
| **Primary Metric** | **MCRMSE** (Mean Columnwise RMSE); 1st place achieved **~`0.433`** Private LB | **QWK** (primary) + **MAE** (secondary), bounded by mean baseline & human ceiling (`train` human `QWK ~0.49–0.54`; supervised DeBERTa benchmarks reach `QWK ~0.72`) |
| **Required Output** | 6 numeric predictions only (pure black-box regression) | JSON rubric-grounded `(score, confidence, verbatim quote)` per criterion + live demo on modified essays |

> **Citation note (Challenge Rules):** If we reuse any Kaggle trick (e.g., `MultilabelStratifiedKFold`, newline preservation, or SVR/Ridge stacking), we will cite the originating solution/discussion explicitly.

---

## 2. 1st-Place Solution Breakdown (`rohitsingh02` & Team — ~`0.433` MCRMSE)

- **Reference Repo:** [rohitsingh02/kaggle-feedback-english-language-learning-1st-place-solution](https://github.com/rohitsingh02/kaggle-feedback-english-language-learning-1st-place-solution)
- **Why it won:** Rather than relying on a single fancy architecture, 1st place combined **DeBERTa-v3 backbones**, **two-stage iterative pseudo-labeling** on unlabeled earlier Feedback Prize essays, and **column-wise weighted ensembling**:
  1. **Backbone & Framing:** Fine-tuned **DeBERTa-v3** (`large` and `base`) as a **joint 6-target regressor** using custom pooling heads (mean / attention / weighted-layer pooling) trained directly with column-wise MSE loss matching MCRMSE.
  2. **Two-Step Iterative Pseudo-Labeling (`train_first_step.sh` → `train_second_step.sh`):**
     - Because `3,911` training essays is small for large transformers, Stage 1 trained diverse fold models on ground-truth labels and predicted soft **pseudo-labels** on unlabeled essays from earlier Feedback Prize datasets (`FB1` / PERSUADE, saved as `pl_train.csv` / `fb3_pl_foldX.csv`).
     - Stage 2 **pretrained on pseudo-labeled essays** and then **fine-tuned on true ELLIPSE labels**, giving the biggest CV and LB jump.
  3. **Validation Strategy:** **`MultilabelStratifiedKFold`** across the 6 score columns so every fold preserved the joint target distribution.
  4. **Column-Wise Ensembling:** Instead of one global average across models, they optimized **separate model blending weights for each of the 6 criteria**, exploiting the fact that different backbones/poolings excel on different traits (e.g., `Conventions` vs. `Cohesion`).

---

## 3. Winning Patterns Across 2nd–5th Place Solutions

- **3rd Place (`amedprof` — ~24-model ensemble):**
  - Used per-criterion linear blending (including small negative weights) over a large diverse set of transformers.
  - **Key warning on pseudo-labeling:** Highlighted a **distribution shift** between `FB1` (native + ELL students, higher average scores) and `FB3` (ELL students only)—naive mixing of pseudo-labels hurt generalization unless strictly validated on local CV.
- **4th Place (`HAKUBISHIN3` / Shuhei Goda — Solo Gold):**
  - Popularized **explicit paragraph-break tokens** (replacing `\n\n` with special tokens like `[PARAGRAPH]`), because **DeBERTa-v3's SentencePiece tokenizer silently strips/collapses newline characters**, hiding paragraph boundaries that are critical for `Cohesion`.
- **Training Stabilizers Common Across Top Solutions:**
  - **LLRD (Layer-wise Learning Rate Decay):** Smaller learning rates on early layers to prevent catastrophic forgetting on small `N = 3,911`.
  - **AWP (Adversarial Weight Perturbation):** Injects adversarial weight noise during training to improve generalization and prevent overfitting to noisy human labels.
  - **Extended sequence length (`max_len > 512`):** Train essays reach `1,260` words (`~1,500+` tokens); truncating at 512 cuts off conclusions and degrades `Cohesion` and `Overall` judgment.

---

## 4. High-Signal Patterns from Kaggle Discussions & EDA

1. **Chris Deotte’s RAPIDS SVR / Ridge Embedding Trick:**
   - Extracting embeddings from fine-tuned (or even frozen) DeBERTa models and fitting **GPU SVR (`cuML`) / Ridge / LightGBM** on top was extremely fast, avoided small-data neural overfitting, and consistently boosted ensembles.
2. **Paragraph & Newline Preservation (`\n\n` → `[PARAGRAPH]`):**
   - Student essay formatting (paragraphing, line breaks, spacing) carries direct signal for `Cohesion` and `Conventions`—stripping newlines hurts performance.
3. **Topic Reconstruction via `BERTopic`:**
   - Kaggle withheld the `prompt` column, so top teams used `BERTopic` to cluster essays into latent prompts for stratified CV. *(Advantage for us: the GitHub ELLIPSE release includes the exact 44 `prompt` labels!)*
4. **Joint 6-Target Learning Beat 6 Separate Models (for Encoders):**
   - Because human scores correlate heavily (`r = 0.64–0.74` on `train.csv`), predicting all 6 traits simultaneously let models share representation signal—an interesting contrast to **RQ #2** (*one LLM call for all 6 criteria vs. six separate LLM scorers*).
5. **Post-Processing Rounding Trap (MCRMSE vs. QWK):**
   - Rounding predictions to `0.5` steps **hurt MCRMSE** (continuous expected values minimize squared error). However, for **QWK** (our primary metric!), mapping/rounding predictions cleanly onto the discrete `0.5` ordinal grid is required—so Kaggle's no-rounding rule does **not** carry over blindly to QWK.
6. **Public-to-Private LB Shakeup & Noise Floor:**
   - Because human labels have high irreducible rater noise (`train` `MAE ~0.44–0.54`, `13` MFRM rater severity strata), chasing tiny `0.001` public-LB gains led to overfitting—trusting clean CV and keeping models well-regularized won on Private LB.

---

## 5. Planned Takeaways for Our Modeling & Experimental Design `[Planned]`

- **Baselines (Step 3):**
  1. Required simple floor: **Training-mean predictor** (`QWK = 0.000`, `train` 5-fold CV `MAE ~0.45–0.55`).
  2. Optional interpretable reference baseline: **Ridge regression** on TF-IDF / text-length features (fast, zero GPU, inspired by Kaggle linear baselines).
- **LLM Scorer Design (Step 4):**
  - Preserve **exact paragraph breaks (`\n\n`)** and **never truncate** essays (max ~1,300 words easily fits inside any modern LLM context window).
  - Pre-register output granularity (`1–5` integer vs. `0.5` increments) and how repeated runs aggregate before QWK discretization.
  - Note the **halo / cross-trait trade-off** from Kaggle (joint prediction leverages `r = 0.64–0.74`, whereas independent calls test true criterion separation—directly relevant to RQ #2!).
- **If Choosing RQ #5 (Small Fine-Tuned Model / LoRA 1–3B):**
  - Apply Kaggle's small-data guardrails: `MultilabelStratifiedKFold`, strong regularization (LoRA dropout / LLRD / weight decay), full sequence length (`≥ 1,536` tokens), and strict evaluation on held-out `test.csv`.
