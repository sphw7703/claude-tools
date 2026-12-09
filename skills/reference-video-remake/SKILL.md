---
name: reference-video-remake
description: Analyse a reference motion-graphics video frame by frame (every frame extracted, cuts, per-frame motion, pan and zoom, easing per shot, audio beats, numbered contact sheets), then build an original video with the same rhythm and motion language as a HyperFrames project, rendered in 4K with 16-sample motion blur on every CPU thread and the GPU. Use when the user gives a reference video (ad, product launch, intro, explainer) and asks to analyse it, to make a video "like this one", to reproduce its timing, cuts or motion style, or to render an HTML/GSAP animation with motion blur.
---

# reference-video-remake

The script does the measuring and the rendering; the agent does the reading and the creative work.
The remake borrows rhythm, shot lengths, easing and transitions, never the reference's brand, logo, text, footage or
music: the content comes from the user's own product and assets.

## Commands

Script: `~/.claude/skills/reference-video-remake/scripts/remake.py`. The last stdout line is JSON.

- `doctor`: ffmpeg, ffprobe, node (18+), npm. Run it first on a new machine.
- `analyze VIDEO --out DIR [--cuts 1.1,3.2,...] [--cut-floor 0.015] [--cut-ratio 3] [--min-shot-frames 8]`:
  frame-by-frame analysis. Writes
  - `frames/f00001.jpg`...: **every frame** (320 px wide; file number = frame index + 1);
  - `sheets/sNN_pMM.jpg`: per shot, every frame tiled 6x5 row-major, each tile stamped with its frame index;
  - `analysis.json`: `fps`, `frames`, `cut_frames`, `cuts` (s), `shots[]` (frames, times, `easing`, `motion_mean`,
    `motion_peak_frame`, `pan_x_total`, `pan_y_total`, `zoom_total`, `sheets`), `per_frame` arrays (`motion`,
    `scene_score`, `pan_x`, `pan_y`, `zoom`, `audio_rms_db`), `audio_onsets` (s), `blur_plan` (1 still / 3 slow / 5 fast);
  - `analysis.md`: the shot table with an empty **What happens** column.
- `scaffold DIR --analysis analysis.json [--width 3840 --height 2160 --fps N --duration S --title T --lang en --music FILE --force --no-install]`:
  HyperFrames project with the reference's cuts, one placeholder layer per shot (using the shot's measured easing),
  `js/plan.js` (blur plan), pinned `package.json`, `npm install`, `gsap.min.js` copied into `js/`.
- `render DIR [--test START LENGTH] [--samples 16] [--workers N] [--no-gpu-encode] [--out FILE]`: renders
  `renders/final.mp4` (or `renders/test.mp4`), then checks resolution, duration, audio and size with ffprobe.

## Workflow

1. `doctor`, then `analyze` the reference into a scratch folder.
2. **Read it frame by frame.** Open every sheet of every shot (`Read` on the jpg). For each shot write in
   `analysis.md` what enters, from where, how it moves, on which frame the motion peaks, and how it hands over to the
   next shot (hard cut, match cut, whip, zoom-through, mask wipe). Open single frames from `frames/` where a sheet is
   ambiguous (motion blur, fast transitions). Check each detected cut on its sheet: detection is a candidate list.
   A cut that is really continuous motion is removed, a missed one is added; then rerun `analyze --cuts ...`
   with the corrected times so shots, sheets and easing follow them.
3. Write the shot plan for the new video with the user: same shot count and durations (or scaled), the user's own
   messages and assets per shot. Show it before coding.
4. `scaffold` the project, then write each shot in `js/scenes.js`. Rules of the scene engine:
   - `mount(stage)` builds every element once and returns `render(t)`; `render` is a pure function of time
     (no state, no `Math.random` at render time: use `rng(seed)` at mount);
   - author at 1920x1080 inside `#stage` (it is zoomed to the output size); use `T(t, a, b, ease)` for progress;
   - keep the reference's measured timing: a shot's main move peaks near its `motion_peak_frame`, and accents land
     on `audio_onsets`;
   - `CUTS` must list every hard cut: the motion blur never mixes samples across a cut.
5. Preview with `npx hyperframes preview` in the project, then `render DIR --test START 2` on the busiest shot and
   look at the frames (`ffmpeg -ss T -i renders/test.mp4 -frames:v 1 f.png`).
6. Full `render`. 4K with 16 samples is slow (about 10 frames a minute on 12 threads): tell the user the estimate
   and run it in the background.

## Exit codes

| Code | Meaning | Action |
|---|---|---|
| 0 | success | read the JSON |
| 1 | unexpected (ffmpeg or npm error, bug) | read `error`; repair the script, at most two attempts, then report |
| 2 | invalid input (missing file, not a project, folder not empty) | fix the arguments |
| 5 | missing dependency | install it (`winget install Gyan.FFmpeg`, Node LTS) |
| 6 | render failed | read the log printed above the JSON (usually a scene error in the browser) |

## Limits

- `render-blur.mjs` calls HyperFrames producer internals (`createRenderJob`, `config.motionBlur`) that the CLI does
  not expose; it is tested with `hyperframes` 0.9.85, pinned by `scaffold`. Do not upgrade without a test render.
- Pan and zoom come from row and column intensity profiles: good for camera pans and push-ins, blind to rotation,
  and fooled by large objects moving inside the frame. Trust the sheets over these numbers.
- Easing labels (`ease-out`, `ease-in`, `ease-in-out`, `linear`, `hold`) come from where motion is concentrated in
  the shot, not from a curve fit.
- Frame labels on the sheets need a TrueType font (Arial on Windows and macOS, DejaVu on Linux); without one the
  sheets are unlabelled and the frame range is in `analysis.json`.

Tests: `python3 -m unittest discover -s tests` (the end-to-end test needs ffmpeg).
