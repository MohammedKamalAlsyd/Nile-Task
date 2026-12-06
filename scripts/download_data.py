"""Shallow-clone the ELLIPSE corpus into `data/raw/` and unlock its zip archives.

Source: https://github.com/scrosseye/ELLIPSE-Corpus (Crossley et al., 2023)
Usage:  uv run python scripts/download_data.py [--force]
"""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

from git import Repo
from git.util import rmtree

REPO_URL = "https://github.com/scrosseye/ELLIPSE-Corpus.git"
DEFAULT_OUT = Path(__file__).resolve().parent.parent / "data" / "raw"
ZIP_PASSWORDS = {
    "ELLIPSE_Final_github_test.zip": b"ellipse_test",
    "ellipsis_raw_rater_scores_anon_all_essay.zip": b"ellipse_raw_data",
}


def clone_corpus(out_dir: Path, force: bool = False) -> str:
    """Shallow-clone the ELLIPSE GitHub repo and return its commit SHA."""
    if out_dir.exists() and force:
        rmtree(out_dir)

    if (out_dir / ".git").exists():
        repo = Repo(out_dir)
        print(f"[skip] Already cloned at {out_dir}")
    else:
        print(f"[clone] {REPO_URL} -> {out_dir}")
        repo = Repo.clone_from(REPO_URL, out_dir, depth=1)

    sha = repo.head.commit.hexsha
    repo.close()
    return sha


def extract_zip(archive: Path, dest_dir: Path, password: bytes) -> list[str]:
    """Unlock a password-protected archive (uses pyzipper for AES zips)."""
    try:
        import pyzipper

        opener = pyzipper.AESZipFile
    except ImportError:
        opener = zipfile.ZipFile

    extracted: list[str] = []
    try:
        with opener(archive, "r") as zf:
            for member in zf.namelist():
                if member.endswith("/") or "__MACOSX" in member or Path(member).name.startswith("._"):
                    continue
                zf.extract(member, path=dest_dir, pwd=password)
                extracted.append(str((dest_dir / member).relative_to(archive.parent)))
    except NotImplementedError as exc:
        raise RuntimeError(
            f"{archive.name} uses AES encryption. Run `uv sync` and re-run with `uv run`."
        ) from exc
    return extracted


def main() -> None:
    parser = argparse.ArgumentParser(description="Clone and unpack the ELLIPSE corpus.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--force", action="store_true", help="Re-clone from scratch.")
    args = parser.parse_args()

    out_dir = args.out_dir.resolve()
    commit_sha = clone_corpus(out_dir, force=args.force)

    extracted: dict[str, list[str]] = {}
    for zip_name, password in ZIP_PASSWORDS.items():
        archive = out_dir / zip_name
        if archive.exists():
            dest = out_dir / "extracted" / archive.stem
            dest.mkdir(parents=True, exist_ok=True)
            print(f"[extract] {zip_name} -> {dest}")
            extracted[zip_name] = extract_zip(archive, dest, password)

    manifest = {"repo": REPO_URL, "commit_sha": commit_sha, "extracted": extracted}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Done! Pinned commit: {commit_sha[:10]}")


if __name__ == "__main__":
    main()
