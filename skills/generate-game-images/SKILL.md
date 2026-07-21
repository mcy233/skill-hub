---
name: generate-game-images
description: >
  This skill should be used when an agent needs to create, regenerate, process,
  select, or integrate AI-generated game artwork through OpenRouter image
  models, including scene backgrounds, postcards, banners, UI illustrations,
  card art, and other production-ready raster assets.
---

# Generate Game Images

Produce game-ready raster artwork through a reusable pipeline: establish a
visual identity, define asset slots, generate PNG candidates through
OpenRouter, optimize selected candidates to WebP, and deploy final assets.

## Start The Pipeline

1. Inspect the target project's existing visual language, asset directories,
   dimensions, formats, and loading code.
2. Reuse an existing compatible `tools/image-pipeline/` directory when one is
   already configured.
3. Install the bundled pipeline when no compatible pipeline exists:

   ```bash
   python <skill-dir>/scripts/install_pipeline.py --target <project-dir>/tools/image-pipeline
   ```

4. Read [references/openrouter-image-api.md](references/openrouter-image-api.md)
   before changing models or request options.
5. Read [references/pipeline-guide.md](references/pipeline-guide.md) before
   changing asset slots or integrating generated files.

## Configure Image Production

1. Edit `style-bible.yml` to describe the product-wide palette, composition,
   forbidden qualities, and post-processing targets.
2. Edit `prompts.yml` to list only the required asset slots, dimensions, aspect
   ratios, and asset-specific descriptions.
3. Edit `providers.yml` to choose an OpenRouter model whose output modalities
   include `image`.
4. Create `.env` from `.env.example` and supply `OPENROUTER_API_KEY` without
   printing or committing the secret.
5. Preserve original generated PNG files; deploy optimized derivatives only
   after selection.

## Generate And Process Images

Run commands from the installed pipeline directory:

```bash
python scripts/generate.py --slot home_bg postcard_beijing --dry-run
python scripts/generate.py --slot home_bg postcard_beijing --variants 2
python scripts/optimize.py --slot home_bg postcard_beijing
python scripts/deploy.py --output-dir <project-assets-dir> --pick home_bg=home_bg__candidate.webp --dry-run
python scripts/deploy.py --output-dir <project-assets-dir> --pick home_bg=home_bg__candidate.webp
```

Use `--dry-run` first to review prompts and model configuration without using
API credits. Generate candidates, review the actual images, optimize useful
ones, and deploy explicit selections.

## Integrate And Verify

1. Wire deployed asset paths into the target application using its existing
   conventions.
2. Retain fallbacks or placeholders already used for failed image loads.
3. Open affected screens and verify crop, legibility, color contrast, asset
   weight, and responsive rendering.
4. Report generated assets, optimized assets, deployed assets, model used, and
   any imagery that remains pre-existing or programmatically drawn.

## Guardrails

- Generate raster artwork through OpenRouter; do not describe ordinary SVG
  layout code or downloaded stock images as AI-generated.
- Select a currently available image-output model rather than assuming a
  historical model identifier still works.
- Avoid prompts requesting copyrighted characters, trademarked logos, or
  imitation of a living artist's distinctive style unless authorization is
  provided.
- Do not overwrite final project assets until selections have been reviewed.

