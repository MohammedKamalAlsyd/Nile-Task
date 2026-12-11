# Declaration of AI Tools Used

- **Candidate:** Mohammed Kamal
- **Challenge:** CIS-AI-MER-01 — One-Week Take-Home Research Challenge (*Criterion-Level Essay Scoring*)
- **Date:** December 2026

In accordance with the challenge rules (*"Prior work and AI assistants: allowed, but cite any reused method or code and declare any AI coding assistants; you must be able to explain every line"*), below is a complete, transparent declaration of all AI tools used during this project.

---

## 1. Experimental Model Under Study (Scored Artifacts)

| Model | Provider / Tier | Exact Role |
|---|---|---|
| **`gemini-3.5-flash-lite`** | Google AI Studio Free Tier (`$0`, no credit card) | The sole LLM evaluated across all pre-registered RQ #1 experimental conditions (`full`, `names_only`, `shuffled`; `1,050` cached primary & stability calls), the controlled `Conventions` perturbation check (`20` cached calls), and the live Streamlit interview demo (`demo/app.py`). |

---

## 2. AI Coding & Research Assistant

| Tool | Parts of the Work Where Used | Human Oversight & Verification |
|---|---|---|
| **Antigravity (Google DeepMind coding assistant)** | 1. **Data audit & EDA scaffolding:** Drafting modular Python plotting/table helpers (`utils/viz.py`) and structuring `analysis/01_ellipse_data_audit.ipynb`.<br>2. **Experimental implementation & refactoring:** Drafting Pydantic schemas (`model/schemas.py`), Gemini API scorer (`model/scorer.py`), stratified split/runner (`evaluation/data_split.py`, `evaluation/run_experiment.py`), statistical test suite (`evaluation/analyze_results.py`, `evaluation/perturbation_test.py`), one-command reproduction (`reproduce.py`), and Streamlit live demo (`demo/app.py`).<br>3. **Debugging & static verification:** Resolving Pylance/Pyright type diagnostics (`0` errors repo-wide), `difflib` `autojunk` diff alignment, Streamlit widget state persistence, and transient `503` backoff.<br>4. **Writing & typesetting support:** Proofreading prose, organizing LaTeX formatting (`report/technical_report.tex`), and checking citation metadata via web lookup. | All research questions, methodological critiques (e.g., sealing `test.csv` prior to pre-registration, questioning MFRM unidimensionality & arbitrary cutoffs, verifying live-vs-cache drift, and refining demo UX/diff highlighting) were reviewed, steered, and validated directly by the candidate. Every quantitative claim and figure was generated deterministically from code (`reproduce.py`), verified against raw data/cache, and reviewed line-by-line by the candidate, who takes full responsibility for all code, analyses, and claims and is prepared to explain every line during the interview. |

---

## 3. Reused External Resources & Citations

- **ELLIPSE Corpus & Rubric:** Crossley et al. (2023), licensed under CC BY-NC-SA 4.0, downloaded via `scripts/download_data.py` from `https://github.com/scrosseye/ELLIPSE-Corpus`.
- **Standard Open-Source Python Libraries:** `google-genai`, `pydantic`, `scikit-learn`, `scipy`, `numpy`, `pandas`, `matplotlib`, `seaborn`, `beautifultable`, `streamlit`, `python-docx`, `pyzipper`, `gitpython` (pinned in `pyproject.toml` and `uv.lock`).
- **Literature Cited:** All referenced AES, LLM-as-a-Judge, and psychometric studies are explicitly cited in `report/references.bib` and `report/technical_report.pdf`.
