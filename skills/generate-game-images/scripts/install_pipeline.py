#!/usr/bin/env python3
"""Install the bundled OpenRouter image pipeline into a target directory."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = SKILL_DIR / "assets" / "image-pipeline-template"
PRESERVE_NAMES = {".env", "raw", "processed", "deployments.json"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--target",
        required=True,
        type=Path,
        help="Destination pipeline directory, normally <project>/tools/image-pipeline.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite template source/configuration files; preserve secrets and generated work.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    destination = args.target.resolve()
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
        target = destination / relative
        if target.exists() and not args.force:
            print(f"[SKIP]  {relative.as_posix()} already exists")
            skipped += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        print(f"[WRITE] {relative.as_posix()}")
        written += 1

    print(f"[DONE] Installed {written} files, skipped {skipped}: {destination}")
    print("       Create .env from .env.example before authenticated generation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
