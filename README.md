# Skill Hub

Game development skill showcase and asset generation toolkit.

## Features

- **AI Image Generation** - Gemini / GPT-Image models via Huiyun API
- **AI Sound Effects** - ElevenLabs API + 49-slot management pipeline
- **AI Background Music** - LibTV integration
- **Sprite Animation** - 4x4 grid splitting + video matting (OpenCV)
- **Image Processing** - Batch WebP conversion (Pillow)
- **Map Visualization** - GeoJSON to SVG

## Quick Start

1. Clone the repo
2. Copy `.env.example` to `.env`, fill in your API keys
3. Install Python dependencies:
   ```bash
   pip install -r sfx-pipeline/requirements.txt
   pip install requests pillow opencv-python numpy pyyaml
   ```
4. Start the server:
   ```bash
   # Windows: double-click start.bat
   # Or manually:
   node server.mjs
   ```
5. Open http://localhost:3000

## Project Structure

```
skill-hub/
  server.mjs           # Node.js server (no build step)
  start.bat            # Windows launcher
  .env.example         # Config template
  public/              # Frontend (vanilla HTML/CSS/JS)
    shared.css
    index.html         # Gallery
    skill/             # Individual skill pages
  skills/              # Skill definitions (SKILL.md + scripts)
  resources/           # Static assets (images, audio)
  sfx-pipeline/        # SFX generation pipeline
    scripts/           # generate.py, deploy.py, master.py
    prompts.yml        # Slot definitions
    style-bible.yml    # Sound style presets
    generation-plan.json
  tools/               # Helper scripts
    huiyun_generate.py # Image generation proxy
    gen_sprite_demo.py # Sprite demo generator
```

## Requirements

- Node.js 18+
- Python 3.10+ with: requests, pillow, opencv-python, numpy, pyyaml
- API Keys: ElevenLabs + Huiyun

## Tech Stack

- Backend: Node.js (zero dependencies, uses built-in http module)
- Frontend: Vanilla HTML/CSS/JS (no framework, no build step)
- Image API: Python subprocess (requests library handles gzip)
- SFX API: Python subprocess (ElevenLabs)
- BGM: LibTV CLI
