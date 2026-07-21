# -*- coding: utf-8 -*-
"""
generate_map.py — 从任意 GeoJSON 生成 SVG 地图。

获取 GeoJSON 边界数据，投影为 SVG 路径，并为指定坐标点计算
在地图上的百分比位置。支持任何国家/地区的 GeoJSON 源。

用法：
    python scripts/generate_map.py                    # 用 config.yml
    python scripts/generate_map.py --output map.svg   # 指定输出
    python scripts/generate_map.py --markers-only     # 只输出标记坐标
"""
from __future__ import annotations

import argparse
import json
import ssl
import sys
import urllib.request
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

DEFAULT_CONFIG = {
    # GeoJSON 源（默认用阿里云 DataV 中国数据，可换成任意 GeoJSON URL 或本地文件）
    "geojson_url": "https://geo.datav.aliyun.com/areas_v3/bound/100000_full.json",
    "svg_width": 700,
    "svg_height": 560,
    # 经纬度范围（决定投影区域，按目标地图设置）
    "lon_range": [73, 136],
    "lat_range": [17, 55],
    "output_svg": "../resources/ui/map.svg",
    "title_text": "Distribution Map",
    "title_color": "#3a6a9a",
    "bg_gradient": ["#060e1a", "#0a1628"],
    "sea_gradient": ["#0d1f3c", "#060e1a"],
    # 区域样式（province_* 保留为兼容名，推荐用 region_*）
    "region_stroke": "#3a7ab5",
    "region_opacity": 0.7,
    "simplify_step": 3,
    # 标记点（空字典=不计算标记，填入 {名称: [经度, 纬度]} 即可）
    "markers": {},
    # 区域配色（key 匹配 GeoJSON properties.name，_default 是兜底色）
    "region_colors": {
        "_default": "#1a4570",
    },
}

SCRIPT_DIR = Path(__file__).resolve().parent
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


def load_config(config_path: Path | None) -> dict:
    if config_path and config_path.exists() and yaml:
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        merged = json.loads(json.dumps(DEFAULT_CONFIG))  # deep copy
        for k, v in data.items():
            if isinstance(v, dict) and isinstance(merged.get(k), dict):
                merged[k].update(v)
            else:
                merged[k] = v
        # 向后兼容：province_* → region_*
        for old, new in [("province_stroke", "region_stroke"),
                         ("province_opacity", "region_opacity"),
                         ("province_colors", "region_colors"),
                         ("cities", "markers")]:
            if old in merged and new not in data:
                merged[new] = merged[old]
        return merged
    return json.loads(json.dumps(DEFAULT_CONFIG))


def safe_print(msg: str) -> None:
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode("ascii", "replace").decode("ascii"))


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    resp = urllib.request.urlopen(req, timeout=30, context=ctx)
    return json.loads(resp.read().decode("utf-8"))


def project(lon: float, lat: float, cfg: dict) -> tuple[float, float]:
    lon_min, lon_max = cfg["lon_range"]
    lat_min, lat_max = cfg["lat_range"]
    w = cfg["svg_width"]
    h = cfg["svg_height"]
    x = (lon - lon_min) / (lon_max - lon_min) * w
    y = (1 - (lat - lat_min) / (lat_max - lat_min)) * h
    return round(x, 1), round(y, 1)


def coords_to_path(coords: list, cfg: dict) -> str:
    parts = []
    step = cfg["simplify_step"]
    for i, pair in enumerate(coords):
        lon, lat = pair[0], pair[1]
        x, y = project(lon, lat, cfg)
        cmd = "M" if i == 0 else "L"
        parts.append(f"{cmd}{x},{y}")
    parts.append("Z")
    return "".join(parts)


def geometry_to_paths(geometry: dict, cfg: dict) -> list[str]:
    paths = []
    gtype = geometry["type"]
    coords = geometry["coordinates"]
    step = cfg["simplify_step"]
    if gtype == "Polygon":
        for ring in coords:
            simplified = ring[::step] if len(ring) > 50 else ring
            if len(simplified) > 2:
                paths.append(coords_to_path(simplified, cfg))
    elif gtype == "MultiPolygon":
        for polygon in coords:
            for ring in polygon:
                simplified = ring[::step] if len(ring) > 50 else ring
                if len(simplified) > 2:
                    paths.append(coords_to_path(simplified, cfg))
    return paths


