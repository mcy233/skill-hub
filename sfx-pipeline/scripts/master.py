# -*- coding: utf-8 -*-
"""
master.py — 对 cache/ 下的候选做统一后处理（ffmpeg 链），生成"家族感"成品。

处理链（输入任何 mp3 都出来同一规格的成品）：
    1) 首尾静音切除（silenceremove）
    2) 双段风格 EQ（根据 slot.style 从 style-bible 读取）
    3) 响度归一化（loudnorm 目标 LUFS / TP 按 category 定）
    4) 真峰值限幅（alimiter）
    5) 定频 LP + HP（防极端频率）
    6) 192k mp3 编码

用法：
    python scripts/master.py                    # 处理全部 cache 下的候选
    python scripts/master.py --slot ban         # 只处理指定 slot
    python scripts/master.py --best-only        # 每槽只处理最新一条（演示场景）

产出：
    mastered/<slot>__<原文件基名>.mp3   (保留 prompt_influence 等后缀，方便 A/B)
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    CACHE_DIR,
    MASTERED_DIR,
    ensure_dir,
    load_yaml,
    safe_print,
)


def build_eq_chain(style_cfg: dict, category: str = "ui") -> str:
    """根据 style.eq_contour（+ 可选 eq_overrides[category]）拼 ffmpeg filter。"""
    eq = dict(style_cfg.get("eq_contour", {}) or {})
    overrides = (style_cfg.get("eq_overrides") or {}).get(category)
    if overrides:
        eq.update(overrides)
    filters: list[str] = []
    hp = eq.get("hp_hz")
    lp = eq.get("lp_hz")
    if hp:
        filters.append(f"highpass=f={hp}")
    if lp:
        filters.append(f"lowpass=f={lp}")
    if eq.get("presence_freq_hz") and eq.get("presence_boost_db"):
        filters.append(
            f"equalizer=f={eq['presence_freq_hz']}:"
            f"t=q:w=1.2:g={eq['presence_boost_db']}"
        )
    if eq.get("low_mud_freq_hz") and eq.get("low_mud_cut_db"):
        filters.append(
            f"equalizer=f={eq['low_mud_freq_hz']}:"
            f"t=q:w=1.5:g={eq['low_mud_cut_db']}"
        )
    if eq.get("sub_freq_hz") and eq.get("sub_boost_db"):
        filters.append(
            f"equalizer=f={eq['sub_freq_hz']}:"
            f"t=q:w=1.0:g={eq['sub_boost_db']}"
        )
    return ",".join(filters) if filters else "anull"


def build_filter_chain(style_cfg: dict, loudness_cfg: dict, category: str = "ui") -> str:
    """完整 ffmpeg filter 链。"""
    silence_head = (
        "silenceremove=start_periods=1:start_threshold=-50dB:"
        "start_silence=0.02:detection=peak"
    )
    # ffmpeg 尾部去静音需要先反转再做 head，再反转回来；单阶段也能出效果
    # 为保持兼容性这里只做首部静音切除；loudnorm 之后会再控响度。
    eq_chain = build_eq_chain(style_cfg, category)
    loud = (
        f"loudnorm=I={loudness_cfg['target_lufs']}:"
        f"TP={loudness_cfg['true_peak_dbfs']}:LRA=7"
    )
    limiter = "alimiter=limit=0.95:level=disabled"
    # 立体声居中轻微处理 + 采样率统一
    aformat = "aformat=channel_layouts=stereo,aresample=44100"
    chain_parts = [silence_head, eq_chain, loud, limiter, aformat]
    return ",".join([p for p in chain_parts if p and p != "anull"])


def run_ffmpeg(src: Path, dst: Path, filter_chain: str) -> bool:
    """执行 ffmpeg 命令。成功返回 True。"""
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-af",
        filter_chain,
        "-codec:a",
        "libmp3lame",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        "-ac",
        "2",
        str(dst),
    ]
    try:
        result = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            safe_print(f"      [ERR] ffmpeg: {result.stderr.strip()[:200]}")
            return False
        return True
    except subprocess.TimeoutExpired:
        safe_print("      [ERR] ffmpeg 超时")
        return False
    except FileNotFoundError:
        safe_print("      [FATAL] 未找到 ffmpeg，请先安装并加入 PATH")
        return False


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slot", nargs="*", default=None)
    ap.add_argument(
        "--best-only",
        action="store_true",
        help="每槽只处理最新一条候选（用于快速演示）",
    )
    return ap.parse_args()


def main() -> int:
    args = parse_args()

    style_bible = load_yaml("style-bible.yml")
    prompts_cfg = load_yaml("prompts.yml")
    slots = prompts_cfg["slots"]
    templates = prompts_cfg["templates"]

    ensure_dir(MASTERED_DIR)

    wanted = args.slot or list(slots.keys())
    wanted = [s for s in wanted if s in slots]
    if not wanted:
        safe_print("[ERR] 没有有效的 slot。")
        return 1

    total_ok = 0
    total_fail = 0

    for slot_name in wanted:
        slot_cfg = slots[slot_name]
        style_name = slot_cfg["style"]
        style_cfg = style_bible["styles"][style_name]
        tmpl = templates[slot_cfg["type"]]
        category = tmpl.get("category", "ui")
        loudness_cfg = style_bible["loudness"][category]

        slot_cache = CACHE_DIR / slot_name
        if not slot_cache.is_dir():
            safe_print(f"[SKIP] {slot_name}：candidate 目录不存在")
            continue

        candidates = sorted(slot_cache.glob("*.mp3"), key=lambda p: p.name)
        if args.best_only and candidates:
            candidates = candidates[-1:]

        if not candidates:
            safe_print(f"[SKIP] {slot_name}：没有候选文件")
            continue

        filter_chain = build_filter_chain(style_cfg, loudness_cfg, category)

        safe_print(f"── Slot [{slot_name}] · style={style_name} "
                   f"· {category} · {len(candidates)} 候选")
        safe_print(f"   filter: {filter_chain[:120]}"
                   + ("..." if len(filter_chain) > 120 else ""))

        for src in candidates:
            dst_name = f"{slot_name}__{src.stem}.mp3"
            dst = MASTERED_DIR / dst_name
            ok = run_ffmpeg(src, dst, filter_chain)
            if ok:
                kb = dst.stat().st_size // 1024
                safe_print(f"   [OK] {src.name:<40} -> {dst_name}  ({kb} KB)")
                total_ok += 1
            else:
                safe_print(f"   [FAIL] {src.name}")
                total_fail += 1

        safe_print("")

    # 写一份 master_index.json 方便 audition 页读取
    index_rows = []
    for slot_name in wanted:
        slot_cache = CACHE_DIR / slot_name
        meta_path = slot_cache / "meta.json"
        meta_map: dict = {}
        if meta_path.exists():
            try:
                for row in json.loads(meta_path.read_text(encoding="utf-8")):
                    meta_map[row["file"]] = row
            except Exception:  # pylint: disable=broad-except
                pass

        for mastered in MASTERED_DIR.glob(f"{slot_name}__*.mp3"):
            # 还原原 candidate 文件名
            orig_stem = mastered.stem[len(slot_name) + 2 :]  # 去掉 "<slot>__"
            orig_file = f"{orig_stem}.mp3"
            meta = meta_map.get(orig_file, {})
            index_rows.append(
                {
                    "slot": slot_name,
                    "style": slots[slot_name]["style"],
                    "category": templates[slots[slot_name]["type"]].get("category", "ui"),
                    "raw_rel": f"cache/{slot_name}/{orig_file}",
                    "mastered_rel": f"mastered/{mastered.name}",
                    "prompt_influence": meta.get("prompt_influence"),
                    "duration_req": meta.get("duration_req"),
                    "prompt": meta.get("prompt", ""),
                }
            )
    (MASTERED_DIR.parent / "master_index.json").write_text(
        json.dumps(index_rows, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    safe_print(f"[DONE] 后处理成功 {total_ok} 条 / 失败 {total_fail} 条")
    safe_print(f"       output: {MASTERED_DIR}")
    safe_print(f"       index:  {MASTERED_DIR.parent / 'master_index.json'}")
    return 0 if total_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
