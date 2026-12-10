# Criterion-Level Essay Scoring on the ELLIPSE Corpus

Controlled research investigation of AI-based analytic essay scoring against the ELLIPSE rubric across six criteria (`cohesion`, `syntax`, `vocabulary`, `phraseology`, `grammar`, `conventions`).

## Project Structure

```text
.
├── analysis/
│   ├── 01_ellipse_data_audit.ipynb  # Executed train-only audit, test.csv sealed (19 cells, 4 figures)
│   └── findings.md                  # Verified findings & paper critiques (for report & slides)
├── data/
│   ├── README.md                    # Dataset provenance, schema & benchmarks
│   └── raw/                         # Downloaded corpus CSVs & rubric (gitignored)
├── evaluation/
│   ├── README.md                    # Statistical proof protocols & master project To-Do list
│   ├── data_split.py                # Deterministic stratified N=200 split & clean raw-rater lookup
│   └── run_experiment.py            # Floor baselines, human ceiling & resumable Gemini runner
├── model/
│   ├── README.md                    # Scorer architecture & Kaggle FB3 benchmark notes
│   ├── schemas.py                   # Pydantic JSON schemas & shared RQ #1 constants
│   └── scorer.py                    # Functional Gemini scorer (prompts, caching, pacing)
├── rubric/
│   └── ellipse_rubric.json          # Clean JSON rubric + deterministic RQ #1 shuffled map
├── scripts/
│   ├── download_data.py             # Downloads & extracts ELLIPSE corpus + rubric
│   └── build_rubric.py              # Parses ELL_Rubrics.docx into rubric/ellipse_rubric.json
├── utils/
│   ├── text_utils.py                # Shared score snapping, quote-match & input guardrails
│   └── viz.py                       # Reusable plotting & BeautifulTable helpers
├── PREREGISTRATION.md               # Pre-registered RQ #1 hypotheses, design & refutation rules
├── .env.example                     # Template for API keys (copy to .env)
├── .gitignore
├── .python-version
├── pyproject.toml                   # Project dependencies (managed with uv)
├── uv.lock                          # Locked dependency versions for reproducibility
└── README.md
```

## Setup

Install dependencies with [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

## Download Dataset

```bash
uv run python scripts/download_data.py
```

Pass `--force` to delete and re-clone from scratch.

## Dataset Attribution

This project uses the **ELLIPSE Corpus** ([scrosseye/ELLIPSE-Corpus](https://github.com/scrosseye/ELLIPSE-Corpus)):

> Crossley, S. A., Tian, Y., Baffour, P., Franklin, A., Kim, Y., Morris, W., Benner, B., Picou, A., & Boser, U. (2023). Measuring second language proficiency using the English Language Learner Insight, Proficiency and Skills Evaluation (ELLIPSE) Corpus. *International Journal of Learner Corpus Research*, 9(2), 248–269.
