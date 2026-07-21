---
name: fetch-esports-assets
description: >
  This skill should be used when an agent needs to batch-fetch esports team
  logos and player avatars from wanplus.cn, including session handling,
  paginated team data crawling, and image downloading with a full mapping
  JSON. Ideal for seeding a new esports game project with real team and
  player roster assets.
---

# Fetch Esports Assets

Crawl team logos and player avatars from wanplus.cn through a single
session-aware script that handles cookie/token authentication, paginated
ranking data, and image downloading with a complete mapping file.

## Start The Pipeline

1. Inspect the target project's asset directory layout and roster data
   format before installing.
2. Install the bundled template:

   ```bash
   python <skill-dir>/scripts/install_pipeline.py --target <project-dir>/tools/esports-fetcher
   ```

3. Copy `config.example.yml` to `config.yml` and adjust the game type,
   output directories, and crawl depth.

## Configure The Crawl

Edit `config.yml`:

- `game` / `game_id`: target esport (kog=王者荣耀, lol=英雄联盟, etc.)
- `team_pages`: how many ranking pages to crawl (default 4)
- `output_dir`: where to save images (default `../resources`)
- `delay_seconds`: request interval to avoid rate-limiting (default 0.5s)
- `mapping_file`: output JSON mapping team/player IDs to names

## Run The Crawl

```bash
pip install -r requirements.txt
python scripts/fetch_esports_assets.py --dry-run      # preview
python scripts/fetch_esports_assets.py                 # full crawl + download
python scripts/fetch_esports_assets.py --teams-only    # data only, no images
python scripts/fetch_esports_assets.py --assets-only   # images only (needs prior mapping)
```

The script:
1. Visits the ranking page to obtain a session cookie + gtk token
2. Paginates through team ranking AJAX endpoints
3. Downloads each team logo to `<output>/teams/<teamId>.png`
4. Downloads each player avatar to `<output>/players/<playerId>.png`
5. Writes a complete mapping JSON (teams + players + IDs + names)

## Integrate And Verify

1. Confirm downloaded images exist in the expected directories.
2. Wire the mapping JSON into the project's data layer (teams.js, etc.).
3. Verify image dimensions are consistent; resize with convert-images-webp
   if needed.
4. Report how many teams and players were fetched, and any failures.

## Guardrails

- Respect the source site's rate limits; do not reduce `delay_seconds`
  below 0.3s.
- This tool fetches publicly available roster data and logos for
  development/prototyping. Verify licensing before commercial use.
- The wanplus API may change without notice; if auth fails, check whether
  the token algorithm or endpoints have shifted.
- Do not commit the full mapping JSON if it contains sensitive internal IDs.
