"""Install the bgm-pipeline template into a target project's tools/ directory."""
from __future__ import annotations
import argparse, shutil, sys
from pathlib import Path

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "assets" / "bgm-pipeline-template"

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
    print(f"[OK] 已安装 bgm-pipeline 到 {target}")
    print(f"     下一步: 编辑 style-bible.yml + prompts.yml，用 Suno 生成后跑 master_bgm.py")
    return 0

if __name__ == "__main__":
    sys.exit(main())
