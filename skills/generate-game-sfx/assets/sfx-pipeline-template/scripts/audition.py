# -*- coding: utf-8 -*-
"""
audition.py — 生成一个本地试听 HTML 页 + 启动极简 HTTP 服务。

浏览器打开后，按 slot 分组显示：
    · 原始候选 vs 后处理版本 并排对比
    · 显示 prompt / style / prompt_influence
    · 点击 "选定" 会把结果写入 picks.json

用法：
    python scripts/audition.py           # 默认端口 5188
    python scripts/audition.py --port 8000
"""

from __future__ import annotations

import argparse
import http.server
import json
import socketserver
import sys
import threading
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import MASTERED_DIR, ROOT, safe_print  # noqa: E402

PICKS_PATH = ROOT / "picks.json"
INDEX_PATH = ROOT / "master_index.json"
AUDITION_HTML = ROOT / "audition.html"


STYLE_BADGES = {
    "alpha": ("α VALORANT", "#4ea8de"),
    "beta": ("β 原神式", "#f0c040"),
    "gamma": ("γ LoL赛事", "#d94c8f"),
}

CATEGORY_LABELS = {
    "ui": ("🖱 UI 交互", "#4ea8de"),
    "combat": ("⚔ 战斗 / BP", "#e06b6b"),
    "progression": ("⭐ 养成 / 奖励", "#f0c040"),
}

CATEGORY_ORDER = ["ui", "combat", "progression"]


