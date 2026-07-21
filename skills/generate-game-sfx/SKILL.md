---
name: generate-game-sfx
description: >
  This skill should be used when an agent needs to create, regenerate, refine,
  audition, master, or integrate short AI-generated game sound effects using
  an ElevenLabs-to-FFmpeg workflow, especially for UI feedback, combat cues,
  reward sounds, and cohesive esports-style SFX packs.
---

# Generate Game SFX

Produce consistent short game sound effects through a repeatable pipeline:
define a sound identity, write slot prompts, generate multiple ElevenLabs
candidates, master them with FFmpeg, audition them, and deploy selected files.

## Start The Pipeline

1. Inspect the target project's audio layout and existing sound runtime before
   installing or modifying a pipeline.
2. Reuse an existing compatible `tools/sfx-pipeline/` directory when present.
3. Install the bundled template when no pipeline exists:

   ```bash
   python <skill-dir>/scripts/install_pipeline.py --target <project-dir>/tools/sfx-pipeline
   ```

4. Read [references/pipeline-guide.md](references/pipeline-guide.md) before
   changing configuration, adding providers, or wiring assets into a game.

## Configure Sound Production

1. Edit `style-bible.yml` to set the sonic identity, forbidden qualities,
   category loudness, and EQ targets for the target game.
2. Edit `prompts.yml` to define only the SFX slots required by the task.
3. Keep file names aligned with the consuming runtime, or update
   `scripts/deploy.py` mappings deliberately.
4. Create `.env` from `.env.example` and supply `ELEVENLABS_API_KEY` without
   printing, committing, or embedding the secret in outputs.
5. Verify `ffmpeg` is available before promising mastered assets.

## Generate And Select Sounds

Run commands from the installed pipeline directory:

```bash
python scripts/generate.py --slot click confirm --dry-run
python scripts/generate.py --slot click confirm
python scripts/master.py --slot click confirm
python scripts/audition.py
python scripts/deploy.py --dry-run
python scripts/deploy.py
```

### Web Panel (recommended workflow)

`audition.py` launches a full browser-based audio workbench at
`http://127.0.0.1:5188/audition.html`. The panel reads
`generation-plan.json` and provides:

- Filter assets by type (SFX/BGM/Ambient), priority, status, or search
- Batch generate candidates with configurable count and prompt_influence
- Audition raw vs FFmpeg-mastered candidates side by side (audio players)
- Pick the final candidate per asset
- Delete unsatisfactory candidates
- Deploy picked files to their planned output paths
- Import currently deployed files for A/B comparison

This is the recommended workflow for managing more than a handful of
sounds. The CLI scripts (`generate.py`, `master.py`, `deploy.py`) remain
available for automation and scripting.

Use `--dry-run` first to validate prompts without consuming API quota. Generate
multiple candidates per slot, audition mastered results, and deploy only
explicit selections.

## Integrate And Verify

1. Place deployed MP3 files in the runtime's expected SFX directory.
2. Preserve a programmatic fallback sound system when the application already
   has one; treat generated files as higher-quality overrides.
3. Play each affected interaction in the app and confirm volume, latency,
   naming, and fallback behavior.
4. Report which sounds were generated through an external AI API, which were
   post-processed, and which remain synthesized or pre-existing.

## Guardrails

- Generate sound effects only; do not assume this short-SFX pipeline is
  appropriate for music, dialogue, voice cloning, or copyrighted imitation.
- Keep references to commercial games at the level of broad sonic qualities;
  do not request reproductions of identifiable recordings.
- Do not claim a sound was AI-generated unless generation succeeded and an
  output artifact exists.
- Do not overwrite an existing pipeline or selected assets without first
  inspecting its configuration and preserving project-specific changes.

