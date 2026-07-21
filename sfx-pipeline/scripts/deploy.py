# -*- coding: utf-8 -*-
"""
deploy.py — 把 picks.json 中选中的 mastered 成品复制到 resources/audio/sfx/
并统一重命名为 <slot>.mp3（游戏代码会直接读取这个名字）。

用法：
    python scripts/deploy.py              # 按 picks.json 部署
    python scripts/deploy.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT, safe_print  # noqa: E402


# 游戏侧 SFX 输出目录
GAME_SFX_DIR = ROOT.parents[1] / "resources" / "audio" / "sfx"

# slot 名 -> 游戏里实际使用的文件名映射（如果不一致再填，默认与 slot 同名）
SLOT_TO_GAME_FILE = {
    "level_up":    "level-up.mp3",
    "star_up":     "star-up.mp3",
    "modal_open":  "modal-open.mp3",
    "modal_close": "modal-close.mp3",
}


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_args()


def main() -> int:
    args = parse_args()

    picks_path = ROOT / "picks.json"
    if not picks_path.exists():
        safe_print("[FATAL] picks.json 不存在。请先在 audition 页面选定候选。")
        return 2

    picks = json.loads(picks_path.read_text(encoding="utf-8"))
    if not picks:
        safe_print("[INFO] picks.json 为空，没有要部署的。")
        return 0

    GAME_SFX_DIR.mkdir(parents=True, exist_ok=True)
    safe_print(f"[INFO] 目标：{GAME_SFX_DIR}\n")

    for slot, rel in picks.items():
        src = ROOT / rel
        if not src.exists():
            safe_print(f"  [MISS] {slot}: 源文件不存在 -> {rel}")
            continue
        out_name = SLOT_TO_GAME_FILE.get(slot, f"{slot}.mp3")
        dst = GAME_SFX_DIR / out_name
        action = "DRY" if args.dry_run else "CP"
        safe_print(f"  [{action}] {slot:<10} {src.name}  ->  {out_name}")
        if not args.dry_run:
            shutil.copy2(src, dst)

    safe_print("\n[DONE]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
