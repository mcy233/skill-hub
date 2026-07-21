"""Shared helpers for the OpenRouter image asset pipeline."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "raw"
PROCESSED_DIR = ROOT / "processed"


def load_env() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_yaml(filename: str) -> dict:
    with (ROOT / filename).open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_name(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-_").lower()
    return cleaned or "image"


def build_prompt(slot_name: str, slot: dict, style: dict) -> str:
    identity = style.get("visual_identity", {})
    parts = [
        identity.get("prefix", ""),
        slot.get("description", ""),
        identity.get("negative", ""),
    ]
    return " ".join(part.strip() for part in parts if part and part.strip())


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
