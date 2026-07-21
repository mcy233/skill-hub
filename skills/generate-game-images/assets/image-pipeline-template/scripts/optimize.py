"""Convert raw generated image candidates to delivery-ready WebP files."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import PROCESSED_DIR, RAW_DIR, ensure_dir, load_yaml, safe_name


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--slot", nargs="*", default=None)
    parser.add_argument("--quality", type=int, default=None)
    parser.add_argument("--max-edge", type=int, default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    processing = load_yaml("style-bible.yml").get("processing", {})
    quality = args.quality or int(processing.get("quality", 82))
    max_edge = args.max_edge or int(processing.get("max_edge", 1920))
    slots = args.slot or [path.name for path in RAW_DIR.iterdir() if path.is_dir()] if RAW_DIR.exists() else []
    written = 0
    for slot in slots:
        source_dir = RAW_DIR / safe_name(slot)
        if not source_dir.is_dir():
            print(f"[SKIP] Missing raw slot directory: {slot}")
            continue
        for source in sorted(source_dir.iterdir()):
            if source.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                continue
            output = ensure_dir(PROCESSED_DIR) / f"{safe_name(slot)}__{source.stem}.webp"
            with Image.open(source) as image:
                image.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
                if image.mode not in {"RGB", "RGBA"}:
                    image = image.convert("RGBA" if "transparency" in image.info else "RGB")
                image.save(output, "WEBP", quality=quality, method=6)
            written += 1
            print(f"[OK] {source.name} -> {output.name} ({output.stat().st_size // 1024} KB)")
    print(f"[DONE] Optimized {written} image candidates.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
