# Fallout 76 Manager — IDE development handoff

## Start here

**Project:** https://github.com/aprieger/Fallout_76_Manager  
**Reference experience:** [Ghoul Earth build calculator](https://ghoul-earth.com/buildcalculator)  
**Direction:** Build a useful local weapon/armor/build calculator with an Invent-O-Matic inventory import. Use the reference calculator to understand desired behavior and compare outputs. Prioritize working features over more evidence-only interfaces.

**For the developer or IDE coding agent:** Read this document, inspect the current checkout and `AGENTS.md` if present, run the app and tests, then build a useful end-to-end slice. Do not assume the repository still matches this handoff; inspect `git status`, the current branch and recent commits first. Preserve unrelated work. The user authorizes changing the app and database design as needed; backward compatibility with prototype models is optional. Avoid destructive changes to real inventory or game files without a backup.

## Product goal

Provide the practical capabilities of the Ghoul Earth build calculator, with an additional local workflow for the player's own `itemsmod.ini` inventory. The user should be able to import weapons, browse and compare them, select a base weapon and appropriate mods and legendary effects, and explore stats and DPS under a defined scenario. Armor and power armor, build state and a more complete combat simulator follow as working slices. The original project initially deferred perks; the new direction uses Ghoul Earth as the broader long-term reference, so make perks a later feature rather than a blocker for weapon comparisons.

Desired behavior:

- Import and inspect character, inventory, stash, level and exported item-card data from Invent-O-Matic. Let the user distinguish multiple instances with the same name.
- Browse base weapons independently of the player's inventory. Offer regular and legendary mod options associated with the chosen weapon, separated by slot. Track what is known, assumed or unsupported; do not silently offer unrelated mods as confirmed.
- Show useful weapon stats and compare scenarios. Separate exported item-card observations from simulated values. Include firing DPS, reload-adjusted DPS and encounter results where the required data is available.
- Support player and legendary-effect scenarios, including low/high states for effects such as Bloodied, Aristocrat's and Gourmand's. Ultimately model target resistances, hit chance, range, criticals, sneak, encounter duration, projectile/explosive damage, charge and ramping as supported. Explain assumptions and missing inputs.
- Include armor and power armor with relevant modifications and defensive stats. Provide coherent navigation similar in capability to the reference, without requiring an identical interface.
- Refresh extracted game data from the locally installed game after updates, using a single action; do not overwrite the player's imported inventory as a side effect. The refresh should fail safely.

The goal is a working product, not a succession of research dashboards. Prefer reliable, narrowly scoped results and visible unsupported cases to a claimed complete simulator that guesses. Do not block an entire usable feature just because some game rules remain unknown.

## Existing repository and local setup

The most recently checked GitHub default branch was `main`, commit `c12540bd4983df60f1dfa7e89bb84a57079d039c` (`DPS M2.9: mod observed compatibility`). This is a reference point, not a claim about your current checkout.

The project at that point is a local Python web app with SQLite and static HTML/CSS/JavaScript. The README specifies Python 3.11+ and a modern browser. From the repository root:

```powershell
python -m fallout_manager.server
```

Visit `http://127.0.0.1:8080`. The local server has no authentication; keep it bound to localhost. Run tests with:

```powershell
python -m unittest discover -s tests -v
```

Useful entry points in the checked baseline:

| Path | Purpose |
|---|---|
| `fallout_manager/inventory.py` | Parse Invent-O-Matic exports. Despite the `.ini` extension, the accepted file is JSON. |
| `fallout_manager/server.py` | Local HTTP endpoints, static files, inventory import, simulator and refresh endpoints. |
| `fallout_manager/db.py` | SQLite storage, catalog and inventory snapshots, migrations and provenance. |
| `fallout_manager/refresh.py` | Stage and publish game-file refreshes. |
| `fallout_manager/esm.py`, `ba2.py`, `curves.py`, `game_catalog.py` | Existing ESM/BA2 readers, curve imports and catalog builder. |
| `fallout_manager/sim.py` | Current basic stat projection; not a complete combat model. |
| `fallout_manager/attachment_evidence.py`, `eligibility_trace.py` | Existing partial mod/record tracing. |
| `static/index.html`, `static/app.js`, `static/style.css` | Current UI. |
| `tests/` | Existing unit tests; synthetic fixtures validate code behavior, not game accuracy. |

Existing README sections and old milestone documents may contain earlier assumptions, outdated status or overly optimistic wording. Verify code and tests rather than treating old checklists as the current product plan.

### Patch status

Separate patches were delivered in chat after the checked GitHub commit. **Do not assume they were applied.** Inspect the checkout and use `git apply --check` before applying anything:

- `F76-M2-Configuration-Compatibility.patch`: an additional structural trace; it deliberately returns unknown, and is not a compatibility engine.
- `F76-Inventory-Weapon-Comparison.patch`: adds a preliminary side-by-side imported-weapon comparison. It was generated against the `c12540b` code state; later changes may require a rebase or manual reconciliation. It is not Ghoul Earth's engine.

These patches may be available from the ChatGPT conversation/saved files rather than the repository. If a file isn't in your IDE workspace, ask for that specific patch or continue from the checked-out code; do not assume it has been merged.

## Existing data and what it means

- `itemsmod.ini` contains player observations, not necessarily the precise installed OMOD identities. The importer maps equipment types using `filterFlag`; power armor recognition includes a name heuristic. Verify current code when changing it.
- Exported `damage`, `weaponDisplayRateOfFire`, `weaponDisplayRange`, weight and item-card entries reflect a snapshot and may reflect player state. **Do not add legendary or mod effects again** until you know what is already included. A server handle is not a Bethesda Form ID or guaranteed durable identity.
- Current inventory ranking uses `damage × display fire rate / 10`; that is an approximation, not a verified universal DPS formula. The preliminary comparison patch uses the same suggested rate and accepts manual reload and scenario inputs. Do not label either a complete combat calculation.
- Catalog/ESM data is distinct from inventory observations. The existing game import can read `SeventySix.esm`, `SeventySix - Startup.ba2` and English localization archives within its supported formats; record layouts, source overrides and effective load order are incomplete. Game refresh and inventory import are different actions.
- Typical local database files can be hundreds of megabytes. Do not commit player exports, databases, proprietary ESM/BA2 files, or raw game assets. Use small synthetic fixtures and hashes/provenance where useful. The user may have these files locally; check configured paths rather than assuming access.

### Known 10mm comparison

The user crafted two level-45 10mm pistols and reported removing perk cards. The game build was reported as likely `1.7.28.16`, not independently matched to source hashes. The factory pistol card showed damage 116, capacity 12, fire rate 43, range 119, VATS accuracy 60, AP 15, weight 2.4, value 32. The Standard Long Barrel version showed damage 116, capacity 12, fire rate 43, range 178, accuracy 59, AP 18, weight 3.54, value 38. Other player state was not fully established; avoid treating the figures as universal base values.

The indexed `WEAP 00004822` has a raw base damage field of 18 and raw max range of 2,538. A historical level-45 curve point was 77, which is not by itself proven final card damage. A 0.0468 range factor fit two controlled export observations closely; it remains a hypothesis outside those cases. Current source records include a default barrel `0005E633` and Standard Long Barrel candidate `0000469C`; common slot and keyword evidence does not alone prove full compatibility logic. Use this as a regression case with explicit build and configuration assumptions, not as a hardcoded one-item patch.

## Sources and reuse

1. **Ghoul Earth** is a feature and output reference: https://ghoul-earth.com/buildcalculator. The creator describes extracting game records and checking calculations in game. The previously reviewed page offered weapon-specific mod selectors, legendary stars, firing and reload DPS, and a staged formula inspector. No official reusable source repository, API, or downloadable compatibility dataset was established during the earlier investigation. Verify current availability and permissions before integrating; do not scrape or copy site code/data without an appropriate license or permission. Reference outputs are comparison data, not proof of game behavior.
2. **rng-76** is the previously identified older calculator: https://github.com/akarnokd/rng-76. GitHub identifies its repository license as Apache 2.0 and the site notes it is no longer maintained. Inspect its source, license, attribution/NOTICE requirements, data provenance, age and suitability before adopting components. Do not assume its stats or mechanics reflect current Fallout 76. If reused, pin a revision and preserve required notices and license text.
3. **xEdit / FO76Edit definitions** describe game record layouts: https://github.com/TES5Edit/TES5Edit. They help decode source fields but do not automatically prove runtime compatibility or complete gameplay semantics.
4. Prior project planning files, including the DPS specification and weapon mechanics spec, are supporting references. Adapt them to the current product direction rather than continuing old milestone gates by default.

## Recommended first delivery in the IDE

1. Run the checked-out app and test the real INI import on a private local database. Record baseline behavior and inspect any existing uncommitted or previously applied patches.
2. Choose the fastest lawful reusable calculation/data foundation. First check for a documented, permitted Ghoul Earth integration; if none exists, evaluate scoped reuse of the licensed rng-76 code/data versus the existing implementation. Document source revision, maintenance status, license, what is reused, and gaps. Do not promise parity based on feature lists alone.
3. Deliver one end-to-end **weapons** workflow: import inventory, select or compare owned items, choose a base and supported modifications when identity is known, and show scenario calculations with clear labels. Unsupported stats or compatibility stay visible as unknown. Do not require the player to manually certify every mod to use the app.
4. Add automated tests for actual import shapes, duplicate names, missing fields, math edge cases and data refresh safety. Use the known 10mm example and an independently sourced different weapon as comparison fixtures, with build/state limitations stated. Evaluate user-visible results rather than only adding more trace output.
5. Expand coverage incrementally to additional weapon families and legendary effects, then armor/power armor and broader build simulation. Report measurable coverage and limitations alongside each delivery.

**Acceptance for the first usable slice:** a user can launch the app, import a real export, inspect and compare two owned weapons, understand what values were imported versus calculated, and obtain a meaningful result without needing to interpret ESM traces. A separate base-weapon/mod workflow should expose supported options and tell the user when eligibility or an effect is unknown. Do not describe the first slice as feature parity with Ghoul Earth.

## Working agreement

- Work autonomously and continue across related tasks when possible. Ask for a file only when it is actually needed and cannot be derived from the current workspace; specify the exact file and why.
- This is a local development project, and the data model and UI may be redesigned. Avoid needless compatibility scaffolding, but safeguard user data before destructive changes.
- Do not fabricate compatibility, damage values, game build, reload time or coverage. Label approximations and missing inputs; distinguish a tool's reported value from an in-game observation.
- Do not silently copy third-party code, assets or datasets without a suitable license/permission. A public website and a browser-visible value do not by themselves grant permission to redistribute its source or database.
- Use `.gitignore` to keep private exports, databases and game files out of Git; check `git status` and `.gitignore` before committing.
- At each meaningful delivery, state what works, how it was tested, and what still does not work. Do not stop after delivering another evidence-only increment when implementation can proceed.
