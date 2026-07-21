# Pipeline Guide

## Contents

- Pipeline stages
- Bundled template
- Configuration files
- Runtime integration
- Validation checklist

## Pipeline Stages

Use the stages in order:

| Stage | Command | Purpose | Output |
|---|---|---|---|
| Prompt check | `python scripts/generate.py --slot <names> --dry-run` | Validate selected slots and final prompts without API usage | Console preview |
| Generate | `python scripts/generate.py --slot <names>` | Call ElevenLabs Sound Generation for varied candidates | `cache/<slot>/*.mp3`, metadata |
| Master | `python scripts/master.py --slot <names>` | Apply FFmpeg EQ, loudness normalization, limiting, and MP3 encoding | `mastered/*.mp3`, `master_index.json` |
| Audition | `python scripts/audition.py` | Compare raw and mastered candidates and record selections | `picks.json` |
| Deploy | `python scripts/deploy.py` | Copy chosen sounds to the game's runtime asset directory | `resources/audio/sfx/*.mp3` |

## Bundled Template

Use `assets/sfx-pipeline-template/` as an installation template. It is derived
from a working esports game SFX pipeline and intentionally includes a cold,
competitive UI style as starter content. Replace its project-specific slots
and sonic references when adapting it for another product.

Install the template with:

```bash
python <skill-dir>/scripts/install_pipeline.py --target <project-dir>/tools/sfx-pipeline
```

Add `--force` only after reviewing an existing target; it overwrites template
source/configuration files while leaving runtime candidate directories and
secret `.env` files untouched.

## Configuration Files

| File | Edit when | Important fields |
|---|---|---|
| `style-bible.yml` | Establishing or changing the game's sound identity | `styles`, `loudness`, `global_forbidden`, `output` |
| `prompts.yml` | Adding or modifying sound triggers | `templates`, `slots.<name>.type`, `style`, `description`, `duration` |
| `providers.yml` | Changing the AI sound provider or generation variation | `endpoint`, `api_key_env`, `prompt_influence_variants` |
| `.env` | Enabling authenticated generation locally | `ELEVENLABS_API_KEY` |

Keep prompts descriptive: specify action, material, transient, emotional
function, length, and forbidden qualities. Avoid asking for an exact copy of
an existing game's sound recording.

## Runtime Integration

The bundled deployment script assumes it is installed at
`<project>/tools/sfx-pipeline/` and deploys selected effects into
`<project>/resources/audio/sfx/`.

Before deployment:

1. Inspect the game's expected filenames and asset directory.
2. Edit `SLOT_TO_GAME_FILE` in `scripts/deploy.py` for naming differences.
3. Adjust `GAME_SFX_DIR` if the target project uses another asset layout.

Prefer a runtime pattern that plays a file first and falls back to local
Web Audio synthesis when a generated SFX file is missing or fails to load.

## Validation Checklist

- Confirm `.env` and generated candidate/output directories are ignored by
  version control.
- Confirm `python scripts/generate.py --dry-run` succeeds before paid calls.
- Confirm an authenticated generation produces MP3 bytes and metadata.
- Confirm `ffmpeg` produces mastered output at the target sample rate/bitrate.
- Audition more than one candidate for important interaction slots.
- Deploy with `--dry-run` before copying selected assets.
- Exercise the target UI interactions after integration.

