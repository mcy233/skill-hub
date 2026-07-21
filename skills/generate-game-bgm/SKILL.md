---
name: generate-game-bgm
description: >
  This skill should be used when an agent needs to produce game background
  music through a semi-automated Suno/Udio workflow with style-bible
  anchors, slot-based prompt templates, and FFmpeg post-processing for
  loudness normalization, loop trimming, and format unification. Ideal
  for generating cohesive BGM packs (menu, home, battle, victory, etc.)
  when no public generation API is available.
---

# Generate Game BGM

Produce cohesive game background music through a semi-automated pipeline:
define a musical style bible, write per-scene prompt templates, generate
via Suno/Udio web interface, then post-process with FFmpeg for loudness
normalization, loop trimming, and MP3 encoding.

Unlike the SFX pipeline (which calls ElevenLabs API directly), BGM
generation is manual because Suno/Udio lack public APIs. This skill
provides the prompt templates and the automated post-processing.

## Start The Pipeline

1. Install the bundled template:

   ```bash
   python <skill-dir>/scripts/install_pipeline.py --target <project-dir>/tools/bgm-pipeline
   ```

2. Edit `style-bible.yml` to set the musical identity (genre, references,
   loudness targets, forbidden qualities).
3. Edit `prompts.yml` to define the BGM slots your game needs.

## Generate BGM (Manual Step)

1. Open Suno (suno.com) or Udio (udio.com)
2. For each slot in `prompts.yml`, copy the `description` field as the
   generation prompt
3. Generate 3-5 candidates per slot, pick the best
4. Download as MP3/WAV, name as `<slot_name>.mp3` (e.g. `home.mp3`)

## Post-Process With FFmpeg

```bash
pip install -r requirements.txt

# 单个文件
python scripts/master_bgm.py --input downloads/home.mp3 --slot home

# 批量处理（文件名需匹配 slot 名）
python scripts/master_bgm.py --input-dir downloads/ --all

# 不修剪尾部
python scripts/master_bgm.py --input raw.mp3 --slot victory --no-trim
```

The master script:
1. Trims the tail (default 4s) for seamless loop BGMs
2. Normalizes loudness to style-bible targets (-18 LUFS for BGM, -14 for stings)
3. Applies true-peak limiting
4. Encodes to 128k MP3, 44.1kHz, stereo
5. Deploys to the output directory with the slot's `output` filename

## Configure

### style-bible.yml
- `sonic_identity`: genre, era, reference tracks
- `palette`: timbre, texture, rhythm, forbidden qualities
- `loudness`: target LUFS and true-peak for BGM vs stings
- `processing`: sample rate, bitrate, trim seconds

### prompts.yml
Each slot defines:
- `description`: English prompt for Suno/Udio
- `description_zh`: Chinese explanation (human reference)
- `duration`, `bpm`, `loop`: generation parameters
- `output`: target filename in the game's audio directory

## Integrate And Verify

1. Place processed MP3s in the game's BGM directory.
2. Wire filenames into the game's audio system (SoundManager, etc.).
3. Test loop points by playing BGM for 2+ minutes.
4. Verify loudness consistency across all BGM tracks.
5. Report which slots were generated, post-processed, and deployed.

## Guardrails

- Suno/Udio generated music may have usage restrictions; check the
  platform's commercial license before shipping.
- Always keep original downloaded files; the master step is destructive.
- FFmpeg must be installed and on PATH for post-processing.
- The style bible references commercial games for broad sonic qualities
  only; do not request reproductions of identifiable recordings.
