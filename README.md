# Criterion-Level Essay Scoring on the ELLIPSE Corpus

Controlled research investigation of AI-based analytic essay scoring against the ELLIPSE rubric across six criteria (`cohesion`, `syntax`, `vocabulary`, `phraseology`, `grammar`, `conventions`).

## Project Structure

```text
.
├── data/
│   ├── README.md           # Dataset provenance & attribution
│   └── raw/                # Downloaded corpus CSVs & rubric (gitignored)
├── scripts/
│   └── download_data.py    # Downloads & extracts ELLIPSE corpus + rubric
├── .env.example            # Template for API keys (copy to .env)
├── .gitignore
├── .python-version
├── pyproject.toml          # Project dependencies (managed with uv)
├── uv.lock                 # Locked dependency versions for reproducibility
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
