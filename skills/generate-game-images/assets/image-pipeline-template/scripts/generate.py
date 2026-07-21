"""Generate raster image candidates through OpenRouter image-output models."""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
from datetime import datetime
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import RAW_DIR, build_prompt, ensure_dir, load_env, load_yaml, safe_name, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--slot", nargs="*", default=None)
    parser.add_argument("--variants", type=int, default=1)
    parser.add_argument("--model", default=None)
    parser.add_argument("--aspect-ratio", default=None)
    parser.add_argument("--image-size", default=None)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def decode_data_url(url: str) -> tuple[bytes, str]:
    if not url.startswith("data:") or ";base64," not in url:
        raise ValueError("OpenRouter image response is not a base64 data URL.")
    header, encoded = url.split(",", 1)
    mime_type = header[5:].split(";", 1)[0] or "image/png"
    suffix = mimetypes.guess_extension(mime_type) or ".png"
    if suffix == ".jpe":
        suffix = ".jpg"
    return base64.b64decode(encoded), suffix


def generate(endpoint: str, api_key: str, provider: dict, model: str, prompt: str, config: dict) -> dict:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if provider.get("app_url"):
        headers["HTTP-Referer"] = provider["app_url"]
    if provider.get("app_title"):
        headers["X-Title"] = provider["app_title"]
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "modalities": provider.get("modalities", ["image", "text"]),
        "image_config": config,
        "stream": False,
    }
    response = requests.post(endpoint, headers=headers, json=payload, timeout=180)
    if response.status_code != 200:
        raise RuntimeError(f"OpenRouter returned {response.status_code}: {response.text[:500]}")
    return response.json()


def main() -> int:
    args = parse_args()
    load_env()
    style = load_yaml("style-bible.yml")
    prompts = load_yaml("prompts.yml").get("slots", {})
    provider = load_yaml("providers.yml")["providers"]["openrouter"]
    model = args.model or provider["model"]
    selected = args.slot or list(prompts)
    selected = [name for name in selected if name in prompts]
    if not selected:
        print("[ERR] No valid slots selected.")
        return 1

    key = os.environ.get(provider["api_key_env"])
    if not key and not args.dry_run:
        print(f"[FATAL] Missing {provider['api_key_env']}; create .env before generation.")
        return 2

    for slot_name in selected:
        slot = prompts[slot_name]
        prompt = build_prompt(slot_name, slot, style)
        image_config = dict(provider.get("image_config", {}))
        image_config["aspect_ratio"] = args.aspect_ratio or slot.get("aspect_ratio", "1:1")
        if args.image_size:
            image_config["image_size"] = args.image_size
        print(f"Slot [{slot_name}] model={model} config={json.dumps(image_config)}")
        print(f"Prompt: {prompt[:240]}{'...' if len(prompt) > 240 else ''}")
        if args.dry_run:
            print("(dry-run: skipping OpenRouter request)\n")
            continue

        slot_dir = ensure_dir(RAW_DIR / safe_name(slot_name))
        meta_path = slot_dir / "meta.json"
        metadata = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else []
        for variant in range(1, max(1, args.variants) + 1):
            result = generate(provider["endpoint"], key, provider, model, prompt, image_config)
            images = result.get("choices", [{}])[0].get("message", {}).get("images", [])
            if not images:
                raise RuntimeError("OpenRouter response did not contain generated images.")
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            for index, item in enumerate(images, start=1):
                raw_bytes, suffix = decode_data_url(item["image_url"]["url"])
                filename = f"{stamp}-v{variant}-{index}{suffix}"
                (slot_dir / filename).write_bytes(raw_bytes)
                metadata.append({
                    "file": filename,
                    "slot": slot_name,
                    "model": model,
                    "prompt": prompt,
                    "image_config": image_config,
                    "generated_at": datetime.now().isoformat(timespec="seconds"),
                    "size_bytes": len(raw_bytes),
                })
                print(f"[OK] {slot_name}: {filename} ({len(raw_bytes) // 1024} KB)")
        write_json(meta_path, metadata)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
