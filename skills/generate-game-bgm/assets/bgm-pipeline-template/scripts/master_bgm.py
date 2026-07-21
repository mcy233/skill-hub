# -*- coding: utf-8 -*-
"""
master_bgm.py — 对下载的 BGM 原始文件做统一后处理（ffmpeg 链）。

处理链：
  1) 尾部修剪（去掉最后 N 秒，让循环更流畅）
  2) 响度归一化（loudnorm 到 style-bible 目标 LUFS）
  3) 真峰值限幅（alimiter）
  4) 统一采样率 + 立体声 + 128k MP3

用法：
    python scripts/master_bgm.py --input raw/home_raw.mp3 --slot home
    python scripts/master_bgm.py --input-dir downloads/ --all   # 批量
    python scripts/master_bgm.py --input raw.mp3 --slot victory --no-trim
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

SCRIPT_DIR = Path(__file__).resolve().parent


def load_style_bible() -> dict:
    p = SCRIPT_DIR.parent / "style-bible.yml"
    if p.exists() and yaml:
        with open(p, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def load_prompts() -> dict:
    p = SCRIPT_DIR.parent / "prompts.yml"
    if p.exists() and yaml:
        with open(p, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def get_probe_duration(src: Path) -> float:
    """用 ffprobe 获取音频时长。"""
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(src)],
            capture_output=True, text=True, timeout=10,
        )
        return float(result.stdout.strip())
    except Exception:
        return 0.0


def build_filter_chain(style: dict, is_sting: bool) -> str:
    loud = style.get("loudness", {})
    proc = style.get("processing", {})
    sr = proc.get("sample_rate", 44100)

    if is_sting:
        target_lufs = loud.get("sting_target_lufs", -14)
        true_peak = loud.get("sting_true_peak_dbfs", -1)
    else:
        target_lufs = loud.get("bgm_target_lufs", -18)
        true_peak = loud.get("bgm_true_peak_dbfs", -2)

    loudnorm = f"loudnorm=I={target_lufs}:TP={true_peak}:LRA=11"
    limiter = f"alimiter=limit={0.89 if true_peak == -1 else 0.79}:level=disabled"
    aformat = f"aformat=channel_layouts=stereo,aresample={sr}"
    return ",".join([loudnorm, limiter, aformat])


def run_ffmpeg(src: Path, dst: Path, filter_chain: str,
               trim_seconds: float = 0) -> bool:
    proc = style_proc()
    bitrate = proc.get("bitrate", "128k")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src)]
    if trim_seconds > 0:
        dur = get_probe_duration(src)
        if dur > trim_seconds + 1:
            cmd += ["-t", str(dur - trim_seconds)]
    cmd += [
        "-af", filter_chain,
        "-codec:a", "libmp3lame", "-b:a", bitrate,
        str(dst),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            print(f"  [ERR] ffmpeg: {result.stderr.strip()[:200]}")
            return False
        return True
    except FileNotFoundError:
        print("  [FATAL] 未找到 ffmpeg")
        return False
    except subprocess.TimeoutExpired:
        print("  [ERR] ffmpeg 超时")
        return False


_style_cache = None
def style_proc() -> dict:
    global _style_cache
    if _style_cache is None:
        _style_cache = load_style_bible().get("processing", {})
    return _style_cache


def process_one(src: Path, slot_name: str, output_dir: Path,
                style: dict, prompts: dict, no_trim: bool) -> bool:
    slot = prompts.get("slots", {}).get(slot_name)
    if not slot:
        print(f"  [WARN] 未知 slot: {slot_name}，跳过")
        return False

    is_sting = slot.get("type") == "sting"
    filter_chain = build_filter_chain(style, is_sting)
    trim = 0 if (no_trim or is_sting or not slot.get("loop")) else \
        style.get("processing", {}).get("trim_tail_seconds", 4)

    output_name = slot.get("output", f"{slot_name}.mp3")
    dst = output_dir / output_name
    dst.parent.mkdir(parents=True, exist_ok=True)

    print(f"── [{slot_name}] type={slot['type']} trim={trim}s")
    print(f"   filter: {filter_chain[:100]}...")
    ok = run_ffmpeg(src, dst, filter_chain, trim)
    if ok:
        kb = dst.stat().st_size // 1024
        print(f"   [OK] {src.name} -> {output_name} ({kb} KB)")
    else:
        print(f"   [FAIL] {src.name}")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description="BGM 后处理")
    ap.add_argument("--input", help="单个输入文件")
    ap.add_argument("--slot", required=False, help="对应 prompts.yml 的 slot 名")
    ap.add_argument("--input-dir", help="批量输入目录（文件名需匹配 slot 名）")
    ap.add_argument("--all", action="store_true", help="处理 input-dir 下全部")
    ap.add_argument("--output-dir", default="../resources/audio/bgm")
    ap.add_argument("--no-trim", action="store_true")
    args = ap.parse_args()

    style = load_style_bible()
    prompts = load_prompts()

    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = (SCRIPT_DIR / output_dir).resolve()

    if args.input:
        if not args.slot:
            print("[ERR] 单文件模式需要 --slot")
            return 1
        ok = process_one(Path(args.input), args.slot, output_dir,
                         style, prompts, args.no_trim)
        return 0 if ok else 1

    if args.input_dir and args.all:
        in_dir = Path(args.input_dir).resolve()
        total_ok = 0
        total_fail = 0
        for slot_name in prompts.get("slots", {}):
            for ext in (".mp3", ".wav", ".m4a"):
                src = in_dir / f"{slot_name}{ext}"
                if src.exists():
                    if process_one(src, slot_name, output_dir,
                                   style, prompts, args.no_trim):
                        total_ok += 1
                    else:
                        total_fail += 1
                    break
        print(f"\n[DONE] 成功 {total_ok} / 失败 {total_fail}")
        return 0 if total_fail == 0 else 1

    print("[ERR] 请指定 --input + --slot 或 --input-dir + --all")
    return 1


if __name__ == "__main__":
    sys.exit(main())
