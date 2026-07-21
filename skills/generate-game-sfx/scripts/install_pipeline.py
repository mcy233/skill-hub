#!/usr/bin/env python3
"""Install the bundled SFX pipeline template into a target project directory."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = SKILL_DIR / "assets" / "sfx-pipeline-template"
PRESERVE_NAMES = {".env", "cache", "mastered", "master_index.json", "picks.json"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--target",
        required=True,
        type=Path,
        help="Destination pipeline directory, normally <project>/tools/sfx-pipeline.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite installed template source/config files; preserve secrets and outputs.",
    )
    return parser.parse_args()


def install_file(source: Path, target: Path, force: bool) -> str:
    if target.exists() and not force:
        return "skip"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return "write"


def main() -> int:
    args = parse_args()
    target_dir = args.target.resolve()

    if not TEMPLATE_DIR.is_dir():
        print(f"[ERR] Bundled template not found: {TEMPLATE_DIR}", file=sys.stderr)
        return 1

    written = 0
    skipped = 0
    for source in sorted(TEMPLATE_DIR.rglob("*")):
        if not source.is_file():
            continue
        relative = source.relative_to(TEMPLATE_DIR)
        if "__pycache__" in relative.parts or source.suffix == ".pyc":
            continue
        if relative.parts and relative.parts[0] in PRESERVE_NAMES:
            continue
        target = target_dir / relative
        status = install_file(source, target, args.force)
        if status == "write":
            written += 1
            print(f"[WRITE] {relative.as_posix()}")
        else:
            skipped += 1
            print(f"[SKIP]  {relative.as_posix()} already exists")

    print(f"[DONE] Installed {written} files, skipped {skipped}: {target_dir}")
    print("       Create .env from .env.example before authenticated generation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
