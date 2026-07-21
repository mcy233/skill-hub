# -*- coding: utf-8 -*-
"""
panel.py - generation-plan.json driven audio workbench.

Features:
    - Batch generate assets from generation-plan.json.
    - Generate multiple candidates for the same asset.
    - Audition raw/mastered candidates in a local browser panel.
    - Pick the final candidate per asset.
    - Delete unsatisfactory candidates.
    - Deploy picked files to their planned output paths.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import requests  # type: ignore

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import CACHE_DIR, MASTERED_DIR, ROOT, ensure_dir, load_env, load_yaml, safe_print  # noqa: E402


PLAN_PATH = ROOT / "generation-plan.json"
PICKS_PATH = ROOT / "picks.json"
AUDITION_HTML = ROOT / "audition.html"
PROJECT_ROOT = ROOT.parents[1]
ELEVENLABS_MAX_DURATION = 22.0

UI_IDS = {
    "click",
    "hover",
    "confirm",
    "cancel",
    "navigate",
    "toast",
    "modal-open",
    "modal-close",
    "card-flip",
    "card-play",
    "discard",
    "qte-tap",
}
COMBAT_IDS = {
    "battle-start",
    "ban",
    "pick",
    "kill",
    "tower",
    "objective",
    "counter-win",
    "counter-lose",
    "victory-sting",
    "defeat-sting",
    "crowd-cheer",
    "qte-perfect",
}


def rel_path(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def load_plan() -> list[dict]:
    if not PLAN_PATH.exists():
        raise FileNotFoundError(f"{PLAN_PATH} does not exist")
    data = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    return list(data.get("assets", []))


def load_picks() -> dict:
    if not PICKS_PATH.exists():
        return {}
    try:
        return json.loads(PICKS_PATH.read_text(encoding="utf-8"))
    except Exception:  # pylint: disable=broad-except
        return {}


def save_picks(picks: dict) -> None:
    PICKS_PATH.write_text(json.dumps(picks, ensure_ascii=False, indent=2), encoding="utf-8")


def load_provider() -> dict:
    providers = load_yaml("providers.yml")
    return providers["providers"]["elevenlabs"]


def asset_category(asset: dict) -> str:
    if asset["type"] == "bgm":
        return "bgm"
    if asset["type"] == "ambient":
        return "ambient"
    asset_id = asset["id"]
    if asset_id in COMBAT_IDS:
        return "combat"
    if asset_id in UI_IDS:
        return "ui"
    return "progression"


def duration_for_api(asset: dict) -> tuple[float, bool]:
    requested = float(asset.get("durationSeconds", 1.0))
    return round(max(0.5, min(requested, ELEVENLABS_MAX_DURATION)), 2), requested > ELEVENLABS_MAX_DURATION


def call_elevenlabs(asset: dict, prompt_influence: float) -> bytes:
    load_env()
    provider = load_provider()
    api_key = os.environ.get(provider["api_key_env"])
    if not api_key:
        raise RuntimeError(f"环境变量 {provider['api_key_env']} 未设置，请先配置 tools/sfx-pipeline/.env")

    duration, _ = duration_for_api(asset)
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    body = {
        "text": asset["prompt"],
        "duration_seconds": duration,
        "prompt_influence": round(float(prompt_influence), 2),
    }
    resp = requests.post(provider["endpoint"], headers=headers, json=body, timeout=180)
    if resp.status_code != HTTPStatus.OK:
        try:
            detail = resp.json()
        except Exception:  # pylint: disable=broad-except
            detail = resp.text
        raise RuntimeError(f"ElevenLabs API 返回 {resp.status_code}: {detail}")
    return resp.content


def build_generic_filter(asset: dict) -> str:
    category = asset_category(asset)
    if category == "ambient":
        target_lufs = -22
        true_peak = -2.0
        filters = ["highpass=f=35", "lowpass=f=14000"]
    elif category == "bgm":
        target_lufs = -18
        true_peak = -1.5
        filters = ["highpass=f=40", "lowpass=f=16000"]
    else:
        style_bible = load_yaml("style-bible.yml")
        loudness_key = category if category in style_bible["loudness"] else "ui"
        loudness = style_bible["loudness"][loudness_key]
        target_lufs = loudness["target_lufs"]
        true_peak = loudness["true_peak_dbfs"]
        eq = dict(style_bible["styles"]["gamma"].get("eq_contour", {}) or {})
        overrides = style_bible["styles"]["gamma"].get("eq_overrides", {}).get(loudness_key)
        if overrides:
            eq.update(overrides)
        filters = []
        if eq.get("hp_hz"):
            filters.append(f"highpass=f={eq['hp_hz']}")
        if eq.get("lp_hz"):
            filters.append(f"lowpass=f={eq['lp_hz']}")
        if eq.get("presence_freq_hz") and eq.get("presence_boost_db"):
            filters.append(
                f"equalizer=f={eq['presence_freq_hz']}:t=q:w=1.2:g={eq['presence_boost_db']}"
            )
        if eq.get("low_mud_freq_hz") and eq.get("low_mud_cut_db"):
            filters.append(
                f"equalizer=f={eq['low_mud_freq_hz']}:t=q:w=1.5:g={eq['low_mud_cut_db']}"
            )
        if eq.get("sub_freq_hz") and eq.get("sub_boost_db"):
            filters.append(f"equalizer=f={eq['sub_freq_hz']}:t=q:w=1.0:g={eq['sub_boost_db']}")

    filters.insert(0, "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02:detection=peak")
    filters.append(f"loudnorm=I={target_lufs}:TP={true_peak}:LRA=7")
    filters.append("alimiter=limit=0.95:level=disabled")
    filters.append("aformat=channel_layouts=stereo,aresample=44100")
    return ",".join(filters)


def master_candidate(asset: dict, raw_path: Path) -> Path | None:
    ensure_dir(MASTERED_DIR)
    mastered = MASTERED_DIR / f"{asset['id']}__{raw_path.stem}.mp3"
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(raw_path),
        "-af",
        build_generic_filter(asset),
        "-codec:a",
        "libmp3lame",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        "-ac",
        "2",
        str(mastered),
    ]
    try:
        result = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=90)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return mastered


def read_meta(asset_id: str) -> list[dict]:
    meta_path = CACHE_DIR / asset_id / "meta.json"
    if not meta_path.exists():
        return []
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:  # pylint: disable=broad-except
        return []


def write_meta(asset_id: str, rows: list[dict]) -> None:
    slot_dir = ensure_dir(CACHE_DIR / asset_id)
    (slot_dir / "meta.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def import_deployed_candidate(asset: dict) -> dict:
    """Copy the currently deployed file into the candidate pool for A/B comparison."""
    asset_id = asset["id"]
    deployed_path = PROJECT_ROOT / asset["output"]
    if not deployed_path.exists():
        return {"exists": False, "size_bytes": 0, "candidate_rel": None}

    slot_dir = ensure_dir(CACHE_DIR / asset_id)
    raw_path = slot_dir / "deployed-current.mp3"
    mastered_path = ensure_dir(MASTERED_DIR) / f"{asset_id}__deployed-current.mp3"

    needs_copy = (
        not raw_path.exists()
        or raw_path.stat().st_size != deployed_path.stat().st_size
        or raw_path.stat().st_mtime < deployed_path.stat().st_mtime
    )
    if needs_copy:
        shutil.copy2(deployed_path, raw_path)
        shutil.copy2(deployed_path, mastered_path)

    meta_rows = read_meta(asset_id)
    deployed_row = {
        "file": raw_path.name,
        "id": asset_id,
        "type": asset["type"],
        "priority": asset["priority"],
        "output": asset["output"],
        "category": asset_category(asset),
        "duration_req": asset.get("durationSeconds"),
        "prompt_influence": None,
        "prompt": asset["prompt"],
        "generated_at": datetime.fromtimestamp(deployed_path.stat().st_mtime).isoformat(timespec="seconds"),
        "size_bytes": deployed_path.stat().st_size,
        "source": "deployed",
        "raw_rel": rel_path(raw_path),
        "mastered_rel": rel_path(mastered_path),
    }
    meta_rows = [row for row in meta_rows if row.get("file") != raw_path.name]
    meta_rows.append(deployed_row)
    write_meta(asset_id, meta_rows)

    return {
        "exists": True,
        "size_bytes": deployed_path.stat().st_size,
        "candidate_rel": rel_path(mastered_path),
    }


def generate_asset(asset: dict, count: int, prompt_influences: list[float]) -> list[dict]:
    asset_id = asset["id"]
    slot_dir = ensure_dir(CACHE_DIR / asset_id)
    meta_rows = read_meta(asset_id)
    generated = []
    ts = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    duration, duration_clamped = duration_for_api(asset)

    for idx in range(count):
        pi = prompt_influences[idx % len(prompt_influences)]
        fname = f"{ts}-v{idx + 1}-pi{int(pi * 100):02d}.mp3"
        raw_path = slot_dir / fname
        started = time.time()
        audio = call_elevenlabs(asset, pi)
        raw_path.write_bytes(audio)
        mastered = master_candidate(asset, raw_path)
        row = {
            "file": fname,
            "id": asset_id,
            "type": asset["type"],
            "priority": asset["priority"],
            "output": asset["output"],
            "category": asset_category(asset),
            "duration_req": asset.get("durationSeconds"),
            "duration_api": duration,
            "duration_clamped": duration_clamped,
            "prompt_influence": pi,
            "prompt": asset["prompt"],
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "size_bytes": len(audio),
            "elapsed_seconds": round(time.time() - started, 1),
            "raw_rel": rel_path(raw_path),
            "mastered_rel": rel_path(mastered) if mastered else None,
        }
        meta_rows.append(row)
        generated.append(row)

    write_meta(asset_id, meta_rows)
    return generated


def candidates_for(asset: dict) -> list[dict]:
    asset_id = asset["id"]
    rows = read_meta(asset_id)
    by_file = {r.get("file"): r for r in rows}
    slot_dir = CACHE_DIR / asset_id
    candidates = []
    if not slot_dir.exists():
        return candidates

    for raw_path in sorted(slot_dir.glob("*.mp3"), key=lambda p: p.stat().st_mtime, reverse=True):
        row = dict(by_file.get(raw_path.name, {}))
        mastered = MASTERED_DIR / f"{asset_id}__{raw_path.stem}.mp3"
        row.update(
            {
                "id": asset_id,
                "raw_rel": rel_path(raw_path),
                "mastered_rel": rel_path(mastered) if mastered.exists() else None,
                "file": raw_path.name,
                "size_bytes": raw_path.stat().st_size,
                "mtime": raw_path.stat().st_mtime,
            }
        )
        candidates.append(row)
    return candidates


def build_state() -> dict:
    assets = load_plan()
    picks = load_picks()
    by_id = {asset["id"]: asset for asset in assets}
    deployed = {}
    for asset in assets:
        deployed[asset["id"]] = import_deployed_candidate(asset)
    load_env()
    provider = load_provider()
    return {
        "assets": assets,
        "assetById": by_id,
        "candidates": {asset["id"]: candidates_for(asset) for asset in assets},
        "picks": picks,
        "deployed": deployed,
        "apiKeyConfigured": bool(os.environ.get(provider["api_key_env"])),
        "maxDurationSeconds": ELEVENLABS_MAX_DURATION,
    }


def delete_candidate(asset_id: str, raw_rel: str | None, mastered_rel: str | None) -> dict:
    removed = []
    for rel in [raw_rel, mastered_rel]:
        if not rel:
            continue
        path = (ROOT / rel).resolve()
        if ROOT.resolve() not in path.parents:
            raise RuntimeError("拒绝删除工具链目录外的文件")
        if path.exists():
            path.unlink()
            removed.append(rel)

    meta_rows = read_meta(asset_id)
    if raw_rel:
        raw_name = Path(raw_rel).name
        meta_rows = [r for r in meta_rows if r.get("file") != raw_name]
        write_meta(asset_id, meta_rows)

    picks = load_picks()
    if picks.get(asset_id) in {raw_rel, mastered_rel}:
        del picks[asset_id]
        save_picks(picks)
    return {"removed": removed}


def deploy_picks(ids: list[str] | None = None) -> list[dict]:
    assets = load_plan()
    picks = load_picks()
    wanted = set(ids or picks.keys())
    results = []
    for asset in assets:
        asset_id = asset["id"]
        if asset_id not in wanted:
            continue
        picked_rel = picks.get(asset_id)
        if not picked_rel:
            results.append({"id": asset_id, "ok": False, "message": "未选择候选"})
            continue
        src = ROOT / picked_rel
        if not src.exists():
            results.append({"id": asset_id, "ok": False, "message": f"候选不存在: {picked_rel}"})
            continue
        dst = PROJECT_ROOT / asset["output"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        results.append({"id": asset_id, "ok": True, "output": asset["output"], "bytes": dst.stat().st_size})
    return results


HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <title>音频生成与筛选面板</title>
  <style>
    :root { --bg:#090d15; --card:#141a25; --card2:#0f1420; --fg:#edf1f8; --muted:#8d99ad; --line:#273144; --blue:#59b7ff; --green:#68d391; --red:#ff7b7b; --gold:#f6c85f; }
    * { box-sizing: border-box; }
    body { margin:0; padding:28px 34px 80px; background:var(--bg); color:var(--fg); font-family:"Microsoft YaHei", system-ui, sans-serif; }
    h1 { margin:0 0 8px; font-size:26px; }
    .hint { color:var(--muted); line-height:1.7; margin:0 0 22px; max-width:980px; }
    .toolbar { position:sticky; top:0; z-index:5; display:flex; gap:10px; flex-wrap:wrap; align-items:center; padding:14px; margin:0 0 20px; background:rgba(15,20,32,.94); border:1px solid var(--line); border-radius:14px; backdrop-filter: blur(10px); }
    input, select, button { border-radius:8px; border:1px solid var(--line); background:#0b111d; color:var(--fg); padding:8px 10px; font-size:13px; }
    input[type="number"] { width:70px; }
    button { cursor:pointer; font-weight:700; }
    button.primary { background:var(--blue); color:#07101c; border-color:var(--blue); }
    button.good { background:var(--green); color:#07101c; border-color:var(--green); }
    button.danger { background:#35171d; color:#ffb4b4; border-color:#79313c; }
    button:disabled { opacity:.45; cursor:not-allowed; }
    .pill { display:inline-flex; gap:6px; align-items:center; padding:7px 9px; border:1px solid var(--line); border-radius:999px; color:var(--muted); font-size:12px; }
    #status { color:var(--gold); min-height:22px; flex:1; }
    .grid { display:grid; grid-template-columns: repeat(auto-fill, minmax(520px, 1fr)); gap:18px; }
    .asset { background:var(--card); border:1px solid var(--line); border-radius:14px; overflow:hidden; }
    .asset header { display:flex; align-items:center; gap:10px; padding:14px 16px; background:var(--card2); border-bottom:1px solid var(--line); }
    .asset h2 { margin:0; font-size:18px; font-family:Consolas, monospace; }
    .meta { display:flex; gap:6px; flex-wrap:wrap; margin-left:auto; }
    .tag { padding:3px 8px; border-radius:999px; font-size:12px; background:#20283a; color:#b9c4d8; }
    .tag.p0 { background:#3a1c28; color:#ff9db8; }
    .tag.ready { background:#173326; color:#88e0aa; }
    .tag.todo { background:#332b16; color:#ffd776; }
    .body { padding:14px 16px; }
    details { margin-bottom:12px; color:var(--muted); }
    pre { white-space:pre-wrap; background:#0a0f19; border:1px solid var(--line); border-radius:10px; padding:10px; color:#b8c1d4; max-height:130px; overflow:auto; }
    .actions { display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin-bottom:12px; }
    table { width:100%; border-collapse:collapse; font-size:12px; }
    th,td { border-top:1px solid var(--line); padding:8px 5px; text-align:left; vertical-align:middle; }
    th { color:var(--muted); font-weight:500; }
    audio { width:170px; height:30px; }
    .picked { outline:2px solid var(--green); }
    .small { color:var(--muted); font-size:12px; }
    .empty { color:var(--muted); padding:12px 0; }
  </style>
</head>
<body>
  <h1>音频生成与筛选面板</h1>
  <p class="hint">数据源为 <code>generation-plan.json</code>。可以批量生成候选、给单个音效追加多次生成、试听后选择最终文件、删除不满意候选，并部署到计划里的输出路径。</p>

  <div class="toolbar">
    <label class="pill"><input type="checkbox" id="selectVisible"> 选择当前筛选</label>
    <select id="typeFilter"><option value="">全部类型</option><option value="sfx">SFX</option><option value="bgm">BGM</option><option value="ambient">Ambient</option></select>
    <select id="priorityFilter"><option value="">全部优先级</option><option>P0</option><option>P1</option><option>P2</option><option>P3</option></select>
    <select id="readyFilter"><option value="">全部接入状态</option><option value="true">代码已读取文件</option><option value="false">还需补代码</option></select>
    <input id="search" placeholder="搜索 id / prompt">
    <span class="pill">每个生成 <input id="count" type="number" min="1" max="10" value="3"></span>
    <span class="pill">influence <input id="influence" type="number" min="0" max="1" step="0.05" value="0.5"></span>
    <button class="primary" id="generateSelected">生成选中</button>
    <button id="generateMissing">生成当前筛选缺失项</button>
    <button id="generateAllMissing">补齐全部未生成</button>
    <button class="good" id="deployPicked">部署已选择</button>
    <span id="status"></span>
  </div>

  <div id="summary" class="hint"></div>
  <main id="grid" class="grid"></main>

<script>
let state = null;
let visibleIds = [];
const $ = (id) => document.getElementById(id);

function setStatus(text) { $("status").textContent = text || ""; }
function pickedFile(id) { return state.picks && state.picks[id]; }
function candidatePlayable(c) { return c.mastered_rel || c.raw_rel; }

async function api(path, body) {
  const resp = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: body ? {"Content-Type": "application/json"} : undefined,
    body: body ? JSON.stringify(body) : undefined
  });
  const data = await resp.json();
  if (!resp.ok || data.ok === false) throw new Error(data.error || data.message || "请求失败");
  return data;
}

async function load() {
  state = await api("/api/state");
  render();
}

function filteredAssets() {
  const type = $("typeFilter").value;
  const priority = $("priorityFilter").value;
  const ready = $("readyFilter").value;
  const q = $("search").value.trim().toLowerCase();
  return state.assets.filter(a => {
    if (type && a.type !== type) return false;
    if (priority && a.priority !== priority) return false;
    if (ready && String(a.codeReady) !== ready) return false;
    if (q && !(a.id.toLowerCase().includes(q) || a.prompt.toLowerCase().includes(q))) return false;
    return true;
  });
}

function render() {
  const assets = filteredAssets();
  visibleIds = assets.map(a => a.id);
  const selected = new Set([...document.querySelectorAll(".asset-check:checked")].map(x => x.value));
  $("summary").innerHTML = `共 ${state.assets.length} 项，当前显示 ${assets.length} 项。API Key：${state.apiKeyConfigured ? "已配置" : "<b style='color:#ff7b7b'>未配置</b>"}。ElevenLabs Sound Generation 单次时长上限按 ${state.maxDurationSeconds}s 处理，超过的 BGM/Ambient 会按上限生成候选。`;
  $("grid").innerHTML = assets.map(a => {
    const list = state.candidates[a.id] || [];
    const deployed = state.deployed[a.id] || {};
    const rows = list.map(c => {
      const playable = candidatePlayable(c);
      const isPicked = pickedFile(a.id) === playable || pickedFile(a.id) === c.raw_rel || pickedFile(a.id) === c.mastered_rel;
      const source = c.source === "deployed" ? "已部署备份" : "生成候选";
      return `<tr class="${isPicked ? "picked" : ""}">
        <td class="small">${c.file || ""}<br>${source} · pi=${c.prompt_influence ?? "-"}<br>${c.generated_at || ""}</td>
        <td>${c.raw_rel ? `<audio controls preload="none" src="${c.raw_rel}"></audio>` : ""}</td>
        <td>${c.mastered_rel ? `<audio controls preload="none" src="${c.mastered_rel}"></audio>` : "<span class='small'>无 ffmpeg 后处理</span>"}</td>
        <td>
          <button onclick="pick('${a.id}', '${playable}')">选定</button>
          <button class="danger" onclick="delCandidate('${a.id}', '${c.raw_rel || ""}', '${c.mastered_rel || ""}')">删除</button>
        </td>
      </tr>`;
    }).join("");
    return `<section class="asset" data-id="${a.id}">
      <header>
        <input class="asset-check" type="checkbox" value="${a.id}" ${selected.has(a.id) ? "checked" : ""}>
        <h2>${a.id}</h2>
        <div class="meta">
          <span class="tag">${a.type}</span>
          <span class="tag ${a.priority === "P0" ? "p0" : ""}">${a.priority}</span>
          <span class="tag ${a.codeReady ? "ready" : "todo"}">${a.codeReady ? "已接入" : "需补代码"}</span>
          <span class="tag">${list.length} 候选</span>
          <span class="tag">${deployed.exists ? "已部署" : "未部署"}</span>
        </div>
      </header>
      <div class="body">
        <div class="small">输出：<code>${a.output}</code> · 目标时长：${a.durationSeconds}s</div>
        <details><summary>查看 prompt</summary><pre>${a.prompt}</pre></details>
        <div class="actions">
          <button class="primary" onclick="generateIds(['${a.id}'])">为此项追加生成</button>
          ${pickedFile(a.id) ? `<button class="good" onclick="deployIds(['${a.id}'])">部署此项</button><span class="small">已选：${pickedFile(a.id).split('/').pop()}</span>` : "<span class='small'>尚未选定</span>"}
        </div>
        ${rows ? `<table><thead><tr><th>候选</th><th>原始</th><th>后处理</th><th>操作</th></tr></thead><tbody>${rows}</tbody></table>` : "<div class='empty'>还没有候选，点击生成。</div>"}
      </div>
    </section>`;
  }).join("");
}

function selectedIds() {
  return [...document.querySelectorAll(".asset-check:checked")].map(x => x.value);
}

async function generateIds(ids) {
  const count = Math.max(1, Math.min(10, Number($("count").value || 1)));
  const influence = Math.max(0, Math.min(1, Number($("influence").value || 0.5)));
  const total = ids.length * count;
  let done = 0;
  setStatus(`生成中：0/${total}`);
  try {
    for (const id of ids) {
      for (let i = 0; i < count; i += 1) {
        setStatus(`生成中：${done}/${total} · 当前 ${id} 第 ${i + 1}/${count} 条`);
        await api("/api/generate", {ids: [id], count: 1, promptInfluence: influence});
        done += 1;
        setStatus(`已完成：${done}/${total} · ${id}`);
        await load();
      }
    }
    setStatus(`完成：生成 ${done} 条候选`);
  } catch (e) {
    setStatus(`失败：已完成 ${done}/${total}，${e.message}`);
    await load();
  }
}

async function pick(id, file) {
  await api("/api/pick", {id, file});
  await load();
}

async function delCandidate(id, rawRel, masteredRel) {
  if (!confirm("确定删除这条候选吗？原始和后处理文件都会删除。")) return;
  await api("/api/delete", {id, rawRel, masteredRel});
  await load();
}

async function deployIds(ids) {
  setStatus("部署中...");
  const res = await api("/api/deploy", {ids});
  const ok = res.results.filter(r => r.ok).length;
  setStatus(`部署完成：${ok}/${res.results.length}`);
  await load();
}

function toggleButtons(disabled) {
  document.querySelectorAll("button").forEach(b => b.disabled = disabled);
}

$("generateSelected").onclick = () => {
  const ids = selectedIds();
  if (!ids.length) return setStatus("请先勾选要生成的项目");
  generateIds(ids);
};
$("generateMissing").onclick = () => {
  const ids = filteredAssets().filter(a => !(state.candidates[a.id] || []).length).map(a => a.id);
  if (!ids.length) return setStatus("当前筛选下没有缺失候选的项目");
  generateIds(ids);
};
$("generateAllMissing").onclick = () => {
  const ids = state.assets.filter(a => !(state.candidates[a.id] || []).length).map(a => a.id);
  if (!ids.length) return setStatus("全部项目都已经有候选了");
  generateIds(ids);
};
$("deployPicked").onclick = () => deployIds(Object.keys(state.picks || {}));
$("selectVisible").onchange = (e) => {
  document.querySelectorAll(".asset-check").forEach(c => c.checked = e.target.checked);
};
["typeFilter", "priorityFilter", "readyFilter", "search"].forEach(id => $(id).addEventListener("input", render));

load().catch(e => setStatus(`初始化失败：${e.message}`));
</script>
</body>
</html>
"""


