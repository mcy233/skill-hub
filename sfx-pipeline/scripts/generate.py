# -*- coding: utf-8 -*-
"""
generate.py — 按 slots.yml × prompts.yml × style-bible.yml 批量
调用 ElevenLabs Sound Generation API，生成候选 SFX。

用法：
    python scripts/generate.py                    # 生成全部 slot
    python scripts/generate.py --slot ban pick    # 只生成指定 slot
    python scripts/generate.py --n 5              # 每槽生成 5 条

产出：
    cache/<slot>/<timestamp>-v<n>-pi<influence>.mp3
    cache/<slot>/meta.json
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import requests  # type: ignore

# 让当前文件目录可 import _common
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    CACHE_DIR,
    build_final_prompt,
    ensure_dir,
    load_env,
    load_yaml,
    safe_print,
)


def call_elevenlabs(
    endpoint: str,
    api_key: str,
    prompt: str,
    duration: float,
    prompt_influence: float,
) -> bytes:
    """调用 ElevenLabs Sound Generation API，返回 mp3 字节流。"""
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    body = {
        "text": prompt,
        "duration_seconds": round(max(0.5, min(duration, 22.0)), 2),
        "prompt_influence": round(float(prompt_influence), 2),
    }
    resp = requests.post(endpoint, headers=headers, json=body, timeout=120)
    if resp.status_code != 200:
        # ElevenLabs 出错时返回 JSON，把详细信息打出来
        try:
            err = resp.json()
        except Exception:  # pylint: disable=broad-except
            err = resp.text
        raise RuntimeError(
            f"ElevenLabs API 返回 {resp.status_code}：{err}"
        )
    return resp.content


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--slot",
        nargs="*",
        default=None,
        help="只生成这些 slot（不写则全部）",
    )
    ap.add_argument(
        "--n",
        type=int,
        default=None,
        help="每槽生成多少条候选（默认用 providers.yml 里的 influence 变体数）",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="只打印最终 prompt，不真正调用 API",
    )
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    load_env()

    style_bible = load_yaml("style-bible.yml")
    prompts_cfg = load_yaml("prompts.yml")
    providers_cfg = load_yaml("providers.yml")

    slots = prompts_cfg["slots"]
    templates = prompts_cfg["templates"]

    provider = providers_cfg["providers"]["elevenlabs"]
    api_key = os.environ.get(provider["api_key_env"])
    if not api_key and not args.dry_run:
        safe_print(
            f"[FATAL] 环境变量 {provider['api_key_env']} 未设置。"
            f" 请创建 tools/sfx-pipeline/.env 并填入 API key。"
        )
        return 2

    endpoint = provider["endpoint"]
    influence_variants = list(provider.get("prompt_influence_variants", [0.5]))
    if args.n:
        # 等分扩充 influence 列表到 n
        base_v = influence_variants or [0.5]
        while len(influence_variants) < args.n:
            influence_variants.append(base_v[len(influence_variants) % len(base_v)])
        influence_variants = influence_variants[: args.n]

    wanted = args.slot or list(slots.keys())
    unknown = [s for s in wanted if s not in slots]
    if unknown:
        safe_print(f"[WARN] 忽略未知 slot：{unknown}")
    wanted = [s for s in wanted if s in slots]
    if not wanted:
        safe_print("[ERR] 没有有效的 slot。")
        return 1

    safe_print(f"[INFO] 将为 {len(wanted)} 个 slot 各生成 "
               f"{len(influence_variants)} 条候选："
               f" {', '.join(wanted)}")
    safe_print(f"[INFO] prompt_influence 变体：{influence_variants}\n")

    total_generated = 0
    total_failed = 0

    for slot_name in wanted:
        slot_cfg = slots[slot_name]
        final_prompt, category, duration = build_final_prompt(
            slot_name, slot_cfg, templates, style_bible
        )

        slot_dir = ensure_dir(CACHE_DIR / slot_name)
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")

        meta_rows: list[dict] = []
        if (slot_dir / "meta.json").exists():
            try:
                meta_rows = json.loads(
                    (slot_dir / "meta.json").read_text(encoding="utf-8")
                )
            except Exception:  # pylint: disable=broad-except
                meta_rows = []

        safe_print(f"── Slot [{slot_name}] · style={slot_cfg['style']} "
                   f"· category={category} · {duration:g}s")
        safe_print(f"   Prompt: {final_prompt[:140]}"
                   + ("..." if len(final_prompt) > 140 else ""))

        if args.dry_run:
            safe_print("   (dry-run: 跳过 API 调用)\n")
            continue

        for idx, pi in enumerate(influence_variants, start=1):
            fname = f"{ts}-v{idx}-pi{int(pi*100):02d}.mp3"
            fpath = slot_dir / fname
            try:
                safe_print(
                    f"   [GEN] v{idx}  prompt_influence={pi:.2f} ..."
                )
                t0 = time.time()
                audio = call_elevenlabs(
                    endpoint, api_key, final_prompt, duration, pi
                )
                fpath.write_bytes(audio)
                kb = len(audio) // 1024
                elapsed = time.time() - t0
                safe_print(
                    f"          -> {fname}  {kb} KB  {elapsed:.1f}s"
                )
                meta_rows.append(
                    {
                        "file": fname,
                        "slot": slot_name,
                        "style": slot_cfg["style"],
                        "category": category,
                        "duration_req": duration,
                        "prompt_influence": pi,
                        "prompt": final_prompt,
                        "generated_at": datetime.now().isoformat(timespec="seconds"),
                        "size_bytes": len(audio),
                    }
                )
                total_generated += 1
            except Exception as err:  # pylint: disable=broad-except
                safe_print(f"          [FAIL] {err}")
                total_failed += 1
                # 失败不中断
                continue

        (slot_dir / "meta.json").write_text(
            json.dumps(meta_rows, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        safe_print("")

    safe_print(f"[DONE] 成功 {total_generated} 条 / 失败 {total_failed} 条")
    safe_print(f"       candidates: {CACHE_DIR}")
    return 0 if total_failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
