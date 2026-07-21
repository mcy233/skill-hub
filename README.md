# Skill Hub

Game development skill showcase and asset generation toolkit.
Runs standalone (browser gallery) or as a set of AI-tool skills under `skills/`.

## Features

- **AI Image Generation** - Gemini / GPT-Image models via Huiyun API
- **AI Sound Effects** - ElevenLabs API + 49-slot management pipeline
- **AI Background Music** - LibTV CLI (Mureka V8)
- **Sprite Animation** - 4x4 grid splitting + video matting (OpenCV)
- **Image Processing** - Batch WebP conversion (Pillow)
- **Map Visualization** - GeoJSON to SVG

## Quick Start

The app is designed to be **cross-device**: no absolute paths are hardcoded, the
launchers resolve their own directory, and Node/Python are taken from `PATH`.

1. **Clone the repo**
   ```bash
   git clone https://github.com/mcy233/skill-hub.git
   cd skill-hub
   ```

2. **Configure environment**

   Copy `.env.example` to `.env` and fill in your API keys (see [Configuration](#configuration)):
   ```bash
   # Windows (PowerShell)
   Copy-Item .env.example .env
   # macOS / Linux
   cp .env.example .env
   ```

3. **Install Python dependencies** (only needed for the generation/processing skills;
   the Node server itself has zero dependencies):
   ```bash
   pip install -r requirements.txt
   ```

4. **Start the server**
   ```bash
   # Windows: double-click start.bat  (or run it in a terminal)
   start.bat

   # macOS / Linux:
   chmod +x start.sh && ./start.sh

   # Or, on any OS, run directly:
   node server.mjs
   ```
   Override the port with the `PORT` env var (default `3000`).

5. **Open** http://localhost:3000

## Requirements

| Component | Version | Needed for |
|-----------|---------|------------|
| Node.js   | 18+     | The server (required) |
| Python    | 3.10+   | Image / SFX / sprite / webp / docx skills |
| FFmpeg    | any     | SFX & BGM audio post-processing (native binary, on PATH) |
| LibTV CLI | 1.1.1+  | AI Background Music generation only |

Python packages are pinned in [`requirements.txt`](./requirements.txt):
`requests`, `PyYAML`, `Pillow`, `opencv-python`, `numpy`, `python-docx`.

## Configuration

All secrets live in `.env` (never committed — it is in `.gitignore`).
Copy `.env.example` and fill in:

| Variable | Purpose |
|----------|---------|
| `PORT` | Server port (default `3000`) |
| `PYTHON` | Python interpreter (default `python`; the server falls back to `python` on PATH) |
| `ELEVENLABS_API_KEY` | SFX generation (ElevenLabs) |
| `HUIYUN_API_KEY` / `HUIYUN_API_URL` / `HUIYUN_DEFAULT_MODEL` | Image generation (Huiyun API) |
| `HUB_PROXY_PASSWORD` | Optional password to gate the generation endpoints |

Features whose keys/tools are missing simply show as unavailable in the UI —
the gallery and all local assets still work.

### Optional: FFmpeg (audio post-processing)

```bash
# Windows
winget install Gyan.FFmpeg
# macOS
brew install ffmpeg
# Linux
sudo apt install ffmpeg
```

### Optional: LibTV CLI (AI Background Music)

The BGM feature calls the LibTV CLI. Install it and log in once:

```bash
# Windows (PowerShell)
iwr https://liblibai-web-static.liblib.cloud/cli/1.1.1/install-libtv-cli.ps1 -useb | iex
# macOS / Linux
curl -fsSL https://liblibai-web-static.liblib.cloud/cli/1.1.1/install-libtv-cli.sh | bash

# Then authenticate (opens a browser):
libtv login web
```

The CLI installs to `~/.libtv/` (`libtv.exe` on Windows, `libtv` otherwise), which
is exactly where the server looks for it.

After logging in you must bind a **canvas/project** to the repo folder (otherwise
generation fails with `缺少项目 / missing project`). Run this **from the repo root**:

```bash
# Reuse an existing canvas (list them and copy a uuid) ...
libtv project list
# ... or create a new one:
libtv project create "BGM Generation"

# Bind it — writes .libtv/project.json (account-specific, git-ignored):
libtv project use <projectUuid>
```

Restart the server after logging in and binding the project.

## Project Structure

```
skill-hub/
  server.mjs           # Node.js server (no build step, zero deps)
  start.bat            # Windows launcher (portable)
  start.sh             # macOS / Linux launcher (portable)
  requirements.txt     # Python dependencies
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

## Tech Stack

- Backend: Node.js (zero dependencies, uses built-in http module)
- Frontend: Vanilla HTML/CSS/JS (no framework, no build step)
- Image API: Python subprocess (requests library handles gzip)
- SFX API: Python subprocess (ElevenLabs)
- BGM: LibTV CLI (Mureka V8)