class PanelHandler(SimpleHTTPRequestHandler):
    def _json(self, data: dict, status: int = 200) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/state":
            try:
                self._json(build_state())
            except Exception as err:  # pylint: disable=broad-except
                self._json({"ok": False, "error": str(err)}, 500)
            return
        super().do_GET()

    def do_POST(self):  # noqa: N802
        parsed = urlparse(self.path)
        try:
            body = self._body()
            if parsed.path == "/api/generate":
                assets = {asset["id"]: asset for asset in load_plan()}
                ids = [asset_id for asset_id in body.get("ids", []) if asset_id in assets]
                if not ids:
                    raise RuntimeError("没有有效的生成目标")
                count = max(1, min(10, int(body.get("count", 1))))
                pi = float(body.get("promptInfluence", 0.5))
                generated = []
                for asset_id in ids:
                    generated.extend(generate_asset(assets[asset_id], count, [pi]))
                self._json({"ok": True, "generated": generated})
                return
            if parsed.path == "/api/pick":
                picks = load_picks()
                picks[body["id"]] = body["file"]
                save_picks(picks)
                self._json({"ok": True, "picks": picks})
                return
            if parsed.path == "/api/delete":
                result = delete_candidate(body["id"], body.get("rawRel"), body.get("masteredRel"))
                self._json({"ok": True, **result})
                return
            if parsed.path == "/api/deploy":
                results = deploy_picks(body.get("ids"))
                self._json({"ok": True, "results": results})
                return
            self._json({"ok": False, "error": "not found"}, 404)
        except Exception as err:  # pylint: disable=broad-except
            self._json({"ok": False, "error": str(err)}, 500)

    def log_message(self, fmt, *args):  # noqa: A003
        pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5188)
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--render-only", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not PLAN_PATH.exists():
        safe_print("[FATAL] generation-plan.json 不存在，请先生成计划。")
        return 2
    AUDITION_HTML.write_text(HTML, encoding="utf-8")
    safe_print(f"[OK] audition.html 已生成：{AUDITION_HTML}")

    if args.render_only:
        return 0

    if not PICKS_PATH.exists():
        save_picks({})

    os.chdir(ROOT)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), PanelHandler)
    url = f"http://127.0.0.1:{args.port}/audition.html"
    safe_print(f"[LISTEN] {url}  （Ctrl+C 退出）")
    if not args.no_open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        safe_print("\n[EXIT] 服务器已关闭")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
