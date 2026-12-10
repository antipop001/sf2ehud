# CLAUDE.md — sf2ehud (Argon Combat HUD, Starfinder 2e port)

Shared conventions live in `~/CLAUDE.md` (drive layout, `agy`, Ralph loops). This file is only what is specific here.

- **What:** fork of `Saibot393/enhancedcombathud-pf2e` v4.0.2, retargeted to the Foundry `sf2e` system. Module id `enhancedcombathud-sf2e`. Work branch `sf2e`; `origin` = `antipop001/sf2ehud`, `upstream` = Saibot393.
- **Key fact:** the sf2e system is built from the `foundryvtt/pf2e` repo, so `game.pf2e.*` and `PF2E.*` lang keys work unchanged. Anything keyed on the system id (settings namespace, `flags.<id>`, `systems/<id>/` paths, the actions pack) must go through `game.system.id` or the `systemPath()` / `actionUUID()` helpers in `scripts/utils.js`. Never write the literal `"pf2e"` for those.
- **Rules authority:** NotebookLM "SF2E" `758a4ef0-88a2-49a8-bdba-bdad34058dcd` (use `nlm notebook query`; the `notebooklm` CLI hit a CSRF error 2026-10-16) and https://2e.aonsrd.com/.
- **Starfinder 1e HUD (`Saibot393/enhancedcombathud-sfrpg`) is an aesthetics source only** (operator's rule, 2026-10-16): icons, colours, styling. Never take rules, actions, weapon-set behaviour or mechanics from it; SF1e rules differ from SF2e. Its CSS and `WeaponSets.hbs` encode SF1e's single-slot weapon sets, so they count as rules. Credit any borrowed icon in `icons/LICENSE.md`.
- **No build step.** Plain ES modules; the gate is `node --check` on every script plus JSON validation, which `tools/deploy_smoke.sh` runs before deploying.

## Releasing

- Bump `version` in `module.json` **and** the `download` URL's `/download/v<version>/module.zip` to match (the builder refuses a mismatch). `manifest` stays `.../releases/latest/download/module.json`.
- `tools/build_release.py <outdir>` writes `module.zip` (runtime files only, `module.json` at the root) and a copy of `module.json`.
- Commit, `git tag v<version>`, push the tag, then `gh release create v<version> -R antipop001/sf2ehud --target sf2e <outdir>/module.json <outdir>/module.zip`. Both assets are required: Foundry reads the manifest from the latest release and downloads the zip it names.
- **Verify a release by installing it with Foundry's own installer**, not by checking the URLs: restart Foundry (world drops to /setup), move the dev copy out of `Data/modules` to `/tmp` on the box, then `tests/e2e/install_from_manifest.py` (calls `game.installPackage` with the public manifest), relaunch the world, run the suites. This caught a real bug in 0.1.0: **a zip without explicit directory entries fails to install** ("The file scripts/settings.js ... does not exist") although every file is in it. `build_release.py` now writes them.
- The fork's default branch is upstream's `main` (the PF2e code); the release is cut from `sf2e`.

## Smoke server (foundrySB, CT 211 — shared with rt/wfvtt; details in `~/wfvtt/CLAUDE.md` §3)

- World **`sf2e-smoketest`**, system sf2e 1.7.2, Foundry 14.371, GM seat `Gamemaster` (no password). Argon core `enhancedcombathud` 5.1.0 is installed and enabled. (Updated and migrated 2026-12-02; pre-migration tarball at `/tmp/sf2e-smoketest-premigration-20261202-171027.tar.gz` on the box, plus Foundry's own migration backup.)
- **Update server packages** with `tests/e2e/update_packages.py system:sf2e=<manifest> module:enhancedcombathud=<manifest>` (Foundry's installer, world down), then relaunch with `WF_ACCEPT_MIGRATION=1` only after backing up the world: the migration is one-way.
- Deploy: `tools/deploy_smoke.sh` (syntax gate → rsync → restart). **A restart drops the world to /setup**; relaunch with
  `set -a; . ~/.config/wfvtt-smoke; set +a; WF_SMOKE_WORLD=sf2e-smoketest /mnt/project_data/tools/playwright-venv/bin/python ~/wfvtt/tools/launch_smoke_world.py`
- Tests: `PLAYWRIGHT_BROWSERS_PATH=/mnt/project_data/playwright /mnt/project_data/tools/playwright-venv/bin/python tests/e2e/<script>.py` (the 3.12 venvs died in the Python 3.14 upgrade; see `~/CLAUDE.md` §1)
  - `smoke_hud.py [iconic]` enables the module, imports an iconic (default: lowest level), binds Argon, reports page errors, screenshots.
  - `probe_hud_detail.py` strikes/skills drawer/live rolls; `probe_sets_npc.py` weapon sets, tooltips, an NPC bind.
  - `probe_spells.py` spell panels per action cost, slot/focus uses, tooltips, and casts through the HUD's own click actions (consumes slots; restore afterwards).
  - `probe_conditions.py` Argon 5.1.0 Conditions tab: renders, level badges, left/right-click stepping; removes what it added.
  - `probe_primary_target.py` soldier Primary Target on an area weapon (default actor `Epitaph`): Area Fire costs 2 actions with no MAP buttons; the toggle switches to the free-action ranged Strike. Runs on a temporary copy of the actor and deletes it, because shots spend ammo. **Never fire weapons on the operator's own actors**; the user-made Epitaph lost its one loaded round to an early run on 2026-12-09 and was restored from the world's LevelDB history.
  - `probe_fire_modes.py` area weapons, grenades, automatic weapons (Strike/Auto-Fire toggle), Primary Target on an automatic weapon, HUD reload (fills the magazine, Reload cost), NPC area attack cost and NPC tooltips. Throwaway actors in a temporary combat, all deleted afterwards.
  - **Target a specific actor** with `SF2E_SMOKE_ACTOR="<exact world actor name>"`; otherwise the probes use the first character.
  - **Higher levels:** compendium iconics stop at level 7. `setup_leveled.py "Zemir (Level 7)" 10` imports a copy, raises it through the system's level-up path (class features, HP) and places its token. Spell slots, skill ranks, feats and gear stay at the source level: those are build choices, not something to invent. `list_iconics.py` / `iconic_classes.py` show what is available.
- **Probe gotcha:** Argon builds panel buttons on demand (`await panel._getButtons()`), not in `_buttons`; a spell button's action is `_clickAction`. Bigger actors take longer to bind, so poll for `ui.ARGON._actor` and `components.drawer` instead of a fixed sleep.
- **Gotchas:** v14 join field is `select[name="userId"]` and its options render after networkidle (wait for them). `page.screenshot` hangs on the WebGL canvas headless; capture via CDP `Page.captureScreenshot` (done in the scripts). Argon only binds on token control if enabled: call `ui.ARGON.toggle(true)`. `skipDialog` does not suppress the strike `CheckModifiersDialog`; race rolls with a timeout.
- **Argon core 5.1.0+ drawer:** core appends a Conditions tab built from `CONFIG.statusEffects` as an array; on pf2e/sf2e it is an object. `PF2EDrawerPanel` overrides `conditionsPanel`, `getConditionLevel` and `changeCondition`. Use `actor.hasCondition`, not `actor.statuses`, for active state.
- **sf2e weapon fire modes** (`utils.js`): an area weapon's strike entry is `type: "area-fire"` (1 variant, glyph 2) with the plain Strike in `altUsages`; an automatic weapon's is a normal strike with `auto-fire` in `altUsages`; grenades are `area-fire` with glyph 1 and no alt. The system's area roll returns nothing, so don't use its return value as "used". Area Fire rolls don't spend ammo or grenades in the system either (only Strikes do).
- Player characters start with **empty weapon sets by design** (upstream only auto-fills NPCs); drag weapons in or set `flags.enhancedcombathud.weaponSets`.
