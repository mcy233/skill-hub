# -*- coding: utf-8 -*-
"""
fetch_esports_assets.py — 从 wanplus.cn 批量抓取电竞战队 Logo 和选手头像。

整合了 fetch_all_teams（抓战队/选手数据）和 download_wanplus_assets
（下载图片资源）两个流程，通过 config.yml 控制。

用法：
    python scripts/fetch_esports_assets.py --dry-run     # 只打印会抓哪些
    python scripts/fetch_esports_assets.py               # 抓全部
    python scripts/fetch_esports_assets.py --teams-only  # 只抓战队数据
    python scripts/fetch_esports_assets.py --assets-only # 只下载图片
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import ssl
import sys
import time
import urllib.request
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

DEFAULT_CONFIG = {
    "base_url": "https://www.wanplus.cn",
    "game": "kog",            # kog = 王者荣耀
    "game_id": 6,             # wanplus 内部 game id
    "ranking_page": "/kog/ranking",
    "ajax_team_url": "/ajax/detailranking",
    "team_pages": 4,          # 抓几页战队
    "output_dir": "../resources",
    "teams_subdir": "teams",
    "players_subdir": "players",
    "mapping_file": "wanplus_mapping.json",
    "delay_seconds": 0.5,     # 请求间隔（防封）
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

SCRIPT_DIR = Path(__file__).resolve().parent
UA = DEFAULT_CONFIG["user_agent"]

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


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


def time33(s: str) -> int:
    """wanplus 的 gtk 哈希算法。"""
    s = s[:7]
    d = 5381
    for ch in s:
        d = (d + ((d << 5) + ord(ch))) & 0xFFFFFFFF
    return d & 0x7FFFFFFF


def get_session(cfg: dict):
    """访问排名页获取 cookie + gtk token。"""
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(cj),
        urllib.request.HTTPSHandler(context=ctx),
    )
    ranking_url = cfg["base_url"] + cfg["ranking_page"]
    req = urllib.request.Request(ranking_url, headers={
        "User-Agent": cfg["user_agent"],
        "Accept": "text/html,application/xhtml+xml",
    })
    opener.open(req, timeout=15).read()
    wanplus_token = ""
    for c in cj:
        if c.name == "wanplus_token":
            wanplus_token = c.value
    gtk = time33(wanplus_token)
    return opener, gtk


def fetch_teams(opener, cfg: dict, gtk: int) -> list:
    """分页抓取全部战队数据。"""
    headers = {
        "User-Agent": cfg["user_agent"],
        "Referer": cfg["base_url"] + cfg["ranking_page"],
        "X-Requested-With": "XMLHttpRequest",
        "X-CSRF-Token": str(gtk),
        "Accept": "*/*",
    }
    all_teams = []
    for page in range(1, cfg["team_pages"] + 1):
        url = (f'{cfg["base_url"]}{cfg["ajax_team_url"]}'
               f'?country=&type=1&teamPage={page}&game={cfg["game_id"]}&_gtk={gtk}')
        req = urllib.request.Request(url, headers=headers)
        try:
            resp = opener.open(req, timeout=15)
            result = json.loads(resp.read().decode("utf-8"))
            teams = result.get("data", [])
            if not teams:
                break
            all_teams.extend(teams)
            safe_print(f"  [OK] 第 {page} 页: {len(teams)} 支战队")
            time.sleep(cfg["delay_seconds"])
        except Exception as e:
            safe_print(f"  [ERR] 第 {page} 页失败: {e}")
            break
    return all_teams


def download_image(opener, url: str, dst: Path, cfg: dict) -> bool:
    """下载单张图片。"""
    if dst.exists():
        return False
    if not url.startswith("http"):
        url = cfg["base_url"] + url
    req = urllib.request.Request(url, headers={"User-Agent": cfg["user_agent"]})
    try:
        resp = opener.open(req, timeout=15)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(resp.read())
        time.sleep(cfg["delay_seconds"])
        return True
    except Exception as e:
        safe_print(f"    [ERR] 下载失败 {url}: {e}")
        return False


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="抓取电竞战队与选手资源")
    ap.add_argument("--config", default=str(SCRIPT_DIR.parent / "config.yml"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--teams-only", action="store_true")
    ap.add_argument("--assets-only", action="store_true")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    cfg = load_config(Path(args.config))

    output_dir = Path(cfg["output_dir"])
    if not output_dir.is_absolute():
        output_dir = (SCRIPT_DIR / output_dir).resolve()
    teams_dir = output_dir / cfg["teams_subdir"]
    players_dir = output_dir / cfg["players_subdir"]
    mapping_path = output_dir.parent / cfg["mapping_file"]

    safe_print(f"[INFO] 目标: {cfg['base_url']} game={cfg['game']}")
    safe_print(f"       输出: 战队→{teams_dir}  选手→{players_dir}\n")

    if args.dry_run:
        safe_print("[DRY] 将获取 session + 抓取战队数据 + 下载图片，本次仅预览。")
        return 0

    opener, gtk = get_session(cfg)
    safe_print(f"[OK] session 已建立，gtk={gtk}\n")

    if args.assets_only:
        # 只下载图片，需要已有 mapping
        if not mapping_path.exists():
            safe_print(f"[ERR] mapping 文件不存在: {mapping_path}，请先运行 --teams-only")
            return 1
        mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    else:
        # 抓战队数据
        teams = fetch_teams(opener, cfg, gtk)
        safe_print(f"\n[OK] 共抓取 {len(teams)} 支战队\n")

        mapping = {"teams": teams, "players": []}
        for team in teams:
            team_id = team.get("teamid") or team.get("id")
            team_name = team.get("teamname") or team.get("name", "")
            logo_url = team.get("teamlogo") or team.get("logo", "")
            if team_id and logo_url:
                logo_dst = teams_dir / f"{team_id}.png"
                if download_image(opener, logo_url, logo_dst, cfg):
                    safe_print(f"  [LOGO] {team_name} -> {team_id}.png")
            for player in team.get("players", []):
                player_id = player.get("playerid") or player.get("id")
                avatar_url = player.get("avatar") or player.get("playeravatar", "")
                if player_id and avatar_url:
                    avatar_dst = players_dir / f"{player_id}.png"
                    if download_image(opener, avatar_url, avatar_dst, cfg):
                        safe_print(f"    [AVATAR] {player.get('playername','')} -> {player_id}.png")
                    mapping["players"].append({
                        "id": player_id,
                        "name": player.get("playername", ""),
                        "team_id": team_id,
                        "team_name": team_name,
                    })

        mapping_path.parent.mkdir(parents=True, exist_ok=True)
        mapping_path.write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf-8")
        safe_print(f"\n[OK] mapping 已保存: {mapping_path}")

    if args.teams_only:
        safe_print("[DONE] 仅抓取战队数据，未下载图片。")
        return 0

    safe_print(f"\n[DONE] 资源抓取完成")
    safe_print(f"       战队 Logo: {teams_dir}")
    safe_print(f"       选手头像: {players_dir}")
    safe_print(f"       映射文件: {mapping_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
