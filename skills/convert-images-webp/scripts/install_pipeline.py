"""Install the webp-converter template into a target project's tools/ directory.

Usage:
    python scripts/install_pipeline.py --target <project-dir>/tools/webp-converter
    python scripts/install_pipeline.py --target <project-dir>/tools/webp-converter --force
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "assets" / "webp-converter-template"


def main() -> int:
    ap = argparse.ArgumentParser(description="Install webp-converter template")
    ap.add_argument("--target", required=True, help="目标安装目录")
    ap.add_argument("--force", action="store_true", help="目标已存在时覆盖")
    args = ap.parse_args()

    target = Path(args.target).resolve()
    if target.exists() and not args.force:
        print(f"[ERR] 目标已存在: {target}（用 --force 覆盖）")
        return 1

    if not TEMPLATE_DIR.exists():
        print(f"[ERR] 模板目录不存在: {TEMPLATE_DIR}")
        return 1

    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(TEMPLATE_DIR, target)

    print(f"[OK] 已安装 webp-converter 到 {target}")
    print(f"     下一步: cp {target}/config.example.yml {target}/config.yml")
    print(f"            pip install -r {target}/requirements.txt")
    print(f"            python {target}/scripts/convert_webp.py --dry-run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
