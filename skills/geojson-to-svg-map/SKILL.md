---
name: geojson-to-svg-map
description: >
  This skill should be used when an agent needs to generate an SVG map from
  any GeoJSON source. Includes coordinate projection, path simplification,
  region coloring, marker position calculation, and cluster detection.
  Works with any country, region, or custom GeoJSON. Ideal for geographic
  visualizations, distribution maps, or location-based game UIs needing a
  lightweight inline SVG.
---

# GeoJSON to SVG Map

Produce a self-contained SVG map from any GeoJSON source. One script
handles fetching, projecting, simplifying, coloring, and outputting both
the SVG and marker position percentages for application-side placement.

## Start The Pipeline

1. Install the bundled template:

   ```bash
   python <skill-dir>/scripts/install_pipeline.py --target <project-dir>/tools/geojson-map
   ```

2. Copy `config.example.yml` to `config.yml` and set the GeoJSON source,
   coordinate range, markers, and colors for your target region.

## Configure The Map

Edit `config.yml`:

- `geojson_url`: any GeoJSON source (DataV, Natural Earth, US Census, etc.)
- `lon_range` / `lat_range`: projection bounds for your target region
- `markers`: name → [longitude, latitude] pairs to project onto the map
- `region_colors`: per-region fill colors (`_default` for unmatched)
- `svg_width` / `svg_height`: output SVG viewport
- `simplify_step`: path simplification (higher = smaller file, lower detail)
- `title_text`: label shown at the bottom of the SVG

### Common GeoJSON sources

| Region | URL |
|--------|-----|
| China provinces | `https://geo.datav.aliyun.com/areas_v3/bound/100000_full.json` |
| US states | `https://eric.clst.org/assets/wiki/uploads/Stuff/gz_2010_us_040_00_500k.json` |
| World countries | `https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson` |

### Common coordinate ranges

| Region | lon_range | lat_range |
|--------|-----------|-----------|
| China | [73, 136] | [17, 55] |
| USA | [-125, -66] | [24, 50] |
| Europe | [-10, 40] | [35, 70] |
| World | [-180, 180] | [-85, 85] |

## Generate The Map

```bash
pip install -r requirements.txt
python scripts/generate_map.py                    # full SVG + marker positions
python scripts/generate_map.py --output map.svg   # custom output path
python scripts/generate_map.py --markers-only     # just print marker coordinates
```

The script:
1. Fetches GeoJSON from the configured URL
2. Projects lon/lat to SVG coordinates
3. Simplifies paths (every Nth point) to reduce file size
4. Colors each region from the config
5. Computes marker positions as percentages (for CSS/JS placement)
6. Detects clustered markers (distance < 4%) that may need offset

## Integrate And Verify

1. Place the SVG in the project's resources directory.
2. Use the marker position percentages to place markers via CSS/JS.
3. Verify region boundaries render correctly in target browsers.
4. Adjust clustered marker positions manually if they overlap.

## Guardrails

- GeoJSON endpoints may have rate limits; cache locally if regenerating.
- Region names in `region_colors` must match the GeoJSON `properties.name`
  field exactly.
- The SVG is lightweight (<30KB) and inline-able; no external dependencies.
- Backward compatible: old config keys (`province_*`, `cities`) still work.
