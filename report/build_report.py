"""Compile `report/technical_report.tex` to `report/technical_report.pdf`.

Supports `tectonic` (recommended single-binary LaTeX engine) or `pdflatex` + `bibtex`.

Usage:
  uv run python report/build_report.py
  uv run python report/build_report.py --engine /path/to/tectonic.exe
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

REPORT_DIR = Path(__file__).resolve().parent
TEX_FILE = REPORT_DIR / "technical_report.tex"


def compile_latex(tex_path: Path = TEX_FILE, engine: str | None = None) -> Path:
    exe = engine or shutil.which("tectonic") or shutil.which("pdflatex")
    if not exe:
        raise FileNotFoundError(
            "Neither `tectonic` nor `pdflatex` found on PATH. "
            "Install Tectonic (https://tectonic-typesetting.github.io) or TeX Live/MiKTeX."
        )

    name = Path(exe).name.lower()
    if "tectonic" in name:
        cmd = [exe, "--keep-logs", tex_path.name]
        subprocess.run(cmd, cwd=tex_path.parent, check=True)
    else:
        subprocess.run([exe, "-interaction=nonstopmode", tex_path.name], cwd=tex_path.parent, check=True)
        bib = shutil.which("bibtex")
        if bib and (tex_path.parent / "references.bib").exists():
            subprocess.run([bib, tex_path.stem], cwd=tex_path.parent, check=True)
        subprocess.run([exe, "-interaction=nonstopmode", tex_path.name], cwd=tex_path.parent, check=True)
        subprocess.run([exe, "-interaction=nonstopmode", tex_path.name], cwd=tex_path.parent, check=True)

    pdf_path = tex_path.with_suffix(".pdf")
    print(f"Compiled PDF -> {pdf_path} ({pdf_path.stat().st_size:,} bytes)")
    return pdf_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Compile the ELLIPSE RQ #1 LaTeX technical report.")
    parser.add_argument("--engine", type=str, default=None, help="Optional explicit path to tectonic or pdflatex.")
    args = parser.parse_args()
    compile_latex(engine=args.engine)


if __name__ == "__main__":
    main()
