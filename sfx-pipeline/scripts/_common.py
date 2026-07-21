# -*- coding: utf-8 -*-
"""
SFX Pipeline 公共工具：
  - 加载 yml / .env
  - 构造最终 prompt（拼接 style-bible 的 descriptors / forbidden）
  - 路径解析
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import yaml  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "cache"
MASTERED_DIR = ROOT / "mastered"
AUDITION_DIR = ROOT / "audition"


def load_env() -> None:
    """解析 .env 文件（简易版，不引入 python-dotenv 依赖）。"""
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    with env_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


def load_yaml(name: str) -> dict:
    path = ROOT / name
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


MAX_PROMPT_CHARS = 440  # ElevenLabs SFX API 硬上限 450，留 10 字冗余


def _compact_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def build_final_prompt(
    slot_name: str,
    slot_cfg: dict,
    templates: dict,
    style_bible: dict,
) -> tuple[str, str, float]:
    """
    组合一条最终 prompt。ElevenLabs 限制 450 字符，所以按优先级逐层拼接，
    超限时会自动砍掉低优先级的 forbidden / references 子句。

    返回: (final_prompt, category, duration_seconds)
    """
    type_name = slot_cfg["type"]
    style_name = slot_cfg["style"]

    tmpl = templates[type_name]
    style = style_bible["styles"][style_name]

    duration = float(slot_cfg.get("duration", tmpl.get("default_duration", 1.0)))
    category = tmpl.get("category", "ui")

    desc = _compact_whitespace(str(slot_cfg.get("description", "")))
    # 优先级 1：核心描述（必保留）
    core = desc

    # 优先级 2：风格 descriptors（取前 3 条，拼成一句）
    style_descriptors = style.get("descriptors", [])[:3]
    palette = (
        "Palette: " + ", ".join(style_descriptors) + "."
        if style_descriptors
        else ""
    )

    # 优先级 3：参考游戏（只取 1 条最能说明问题的）
    refs = style.get("references", [])
    ref_line = f"Feel like {refs[0]}." if refs else ""

    # 优先级 4：禁止清单（合并 style + global，各取前 2 条）
    style_forbidden = style.get("forbidden", [])[:2]
    global_forbidden = style_bible.get("global_forbidden", [])[:2]
    forbidden_all = style_forbidden + global_forbidden
    forbidden_line = (
        "No " + ", no ".join(forbidden_all) + "."
        if forbidden_all
        else ""
    )

    # 逐层拼接，超长时从低优先级开始砍
    layers = [core, palette, ref_line, forbidden_line]
    while True:
        prompt = _compact_whitespace(" ".join(p for p in layers if p))
        if len(prompt) <= MAX_PROMPT_CHARS or len(layers) <= 1:
            break
        layers.pop()  # 砍掉最末层

    # 如果砍到只剩 core 仍然超长，做硬截断（罕见情况）
    if len(prompt) > MAX_PROMPT_CHARS:
        prompt = prompt[: MAX_PROMPT_CHARS - 3].rstrip() + "..."

    return prompt, category, duration


def ensure_dir(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    return p


def safe_print(msg: str) -> None:
    """Windows 控制台 GBK 不支持部分 Unicode 时的保护。"""
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode("ascii", "replace").decode("ascii"))
    sys.stdout.flush()
