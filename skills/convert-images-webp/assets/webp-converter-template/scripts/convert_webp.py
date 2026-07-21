# -*- coding: utf-8 -*-
"""
convert_webp.py — 批量把目录下的 PNG/JPEG/BMP 图片压缩为 WebP。

统一整合了城市背景、明信片、选手立绘三种转换需求，通过 config.yml
或命令行参数控制尺寸、质量、透明通道扁平化、是否删原图、是否递归等。

用法：
    python scripts/convert_webp.py                         # 用 config.yml
    python scripts/convert_webp.py --dir path/to/images    # 指定目录
    python scripts/convert_webp.py --quality 80 --max-edge 1280
    python scripts/convert_webp.py --dry-run               # 预览不执行

脚本幂等：已存在同名 webp 的文件会跳过，可反复执行。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None

DEFAULT_CONFIG = {
    "input_dir": "../resources",       # 相对本脚本所在 scripts/ 的上级
    "max_edge": 1920,
    "quality": 82,
    "flatten_rgba": True,              # RGBA 透明图扁平到纯色底
    "flatten_bg": [10, 14, 23],        # 扁平背景色（深空黑）
    "delete_original": True,
    "recursive": True,
    "source_exts": [".png", ".jpg", ".jpeg", ".bmp"],
    "rename_map": {},                  # 可选：{原文件名: 目标文件名.webp}
}

SCRIPT_DIR = Path(__file__).resolve().parent


def load_config(config_path: Path | None) -> dict:
    if config_path and config_path.exists() and yaml:
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        merged = dict(DEFAULT_CONFIG)
        merged.update(data)
        return merged
    return dict(DEFAULT_CONFIG)


def safe_print(msg: str) -> None:
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode("ascii", "replace").decode("ascii"))


def convert_one(src: Path, cfg: dict, rename_map: dict) -> tuple[bool, int, int]:
    """转换单张图。返回 (是否新生成, 原大小, 新大小)。"""
    if rename_map and src.name in rename_map:
        dst = src.parent / rename_map[src.name]
    else:
        dst = src.with_suffix(".webp")

    if dst.exists():
        return False, src.stat().st_size, dst.stat().st_size

    with Image.open(src) as im:
        mode = im.mode
        if mode == "RGBA" and cfg["flatten_rgba"]:
            bg_color = tuple(cfg["flatten_bg"])
            background = Image.new("RGB", im.size, bg_color)
            background.paste(im, mask=im.split()[3])
            im = background
        elif mode not in ("RGB", "RGBA"):
            im = im.convert("RGB")

        max_edge = int(cfg["max_edge"])
        im.thumbnail((max_edge, max_edge), Image.LANCZOS)
        im.save(dst, "WEBP", quality=int(cfg["quality"]), method=6)

    return True, src.stat().st_size, dst.stat().st_size


def main() -> int:
    ap = argparse.ArgumentParser(description="批量图片转 WebP")
    ap.add_argument("--config", default=str(SCRIPT_DIR.parent / "config.yml"))
    ap.add_argument("--dir", default=None, help="覆盖 config 的 input_dir")
    ap.add_argument("--quality", type=int, default=None)
    ap.add_argument("--max-edge", type=int, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--keep-original", action="store_true", help="不删除原图")
    args = ap.parse_args()

    cfg = load_config(Path(args.config))
    if args.dir:
        cfg["input_dir"] = args.dir
    if args.quality is not None:
        cfg["quality"] = args.quality
    if args.max_edge is not None:
        cfg["max_edge"] = args.max_edge
    if args.keep_original:
        cfg["delete_original"] = False

    input_dir = Path(args.dir or cfg["input_dir"])
    if not input_dir.is_absolute():
        input_dir = (SCRIPT_DIR / input_dir).resolve()
    if not input_dir.is_dir():
        safe_print(f"[ERR] 目录不存在: {input_dir}")
        return 1

    source_exts = set(cfg["source_exts"])
    rename_map = cfg.get("rename_map", {}) or {}

    if cfg["recursive"]:
        sources = sorted(
            p for p in input_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in source_exts
        )
    else:
        sources = sorted(
            p for p in input_dir.iterdir()
            if p.is_file() and p.suffix.lower() in source_exts
        )

    if not sources:
        safe_print("[INFO] 没有待转换的图片。")
        return 0

    safe_print(f"[INFO] 发现 {len(sources)} 张待转换图片")
    safe_print(f"       目标: max_edge={cfg['max_edge']} quality={cfg['quality']} "
               f"flatten_rgba={cfg['flatten_rgba']} delete={cfg['delete_original']}\n")

    if args.dry_run:
        for src in sources:
            safe_print(f"  [DRY] {src.relative_to(input_dir)}")
        safe_print(f"\n[DRY] 共 {len(sources)} 张，未实际转换。")
        return 0

    total_before = 0
    total_after = 0
    converted = 0
    skipped = 0
    deleted = 0

    for src in sources:
        generated = False
        try:
            generated, before, after = convert_one(src, cfg, rename_map)
            total_before += before
            total_after += after
        except Exception as err:  # pylint: disable=broad-except
            safe_print(f"  [ERR] {src.name}  ->  {err}")
            continue

        rel = src.relative_to(input_dir).as_posix()
        if generated:
            converted += 1
            safe_print(f"  [OK]  {rel:<34}  ->  .webp   "
                       f"{before // 1024:>5} KB  ->  {after // 1024:>4} KB")
        else:
            skipped += 1
            safe_print(f"  [..]  {rel:<34}  已存在同名 webp，跳过")

        if cfg["delete_original"]:
            try:
                src.unlink()
                deleted += 1
            except OSError as err:
                safe_print(f"  [WARN] 删除原图失败: {src.name}  ->  {err}")

    safe_print("")
    safe_print(f"[DONE] 新转换 {converted} 张 / 跳过 {skipped} 张 / 删除原图 {deleted} 张")
    if total_before:
        ratio = total_after / total_before * 100
        safe_print(f"       体积 {total_before // 1024:.0f} KB  ->  "
                   f"{total_after // 1024:.0f} KB ({ratio:.1f}%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
