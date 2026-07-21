"""Install the esports-fetcher template into a target project's tools/ directory."""
from __future__ import annotations
import argparse, shutil, sys
from pathlib import Path

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "assets" / "esports-fetcher-template"

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    target = Path(args.target).resolve()
    if target.exists() and not args.force:
        print(f"[ERR] 目标已存在: {target}（用 --force 覆盖）"); return 1
    if not TEMPLATE_DIR.exists():
        print(f"[ERR] 模板目录不存在: {TEMPLATE_DIR}"); return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists(): shutil.rmtree(target)
    shutil.copytree(TEMPLATE_DIR, target)
    print(f"[OK] 已安装 esports-fetcher 到 {target}")
    print(f"     下一步: cp config.example.yml config.yml && pip install -r requirements.txt")
    return 0

if __name__ == "__main__":
    sys.exit(main())
