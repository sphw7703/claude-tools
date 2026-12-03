---
name: roblox-map-upgrade
description: Visually upgrade an existing, playable Roblox map to "AAA, a map sold 5,000 euros" by a proven, ordered method - technical file, before screenshots, audit and counter-audit, art direction, then one improvement pass at a time (light and sky, relief and water, materials, surroundings and depths, kits, vegetation, life and sound, finishing, mobile hook), each integrated, published, recaptured at the same framings and judged before the next. A script holds the state per game and map, refuses to advance without proof and renders the full brief of the next step. Profiles per game (Sheep Games complete, ZReaper skeleton). Use whenever the owner asks to improve, redo or bring a playable map to the norm, even without naming the skill. French triggers - "améliore visuellement la map", "passe la map au niveau AAA", "refais le décor de la map", "mets la map à la norme".
---

# roblox-map-upgrade

Turns a playable map into a premium one without touching gameplay. Designing a NEW map or a new shape is `roblox-maps`;
the shared asset library is `roblox-assets`. The game's own norm (profile key `norme`, e.g. `docs/NORME-MAPS.md`) sets the
bar and wins over this skill; the game's sub-skill (Sheep Games: `.claude/skills/ameliorer-map/`) adds its specifics.

**What it does not do:** it never invents rules, gameplay, plans, hitbox sizes, spawns or cameras of play; it never does the
creative work itself and calls no model. The script guarantees order, proofs and briefs; agents do the work.

`$U` below means `python3 ~/.claude/skills/roblox-map-upgrade/scripts/upgrade.py` (type it in full: zsh does not split a
variable). Every command prints JSON. `<game>` is a profile of `config/profils/` (`sheep-games`, `zreaper`), `<place>` the
game's map id (Sheep Games: `QUAKE/nef`, `Accueil/spawn`). State: `~/.cache/roblox-map-upgrade/<game>/<place>/`.

## Steps

0. `$U doctor <game>` must be green (local paths in `local.env`, repo, norm and tools present, every brief renders).
1. `$U ouvrir <game> <place> [--passes p1,p2,...] [--pilote]` (optional: `suivant` opens with all passes).
2. Loop: `$U suivant <game> <place>` gives the step, the advised agent (type, model, effort), the expected proof and the
   COMPLETE brief (also saved in `mandats/`). Hand that brief, unchanged, to an agent of that type, model and effort.
   Several places at once: one pass for all places, published, then the next (`$U bilan <game>` flags a gap above one pass).
3. When the agent reports, `$U valider <game> <place> <step> [--preuve <file>]`. Order: `dossier`, `capture`, `audit`,
   `contre-audit`, `direction`, then for each pass `passe:pN` and `juge:pN`, then `fin`.
   - a pass needs its lot report (commit on the integration branch, after-screenshots, bot game when ground or collisions
     changed, Blender sheets for kits) AND a method-journal entry: `$U journal <game> <place> --lot <lot> --outil "<exact command>"
     --test "<what was checked, how>" --piege "<what broke, the fix>" --duree <min> --modele <m> --resultat "<one line>"`;
   - a judge must not have done the pass, Opus or Fable only; `a_reprendre` sends the pass back with the judge's leftovers,
     two correction rounds at most, then exit 14: hand back to the owner;
   - a pass that does not apply: `$U sauter <game> <place> passe:pN --motif "<why, 20 chars+>"` (p9, mobile, is a hook for a
     future dedicated skill and is skipped this way until it exists);
   - `fin` refuses anything under the norm's thresholds (overall 8/10, no A criterion under 7, 0 blocking or major open,
     fps, triangles, cameras judged, identity texts and loading image, loading time measured).
4. `$U etat <game> <place>` for one place, `$U bilan <game>` for all.

Briefs come from versioned templates (`mandats/*.md`, first line `<!-- gabarit <name> vN -->`), the audit grid
(`references/grille.md`), passes and their criteria (`config/passes.json`), proportionate validation (`config/validation.json`)
and known pitfalls (`references/pieges.md`). Enrich them from the method journal as the campaign learns; bump the version.

## On error

Read `erreur` and the details, fix the cause (usually: the agent's proof is incomplete, so send it back with that line), rerun.
Exit codes: 1 bad input; 2 profile or `local.env` incomplete; 3 doctor red; 10 proof refused; 11 step out of order (the next
pass waits for the previous judge); 12 norm thresholds not met; 13 tool missing from the profile (skeleton game) or hook pass;
14 correction rounds exhausted. Two attempts on a script failure, then report.
Tests: `cd ~/.claude/skills/roblox-map-upgrade && python3 -m unittest discover -s tests`.

## New game

Copy `config/profils/sheep-games.json`, fill `local.env` (see `local.env.example`), keep the `manque` list honest until
`doctor` is green. ZReaper waits for the capture tour, budget measure, Terrain relief and kit chain to move into the shared
code base (skill `roblox-socle`).
