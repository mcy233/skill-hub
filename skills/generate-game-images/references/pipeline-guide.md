# Image Pipeline Guide

## Pipeline Stages

| Stage | Command | Purpose | Output |
|---|---|---|---|
| Prompt check | `python scripts/generate.py --slot <names> --dry-run` | Inspect final prompts and OpenRouter options | Console preview |
| Generate | `python scripts/generate.py --slot <names> --variants 2` | Produce candidate raster images through OpenRouter | `raw/<slot>/*`, metadata |
| Optimize | `python scripts/optimize.py --slot <names>` | Resize and compress generated candidates as WebP | `processed/<slot>__*.webp` |
| Review | Inspect candidate images in a viewer or project preview | Select composition and quality | Human choice |
| Deploy | `python scripts/deploy.py --output-dir <dir> --pick <slot>=<file>` | Copy selected WebP files into runtime assets | Final image files |

## Bundled Template

Install `assets/image-pipeline-template/` into a target project:

```bash
python <skill-dir>/scripts/install_pipeline.py --target <project-dir>/tools/image-pipeline
```

The starter visual language is an esports interface example. Replace
`style-bible.yml` and `prompts.yml` to match the target product rather than
reusing its art direction accidentally.

## Output Policy

- Keep `raw/` PNG candidates as source artifacts until final review.
- Keep `processed/` WebP files as deployable candidates.
- Write final application assets only through an explicit `--pick` deployment.
- Keep API secrets and generated working directories ignored by version control
  unless a selected final asset should intentionally be checked in.

## Integration Checks

- Verify aspect ratio and crop in the actual component.
- Verify foreground text remains readable over backgrounds.
- Verify WebP file size is suitable for the loading budget.
- Verify failed loads still display a placeholder or code-rendered fallback.
- Record the OpenRouter model and prompt slot for assets delivered to a
  production or submission build.