def build_svg(data: dict, cfg: dict) -> str:
    colors = cfg.get("region_colors", cfg.get("province_colors", {}))
    default_color = colors.get("_default", "#1a4570")
    stroke = cfg.get("region_stroke", cfg.get("province_stroke", "#3a7ab5"))
    opacity = cfg.get("region_opacity", cfg.get("province_opacity", 0.7))

    svg_paths = []
    for feature in data["features"]:
        name = feature["properties"].get("name", "")
        color = colors.get(name, default_color)
        for d in geometry_to_paths(feature["geometry"], cfg):
            svg_paths.append(
                f'        <path d="{d}" fill="{color}" '
                f'stroke="{stroke}" stroke-width="0.6" opacity="{opacity}"/>'
            )

    w, h = cfg["svg_width"], cfg["svg_height"]
    bg = cfg["bg_gradient"]
    sea = cfg["sea_gradient"]
    title = cfg["title_text"]
    title_color = cfg["title_color"]

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" class="geo-map-svg">
    <defs>
        <linearGradient id="map-bg" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="{bg[0]}"/>
            <stop offset="100%" stop-color="{bg[1]}"/>
        </linearGradient>
        <filter id="region-glow">
            <feGaussianBlur stdDeviation="1.5" result="blur"/>
            <feComposite in="SourceGraphic" in2="blur" operator="over"/>
        </filter>
        <radialGradient id="bg-gradient" cx="0.7" cy="0.5">
            <stop offset="0%" stop-color="{sea[0]}"/>
            <stop offset="100%" stop-color="{sea[1]}"/>
        </radialGradient>
    </defs>
    <rect width="{w}" height="{h}" fill="url(#bg-gradient)" rx="8"/>
    <g filter="url(#region-glow)">
{chr(10).join(svg_paths)}
    </g>
    <text x="{w // 2}" y="{h - 12}" text-anchor="middle" font-size="11" fill="{title_color}" font-family="sans-serif" letter-spacing="4">
        {title}
    </text>
</svg>'''


def compute_marker_positions(cfg: dict) -> dict:
    markers = cfg.get("markers", cfg.get("cities", {}))
    positions = {}
    for name, (lon, lat) in markers.items():
        x, y = project(lon, lat, cfg)
        px = round(x / cfg["svg_width"] * 100, 1)
        py = round(y / cfg["svg_height"] * 100, 1)
        positions[name] = {"x": px, "y": py}
    return positions


def detect_clusters(positions: dict) -> list:
    clusters = []
    items = list(positions.items())
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            c1, p1 = items[i]
            c2, p2 = items[j]
            dist = ((p1["x"] - p2["x"]) ** 2 + (p1["y"] - p2["y"]) ** 2) ** 0.5
            if dist < 4:
                clusters.append((c1, c2, round(dist, 1)))
    return clusters


def main() -> int:
    ap = argparse.ArgumentParser(description="从 GeoJSON 生成 SVG 地图")
    ap.add_argument("--config", default=str(SCRIPT_DIR.parent / "config.yml"))
    ap.add_argument("--output", default=None)
    ap.add_argument("--markers-only", action="store_true",
                    help="只输出标记坐标（兼容旧 --cities-only）")
    ap.add_argument("--cities-only", action="store_true",
                    help=" deprecated alias for --markers-only")
    args = ap.parse_args()

    cfg = load_config(Path(args.config))
    markers_only = args.markers_only or args.cities_only

    if markers_only:
        positions = compute_marker_positions(cfg)
        safe_print("=== 标记坐标（百分比）===")
        for name, pos in positions.items():
            safe_print(f"  '{name}': {{ x: {pos['x']}, y: {pos['y']} }},")
        clusters = detect_clusters(positions)
        if clusters:
            safe_print("\n=== 聚类检测（距离<4%）===")
            for c1, c2, dist in clusters:
                safe_print(f"  CLUSTER: {c1} <-> {c2} (dist={dist}%)")
        return 0

    safe_print("正在获取 GeoJSON...")
    data = fetch_json(cfg["geojson_url"])

    svg = build_svg(data, cfg)
    output = Path(args.output or cfg["output_svg"])
    if not output.is_absolute():
        output = (SCRIPT_DIR / output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(svg, encoding="utf-8")
    safe_print(f"[OK] SVG 已保存: {output} ({len(svg)} 字符)")

    positions = compute_marker_positions(cfg)
    if positions:
        safe_print(f"\n=== 标记坐标（{len(positions)} 个）===")
        for name, pos in positions.items():
            safe_print(f"  '{name}': {{ x: {pos['x']}, y: {pos['y']} }},")

        clusters = detect_clusters(positions)
        if clusters:
            safe_print("\n=== 聚类检测 ===")
            for c1, c2, dist in clusters:
                safe_print(f"  CLUSTER: {c1} <-> {c2} (dist={dist}%)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
