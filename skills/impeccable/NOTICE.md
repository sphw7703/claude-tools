# Third-party skill: impeccable

This folder is a copy of the Claude Code build of the `impeccable` skill by Paul Bakaus
([impeccable.style](https://impeccable.style)).

- Source: https://github.com/pbakaus/impeccable (folder `.claude/skills/impeccable`)
- Commit copied: `e133001fee028d577d3640aecc107f4d6805cf34` (skill 4.12.1, engine 0.1.33)
- License: Apache License 2.0, full text in [`LICENSE`](LICENSE). Upstream third-party notices
  (platform references derived from ehmo's MIT `platform-design-skills`) are in the upstream `NOTICE.md`.
- Changes: none to the skill itself. Only this `NOTICE.md` and the upstream `LICENSE` file were added.

The rest of this repository is under the MIT license. That license does not apply to this folder.

## What the scripts do

Read before the copy was added:

- `scripts/impeccable` (and `impeccable.cmd` on Windows) is a launcher. It runs a prebuilt engine binary
  found next to it, in `~/.impeccable/bin`, or on `PATH`; otherwise it downloads the binary of the pinned
  engine version from the project's GitHub releases into `~/.impeccable/bin/<version>/` and refuses it unless
  its SHA-256 matches `scripts/engine-checksums.txt`.
- `scripts/live-browser*.js` and `modern-screenshot.umd.js` are injected into your own page in live mode and
  talk only to the local helper on `localhost`.

## Updating

Replace the folder content with the new upstream `.claude/skills/impeccable`, reread the launcher and the
checksums file, and update the commit above. Or install upstream directly: `npx skills add pbakaus/impeccable`.
