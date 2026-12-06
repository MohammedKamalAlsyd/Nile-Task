# Data Directory

Raw and processed dataset files are excluded from Git via `.gitignore`.

## Source & Attribution

This project uses the **ELLIPSE (English Language Learner Insight, Proficiency and Skills Evaluation) Corpus**:

- **Repository:** https://github.com/scrosseye/ELLIPSE-Corpus
- **License:** CC BY-NC-SA 4.0 / CC BY 4.0 (non-commercial research use, with attribution)
- **Citation:**
  > Crossley, S. A., Tian, Y., Baffour, P., Franklin, A., Kim, Y., Morris, W., Benner, B., Picou, A., & Boser, U. (2023). Measuring second language proficiency using the English Language Learner Insight, Proficiency and Skills Evaluation (ELLIPSE) Corpus. *International Journal of Learner Corpus Research*, 9(2), 248–269.

## How to Download

From the repository root, run:

```bash
uv run python scripts/download_data.py
```

This downloads the corpus files and rubric into `data/raw/`, unlocks the password-protected archives (`ellipse_test` and `ellipse_raw_data`) into `data/raw/extracted/`, and records SHA-256 checksums in `data/raw/manifest.json`.
