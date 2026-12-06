"""Download and unpack the ELLIPSE corpus flat into `data/raw/`.

Source: https://github.com/scrosseye/ELLIPSE-Corpus (Crossley et al., 2023)
Usage:  uv run python scripts/download_data.py [--force]
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import pyzipper
from git import Repo
from git.util import rmtree

REPO_URL = "https://github.com/scrosseye/ELLIPSE-Corpus.git"
DEFAULT_OUT = Path(__file__).resolve().parent.parent / "data" / "raw"
KEEP_EXTENSIONS = {".csv", ".docx"}
ZIP_PASSWORDS = {
    "ELLIPSE_Final_github_test.zip": b"ellipse_test",
    "ellipsis_raw_rater_scores_anon_all_essay.zip": b"ellipse_raw_data",
}


def extract_flat(archive: Path, out_dir: Path, password: bytes) -> None:
    """Extract files from a password-protected zip directly into `out_dir`."""
    with pyzipper.AESZipFile(archive, "r") as zf:
        for info in zf.infolist():
            name = Path(info.filename).name
            if info.is_dir() or "__MACOSX" in info.filename or name.startswith("._"):
                continue
            with zf.open(info, pwd=password) as src, (out_dir / name).open("wb") as dst:
                shutil.copyfileobj(src, dst)


def download_corpus(out_dir: Path, force: bool = False) -> None:
    """Shallow-clone the repo into a temp dir, keep only data/rubric files, and clean up."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if not force and (out_dir / "ELLIPSE_Final_github_test.csv").exists():
        print(f"[skip] Dataset already present in {out_dir}")
        return

    tmp_dir = out_dir / "_tmp_clone"
    if tmp_dir.exists():
        rmtree(tmp_dir)

    try:
        print(f"[clone] {REPO_URL}")
        repo = Repo.clone_from(REPO_URL, tmp_dir, depth=1)
        commit_sha = repo.head.commit.hexsha[:10]
        repo.close()

        for file in tmp_dir.iterdir():
            if file.is_file() and file.suffix.lower() in KEEP_EXTENSIONS:
                shutil.move(str(file), out_dir / file.name)

        for zip_name, password in ZIP_PASSWORDS.items():
            archive = tmp_dir / zip_name
            if archive.exists():
                print(f"[extract] {zip_name} -> {out_dir}")
                extract_flat(archive, out_dir, password)

        print(f"Done! Files saved to {out_dir} (commit {commit_sha})")
    finally:
        if tmp_dir.exists():
            rmtree(tmp_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Download and unpack the ELLIPSE corpus.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--force", action="store_true", help="Re-download and overwrite files.")
    args = parser.parse_args()
    download_corpus(args.out_dir.resolve(), force=args.force)


if __name__ == "__main__":
    main()
