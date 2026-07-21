# -*- coding: utf-8 -*-
"""Dev helper: 打印所有 slot 的最终 prompt 长度，确认没超 450 字符。"""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import load_yaml, build_final_prompt, safe_print  # noqa: E402


def main() -> int:
    sb = load_yaml("style-bible.yml")
    pp = load_yaml("prompts.yml")
    slots = pp["slots"]
    templates = pp["templates"]
    safe_print(f"[INFO] 共 {len(slots)} 个 slot")

    over_limit = 0
    for name, cfg in slots.items():
        prompt, category, duration = build_final_prompt(name, cfg, templates, sb)
        flag = "!" if len(prompt) > 440 else " "
        if len(prompt) > 440:
            over_limit += 1
        safe_print(
            f"{flag} {name:<14} style={cfg['style']:<5} cat={category:<11}"
            f" dur={duration:>4}s  [{len(prompt):>3} chars]"
        )
        safe_print(f"    {prompt}")
        safe_print("")

    if over_limit:
        safe_print(f"[WARN] 有 {over_limit} 条超过 440 字符")
        return 1
    safe_print("[OK] 全部在限制内")
    return 0


if __name__ == "__main__":
    sys.exit(main())
