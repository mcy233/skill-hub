"""Deploy explicit selected WebP candidates to a target asset directory."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import PROCESSED_DIR, ROOT, ensure_dir, safe_name, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--pick",
        action="append",
        required=True,
        help="Selection formatted as asset_name=processed_filename.webp.",
    )
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    target_dir = args.output_dir.resolve()
    rows = []
    for pick in args.pick:
        if "=" not in pick:
            print(f"[ERR] Invalid --pick value: {pick}")
            return 1
        asset_name, filename = pick.split("=", 1)
        source = (PROCESSED_DIR / Path(filename).name).resolve()
        if not source.is_file() or source.parent != PROCESSED_DIR.resolve():
            print(f"[ERR] Processed candidate not found: {filename}")
            return 1
        destination = target_dir / f"{safe_name(asset_name)}.webp"
        print(f"{'[DRY]' if args.dry_run else '[COPY]'} {source.name} -> {destination}")
        if not args.dry_run:
            ensure_dir(target_dir)
            shutil.copy2(source, destination)
        rows.append({
            "asset": safe_name(asset_name),
            "source": source.name,
            "destination": str(destination),
            "deployed_at": datetime.now().isoformat(timespec="seconds"),
        })
    if not args.dry_run:
        write_json(ROOT / "deployments.json", rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
