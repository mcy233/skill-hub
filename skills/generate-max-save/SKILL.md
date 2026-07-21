---
name: generate-max-save
description: >
  This skill should be used when an agent needs to generate a "max level"
  demo save file for a game, with all stats maxed, resources capped,
  cities unlocked, and players at full potential. Configurable via a
  YAML config that points to the game's data modules and defines the
  max values. Ideal for creating demo saves for testing, screenshots,
  or giving reviewers instant access to end-game content.
---

# Generate Max Save

Produce a fully-unlocked, max-level demo save file through a configurable
Node.js script. Points to the game's data modules (teams, cities, balance)
and generates a save JSON with all stats maxed, resources capped, and
content unlocked.

## Start The Pipeline

1. Install the bundled template:

   ```bash
   python <skill-dir>/scripts/install_pipeline.py --target <project-dir>/tools/max-save
   ```

2. Copy `config.example.yml` to `config.yml` and point `data_root` to the
   game's data directory. Adjust max values as needed.

3. Ensure Node.js 18+ is available.

## Configure

Edit `config.yml`:

- `data_root`: path to the directory containing `teams.js`, `cities.js`,
  `balance.js` (relative to the script's parent)
- `stat_keys`: the attribute names used in the game
- `max_stat` / `max_level` / `max_star`: cap values
- `max_gold` / `max_fans` / `max_fame` / etc.: resource caps
- `default_team`: which team to generate the save for
- `output_path`: where to write the save JSON

## Generate The Save

```bash
node scripts/generate-max-save.mjs                    # default team
node scripts/generate-max-save.mjs wolves             # specific team
node scripts/generate-max-save.mjs --out ../save.json # custom output
node scripts/generate-max-save.mjs --dry-run          # preview only
```

The script:
1. Dynamically imports the game's data modules (teams, cities, balance)
2. Maxes out all player stats, levels, stars
3. Caps all resources (gold, fans, fame, fragments, tickets)
4. Unlocks all cities and exploration data
5. Sets season to free-explore mode
6. Writes a versioned save JSON

If the data modules aren't found, it generates a minimal shell save with
just the resource caps (useful for testing the import flow).

## Integrate And Verify

1. Import the generated save via the game's save management UI.
2. Verify all players show max stats and SSR rarity.
3. Confirm all cities are unlocked and explorable.
4. Check that resources display correctly (gold, fans, etc.).
5. Test that the save loads without errors on a fresh session.

## Guardrails

- The save format must match the game's SaveManager expectations. If the
  game's save schema changes, update the script's output structure.
- The script imports game data modules via ESM `import()`. Ensure the data
  files use ES module exports.
- Max values in config should match the game's balance constants to avoid
  display glitches (e.g. level cap shown as 99 but game caps at 60).
- Do not distribute max saves to production players; this is for
  demos/testing/review only.