def render_html(rows: list[dict]) -> str:
    # 按 slot 聚合
    by_slot: dict[str, list[dict]] = {}
    for r in rows:
        by_slot.setdefault(r["slot"], []).append(r)

    # 按 category 再分组
    by_cat: dict[str, list[str]] = {}
    for slot, items in by_slot.items():
        cat = items[0].get("category", "ui")
        by_cat.setdefault(cat, []).append(slot)

    # 按固定顺序排列
    ordered_sections: list[tuple[str, list[str]]] = []
    for cat in CATEGORY_ORDER:
        if cat in by_cat:
            ordered_sections.append((cat, sorted(by_cat[cat])))
    for cat, slots in by_cat.items():
        if cat not in CATEGORY_ORDER:
            ordered_sections.append((cat, sorted(slots)))

    # 快速跳转导航
    nav_items = []
    for cat, slots in ordered_sections:
        label, color = CATEGORY_LABELS.get(cat, (cat, "#888"))
        nav_items.append(
            f'<a href="#cat-{cat}" class="nav-cat" '
            f'style="border-color:{color};color:{color}">'
            f'{label} · {len(slots)}</a>'
        )
    nav_html = '<nav class="top-nav">' + "".join(nav_items) + '</nav>'

    sections_html = []
    for cat, slots in ordered_sections:
        cat_label, cat_color = CATEGORY_LABELS.get(cat, (cat, "#888"))
        cards_in_cat = []
        for slot in slots:
            items = by_slot[slot]
            style_key = items[0]["style"]
            badge_label, badge_color = STYLE_BADGES.get(
                style_key, (style_key, "#888")
            )
            category = items[0].get("category", "")
            prompt = items[0].get("prompt", "").strip()

            rows_html = []
            for it in items:
                pi = it.get("prompt_influence")
                pi_str = f"influence={pi:.2f}" if pi is not None else ""
                rows_html.append(f"""
                  <tr>
                    <td class="v">{Path(it['raw_rel']).stem}</td>
                    <td class="pi">{pi_str}</td>
                    <td><audio controls preload="none" src="{it['raw_rel']}"></audio></td>
                    <td><audio controls preload="none" src="{it['mastered_rel']}"></audio></td>
                    <td>
                      <button class="pick-btn"
                              data-slot="{slot}"
                              data-file="{it['mastered_rel']}">
                        ✓ 选定此条
                      </button>
                    </td>
                  </tr>
                """)

            cards_in_cat.append(f"""
              <section class="slot-card" id="slot-{slot}">
                <header>
                  <h2>{slot}</h2>
                  <span class="badge" style="background:{badge_color}">{badge_label}</span>
                  <span class="category">· {category}</span>
                </header>
                <details class="prompt">
                  <summary>📝 查看完整 prompt</summary>
                  <pre>{prompt}</pre>
                </details>
                <table>
                  <thead>
                    <tr>
                      <th>候选</th>
                      <th>参数</th>
                      <th>原始</th>
                      <th>后处理（统一响度+EQ）</th>
                      <th>操作</th>
                    </tr>
                  </thead>
                  <tbody>{''.join(rows_html)}</tbody>
                </table>
              </section>
            """)

        sections_html.append(f"""
          <div class="cat-section" id="cat-{cat}">
            <h2 class="cat-title" style="border-left-color:{cat_color}">
              {cat_label}
              <span class="cat-count">（{len(cards_in_cat)} 个音效）</span>
            </h2>
            {''.join(cards_in_cat)}
          </div>
        """)

    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <title>SFX 试听 · KPL 传奇之路</title>
  <style>
    :root {
      --bg: #0a0e17;
      --fg: #e8eaf0;
      --sub: #8892a4;
      --accent: #4ea8de;
      --card: #161b24;
      --border: #1f2635;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; padding: 32px 48px;
      background: var(--bg); color: var(--fg);
      font-family: 'PingFang SC','Microsoft YaHei',system-ui,sans-serif;
    }
    h1 { font-size: 28px; margin: 0 0 8px; }
    .intro { color: var(--sub); margin-bottom: 32px; max-width: 760px; line-height: 1.7; }
    .slot-card {
      background: var(--card); border: 1px solid var(--border);
      border-radius: 14px; padding: 20px 24px; margin-bottom: 28px;
    }
    .slot-card header {
      display: flex; align-items: center; gap: 12px; margin-bottom: 12px;
    }
    .slot-card h2 {
      margin: 0; font-size: 22px; letter-spacing: 1px;
      font-family: 'Consolas', monospace;
    }
    .badge {
      display: inline-block; padding: 3px 10px;
      border-radius: 12px; font-size: 12px; font-weight: 600;
      color: #0a0e17;
    }
    .category { color: var(--sub); font-size: 13px; }
    .prompt { margin: 8px 0 14px; color: var(--sub); font-size: 13px; }
    .prompt pre {
      white-space: pre-wrap; background: #0d1220; padding: 12px;
      border-radius: 8px; border: 1px solid var(--border);
      font-size: 12px; color: #a0aac0; max-height: 200px; overflow: auto;
    }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td {
      padding: 10px 8px; text-align: left;
      border-bottom: 1px solid var(--border);
    }
    th { color: var(--sub); font-weight: 500; font-size: 12px; }
    td.v { font-family: Consolas, monospace; color: #a0aac0; font-size: 11px; }
    td.pi { color: #c7b37a; font-size: 12px; font-family: Consolas, monospace; }
    audio { height: 30px; vertical-align: middle; }
    button.pick-btn {
      background: var(--accent); color: #0a0e17; border: 0;
      padding: 6px 14px; border-radius: 6px; font-size: 13px;
      font-weight: 600; cursor: pointer;
      transition: background 0.15s;
    }
    button.pick-btn:hover { background: #f0c040; }
    button.pick-btn.picked { background: #6bcf7f; }
    #picks-summary {
      position: fixed; right: 24px; bottom: 24px;
      background: var(--card); border: 1px solid var(--border);
      padding: 14px 18px; border-radius: 10px;
      font-size: 13px; min-width: 260px;
      box-shadow: 0 8px 28px rgba(0,0,0,0.4);
    }
    #picks-summary h3 { margin: 0 0 8px; font-size: 14px; }
    #picks-summary ul { margin: 0; padding: 0; list-style: none; }
    #picks-summary li { padding: 3px 0; font-size: 12px; color: var(--sub); }
    #picks-summary .k { color: var(--accent); font-family: Consolas, monospace; }

    .top-nav {
      position: sticky; top: 0; z-index: 10;
      display: flex; gap: 12px; flex-wrap: wrap;
      padding: 12px 0; margin-bottom: 20px;
      background: linear-gradient(180deg, var(--bg) 85%, transparent);
      backdrop-filter: blur(6px);
    }
    .nav-cat {
      padding: 6px 14px; border-radius: 18px;
      border: 1px solid; font-size: 13px; font-weight: 600;
      text-decoration: none; background: rgba(255,255,255,0.02);
      transition: all 0.15s;
    }
    .nav-cat:hover { background: rgba(255,255,255,0.08); }
    .cat-section { margin-bottom: 20px; }
    .cat-title {
      font-size: 18px; margin: 36px 0 16px;
      padding-left: 12px; border-left: 4px solid;
      letter-spacing: 1px;
    }
    .cat-count { color: var(--sub); font-size: 13px; font-weight: 400; margin-left: 8px; }
    html { scroll-behavior: smooth; scroll-padding-top: 80px; }
  </style>
</head>
<body>
  <h1>🎛 SFX 候选试听 · LoL 赛事风格统一版</h1>
  <p class="intro">
    全部 13 个音效统一走 <b style="color:#d94c8f">γ LoL-Esports</b> 风格
    （冷金属蓝调 · 电竞广播质感）。UI 类槽走高通 + 亮声 EQ，战斗类加 sub-bass，
    养成类保留部分低频与 presence。每条生成 3 个候选（不同 prompt_influence），
    原始与后处理成品对比。选定后实时写入 picks.json。
  </p>

  """ + nav_html + """

  """ + "\n".join(sections_html) + """

  <aside id="picks-summary">
    <h3>已选定</h3>
    <ul id="picks-list"><li>（还没有）</li></ul>
  </aside>

<script>
const picks = {};

async function loadPicks() {
  try {
    const resp = await fetch('/picks.json', {cache:'no-store'});
    if (resp.ok) {
      const data = await resp.json();
      Object.assign(picks, data);
      refresh();
      document.querySelectorAll('.pick-btn').forEach(b => {
        const s = b.dataset.slot, f = b.dataset.file;
        if (picks[s] === f) b.classList.add('picked');
      });
    }
  } catch(e) {}
}

function refresh() {
  const ul = document.getElementById('picks-list');
  const keys = Object.keys(picks);
  if (!keys.length) { ul.innerHTML = '<li>（还没有）</li>'; return; }
  ul.innerHTML = keys.map(k =>
    `<li><span class="k">${k}</span> → ${picks[k].split('/').pop()}</li>`
  ).join('');
}

document.querySelectorAll('.pick-btn').forEach(btn => {
  btn.addEventListener('click', async () => {
    const slot = btn.dataset.slot;
    const file = btn.dataset.file;
    picks[slot] = file;
    refresh();
    document.querySelectorAll(`.pick-btn[data-slot="${slot}"]`)
      .forEach(b => b.classList.remove('picked'));
    btn.classList.add('picked');
    try {
      await fetch('/picks.json', {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify(picks)
      });
    } catch(e) {
      console.warn('保存失败', e);
    }
  });
});

loadPicks();
</script>
</body>
</html>
"""


class PicksHandler(http.server.SimpleHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        if self.path != "/picks.json":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        data = self.rfile.read(length).decode("utf-8")
        try:
            obj = json.loads(data)
        except Exception:  # pylint: disable=broad-except
            self.send_error(400, "bad json")
            return
        PICKS_PATH.write_text(
            json.dumps(obj, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def log_message(self, fmt, *args):  # 抑制默认日志
        pass


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=5188)
    ap.add_argument("--no-open", action="store_true", help="不自动开浏览器")
    ap.add_argument(
        "--render-only",
        action="store_true",
        help="只生成 audition.html 不启动服务（picks 保存将不可用）",
    )
    return ap.parse_args()


def main() -> int:
    args = parse_args()

    if not INDEX_PATH.exists():
        safe_print("[FATAL] master_index.json 不存在。请先跑 master.py。")
        return 2

    rows = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    if not rows:
        safe_print("[FATAL] master_index.json 为空。请先跑 generate.py + master.py。")
        return 2

    html = render_html(rows)
    AUDITION_HTML.write_text(html, encoding="utf-8")
    safe_print(f"[OK] audition.html 已生成：{AUDITION_HTML}")

    if args.render_only:
        safe_print("[INFO] --render-only 模式：已生成 HTML，不启动服务。")
        safe_print("       直接运行 `python scripts/audition.py` 可开启完整试听页（支持选定保存）。")
        return 0

    if not PICKS_PATH.exists():
        PICKS_PATH.write_text("{}", encoding="utf-8")

    import os
    os.chdir(ROOT)

    class ReusableServer(socketserver.TCPServer):
        allow_reuse_address = True

    with ReusableServer(("127.0.0.1", args.port), PicksHandler) as httpd:
        url = f"http://127.0.0.1:{args.port}/audition.html"
        safe_print(f"[LISTEN] {url}  （Ctrl+C 退出）")
        if not args.no_open:
            threading.Timer(0.6, lambda: webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            safe_print("\n[EXIT] 服务器已关闭")
    return 0


if __name__ == "__main__":
    sys.exit(main())
