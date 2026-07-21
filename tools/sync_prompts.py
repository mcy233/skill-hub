#!/usr/bin/env python3
"""从 generation-plan.json 提取缺失槽位，补全 prompts.yml"""
import yaml, json
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent.parent / "sfx-pipeline"

plan = json.load(open(PIPELINE / "generation-plan.json", encoding="utf-8"))
prompts = yaml.safe_load(open(PIPELINE / "prompts.yml", encoding="utf-8"))

if "slots" not in prompts:
    prompts["slots"] = {}

existing = set(prompts["slots"].keys())

# 风格映射
def pick_style(cat, type_, priority):
    if cat in ("combat", "action"): return "gamma"
    if cat in ("ui",): return "alpha"
    if cat in ("progression", "reward"): return "beta"
    if type_ == "ambient" or "ambient" in cat: return "beta"
    if type_ == "bgm" or cat in ("music", "theme"): return "beta"
    return "alpha"

# 类型映射
def pick_type(cat, type_, prompt):
    if type_ == "ambient": return "ambient_loop"
    if type_ == "bgm" or cat in ("music", "theme"): return "bgm_loop"
    if cat == "combat": return "combat_impact"
    if cat == "progression": return "progression_chime"
    if cat == "reward": return "reward_chime"
    if cat == "ui":
        if "whoosh" in prompt.lower(): return "ui_whoosh"
        if "confirm" in prompt.lower() or "lock" in prompt.lower(): return "ui_confirm"
        return "ui_click"
    return "ui_click"

# 推断 category
def infer_category(id, prompt, type_):
    pl = prompt.lower()
    if type_ == "ambient": return "ambient"
    if type_ == "bgm" or any(k in pl for k in ["theme", "loop", "esports", "management"]): return "theme"
    if any(k in id for k in ["kill", "battle", "counter", "defeat", "objective", "tower", "r-", "sr", "ssr", "arena", "bp", "qte"]): return "combat"
    if any(k in id for k in ["level", "star", "milestone", "coin", "recruit", "ticket", "postcard", "ten-pull", "unlock"]): return "progression"
    if any(k in id for k in ["modal", "click", "hover", "confirm", "cancel", "navigate", "toast", "discard", "menu", "card"]): return "ui"
    return "ui"

added = 0
for asset in plan.get("assets", []):
    sid = asset["id"]
    if sid in existing: continue
    if not asset.get("prompt"): continue
    cat = infer_category(sid, asset["prompt"], asset.get("type", "sfx"))
    style = pick_style(cat, asset.get("type"), asset.get("priority"))
    type_ = pick_type(cat, asset.get("type"), asset["prompt"])
    dur = asset.get("duration") or 1.5
    prompts["slots"][sid] = {
        "type": type_,
        "style": style,
        "description": asset["prompt"],
        "duration": dur,
    }
    added += 1

# 写回
with open(PIPELINE / "prompts.yml", "w", encoding="utf-8") as f:
    yaml.dump(prompts, f, allow_unicode=True, sort_keys=False, default_flow_style=False, width=120)

print(f"已添加 {added} 个 slot，共 {len(prompts['slots'])} 个")
