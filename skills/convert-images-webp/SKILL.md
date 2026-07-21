---
name: convert-images-webp
description: >
  This skill should be used when an agent needs to batch-convert PNG/JPEG/BMP
  images to optimized WebP format with configurable size limits, quality,
  alpha-flattening, and optional original deletion. Ideal for compressing
  game art assets (backgrounds, postcards, character art, UI textures) to
  reduce load size while keeping visual quality.
---

# Convert Images to WebP

Batch-compress raster images into delivery-ready WebP files through a
single configurable script. One tool covers backgrounds, postcards,
character portraits, and UI textures — just change the config.

## Start The Pipeline

1. Inspect the target project's image directories and existing format
   conventions before installing or modifying a pipeline.
2. Install the bundled template when no compatible converter exists:

   ```bash
   python <skill-dir>/scripts/install_pipeline.py --target <project-dir>/tools/webp-converter
   ```

3. Copy `config.example.yml` to `config.yml` and adjust dimensions,
   quality, alpha-flattening, and deletion behavior for the target project.

## Configure Conversion

Edit `config.yml` to match the asset type:

| Asset type | max_edge | quality | flatten_bg | delete_original |
|---|---|---|---|---|
| Full-screen backgrounds | 1920 | 82 | dark [10,14,23] | true |
| Postcards / illustrations | 1280 | 78 | white [255,255,255] | true |
| Character portraits | 1280 | 82 | — | true |
| UI textures (transparent) | 512 | 85 | keep RGBA (flatten off) | false |

Key options:
- `flatten_rgba`: flatten transparency onto a solid color (avoids
  render glitches on dark UIs). Set false to preserve alpha.
- `rename_map`: explicitly rename specific files (e.g. Chinese names
  to English slugs). Leave empty to keep original names.
- `recursive`: scan subdirectories (default true).

## Run The Conversion

```bash
pip install -r requirements.txt
python scripts/convert_webp.py --dry-run          # preview without writing
python scripts/convert_webp.py                     # use config.yml
python scripts/convert_webp.py --dir path/to/img --quality 80 --max-edge 1280
python scripts/convert_webp.py --keep-original     # don't delete source
```

The script is idempotent: existing WebP files are skipped, so it can be
re-run safely. Original files are deleted only after successful conversion
(unless `--keep-original`).

## Integrate And Verify

1. Confirm deployed WebP paths match the consuming runtime's expectations.
2. Update image references in code from `.png`/`.jpg` to `.webp` if needed.
3. Open affected screens and verify visual quality, file size reduction,
  and that no transparency-dependent rendering broke.
4. Report total volume before vs after, and any images that failed.

## Guardrails

- Always run `--dry-run` first on a new directory to preview the file list.
- Keep a backup or use version control before enabling `delete_original`.
- WebP is supported by >97% of browsers (2025); no PNG fallback needed for
  modern audiences, but verify your target browsers if unsure.
- Do not convert SVG, GIF (animated), or already-optimized WebP files.
