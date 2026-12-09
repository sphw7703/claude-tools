#!/usr/bin/env python3
"""Analyse a reference motion-graphics video frame by frame, scaffold a HyperFrames project from the
analysis, and render it with sub-frame motion blur.

Subcommands:
  doctor                          check ffmpeg, ffprobe, node, npm
  analyze VIDEO --out DIR         per-frame analysis: cuts, motion, global pan/zoom, audio level, every frame
  scaffold DIR --analysis JSON    HyperFrames project with one placeholder scene per shot
  render DIR [--test START LEN]   motion-blur render (16 samples, all CPU threads, GPU), then verify the file

Output: the last stdout line is JSON. Exit codes:
  0 success; 1 unexpected error; 2 invalid input; 5 missing dependency; 6 render failed.
Python 3.9+, standard library only.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

EXIT_OK, EXIT_UNEXPECTED, EXIT_INVALID, EXIT_MISSING, EXIT_RENDER = 0, 1, 2, 5, 6
SKILL_DIR = Path(__file__).resolve().parents[1]
TEMPLATES = SKILL_DIR / "templates"
HYPERFRAMES_VERSION = "0.9.85"   # render-blur.mjs uses producer internals of this version
GSAP_VERSION = "3.12.5"
PROFILE_W, PROFILE_H = 160, 90   # tiny gray frames for global motion
SHEET_COLS, SHEET_ROWS, THUMB_W = 6, 5, 240
FONT_CANDIDATES = ("C:/Windows/Fonts/arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
                   "/Library/Fonts/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


class Failure(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def need(tool):
    path = shutil.which(tool)
    if not path:
        raise Failure(EXIT_MISSING, "%s not found on PATH" % tool)
    return path


def run(cmd, cwd=None, capture=True):
    proc = subprocess.run(cmd, cwd=cwd, capture_output=capture, timeout=None)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace")[-2000:] if capture else ""
        raise Failure(EXIT_UNEXPECTED, "command failed (%s): %s" % (Path(cmd[0]).name, err.strip()))
    return proc


# ---------- parsing helpers (pure, unit-tested) ----------

def parse_metadata_print(text, key):
    """Parse ffmpeg `metadata=print:file=` output into {frame_index: float}."""
    values, frame = {}, None
    for line in text.splitlines():
        m = re.match(r"frame:(\d+)\s", line)
        if m:
            frame = int(m.group(1))
            continue
        if frame is not None and line.startswith(key + "="):
            raw = line.split("=", 1)[1].strip()
            try:
                values[frame] = float(raw)
            except ValueError:
                values[frame] = float("-inf") if "inf" in raw else 0.0
    return values


def detect_cuts(scene_scores, n_frames, floor, ratio, min_len, window=4):
    """Candidate frames where a new shot starts (frame 0 excluded), at least min_len frames apart.
    Motion graphics cut between near-identical backgrounds, so absolute scene scores stay small (0.03 is a
    real cut) while fast motion inside a shot scores higher. A cut is a local peak that stands `ratio` times
    above the median of its neighbours. shortcut: whip pans and continuous fly-ins still slip through;
    the agent confirms each candidate on the numbered sheets."""
    s = [scene_scores.get(f, 0.0) for f in range(n_frames)]
    cuts, last = [], 0
    for f in range(1, n_frames):
        around = sorted(s[max(0, f - window):f] + s[f + 1:f + 1 + window])
        median = around[len(around) // 2] if around else 0.0
        peak = s[f] >= max(s[max(0, f - 2):f + 3])
        if s[f] >= floor and peak and s[f] >= ratio * max(median, 0.002) and f - last >= min_len:
            cuts.append(f)
            last = f
    return cuts


def classify_easing(curve, hold_threshold):
    """Motion profile of one shot from its per-frame motion magnitudes."""
    if not curve or max(curve) < hold_threshold:
        return "hold"
    total = sum(curve)
    if len(curve) < 3 or total <= 0:
        return "linear"
    com = sum(i * v for i, v in enumerate(curve)) / total / (len(curve) - 1)
    mean = total / len(curve)
    if com < 0.38:
        return "ease-out"      # motion front-loaded, then decays
    if com > 0.62:
        return "ease-in"       # motion builds toward the end
    return "linear" if max(curve) / mean < 1.6 else "ease-in-out"


def blur_plan(motion, still=0.4, fast=3.0):
    """One character per frame: 1 still, 3 slow, 5 fast (the render draws '1' frames sharp)."""
    return "".join("1" if m < still else "3" if m < fast else "5" for m in motion)


def profile_shift(a, b, max_shift):
    """Best integer shift s so that b[i] ~ a[i - s] (sum of absolute differences, overlap-normalised)."""
    best, best_cost = 0, float("inf")
    n = len(a)
    for s in range(-max_shift, max_shift + 1):
        lo, hi = max(0, s), min(n, n + s)
        if hi - lo < n // 2:
            continue
        cost = sum(abs(b[i] - a[i - s]) for i in range(lo, hi)) / (hi - lo)
        if cost < best_cost:
            best, best_cost = s, cost
    return best


def profile_zoom(a, b, factors):
    """Scale factor about the centre that best maps profile a onto profile b."""
    n, c = len(a), (len(a) - 1) / 2
    best, best_cost = 1.0, float("inf")
    for k in factors:
        cost, count = 0.0, 0
        for i in range(n):
            j = c + (i - c) / k          # source index in a that lands on i in b
            if 0 <= j <= n - 1:
                lo = int(j)
                hi = min(lo + 1, n - 1)
                v = a[lo] + (a[hi] - a[lo]) * (j - lo)
                cost += abs(b[i] - v)
                count += 1
        if count > n // 2 and cost / count < best_cost:
            best, best_cost = k, cost / count
    return best


def global_motion(frames_gray, w, h):
    """Per-frame (dx, dy, zoom) between consecutive frames from row/column intensity profiles.
    shortcut: projection profiles are coarse (pan and zoom only, confused by objects moving inside the frame);
    upgrade to optical flow (OpenCV) if per-object motion is needed."""
    zooms = [1 + i / 100 for i in range(-8, 9)]
    out, prev = [], None
    for raw in frames_gray:
        cols = [sum(raw[y * w + x] for y in range(h)) / h for x in range(w)]
        rows = [sum(raw[y * w:(y + 1) * w]) / w for y in range(h)]
        if prev is None:
            out.append((0.0, 0.0, 1.0))
        else:
            dx = profile_shift(prev[0], cols, w // 8)
            dy = profile_shift(prev[1], rows, h // 8)
            zoom = profile_zoom(prev[0], cols, zooms) if abs(dx) <= 1 else 1.0
            out.append((dx / w, dy / h, zoom))
        prev = (cols, rows)
    return out


def audio_onsets(levels_db, fps, rise_db=6.0, floor_db=-40.0, min_gap_s=0.15):
    """Frames where the audio level jumps (beats, hits): a cue for where cuts and accents land."""
    onsets, last = [], -10 ** 9
    for f in range(3, len(levels_db)):
        cur = levels_db[f]
        base = min(levels_db[f - 3:f])
        if cur > floor_db and cur - base >= rise_db and f - last >= min_gap_s * fps:
            onsets.append(f)
            last = f
    return onsets


def build_shots(cuts, n_frames, fps, motion, gm, hold_threshold):
    bounds = [0] + cuts + [n_frames]
    shots = []
    for i in range(len(bounds) - 1):
        a, b = bounds[i], bounds[i + 1]
        curve = motion[a:b]
        pan_x = sum(g[0] for g in gm[a + 1:b])
        pan_y = sum(g[1] for g in gm[a + 1:b])
        zoom = 1.0
        for g in gm[a + 1:b]:
            zoom *= g[2]
        peak = max(range(len(curve)), key=lambda k: curve[k]) if curve else 0
        shots.append({
            "index": i + 1, "start_frame": a, "end_frame": b, "frames": b - a,
            "start": round(a / fps, 3), "end": round(b / fps, 3), "duration": round((b - a) / fps, 3),
            "easing": classify_easing(curve, hold_threshold),
            "motion_mean": round(sum(curve) / max(1, len(curve)), 3),
            "motion_peak_frame": a + peak,
            "pan_x_total": round(pan_x, 3), "pan_y_total": round(pan_y, 3), "zoom_total": round(zoom, 3),
        })
    return shots


# ---------- doctor ----------

def cmd_doctor(_args):
    report, ok = {}, True
    for tool in ("ffmpeg", "ffprobe", "node", "npm"):
        path = shutil.which(tool)
        report[tool] = path
        ok = ok and bool(path)
    if report["node"]:
        ver = subprocess.run([report["node"], "-v"], capture_output=True, text=True).stdout.strip()
        report["node_version"] = ver
        if int(ver.lstrip("v").split(".")[0]) < 18:
            ok = False
            report["node_error"] = "Node 18 or newer is required"
    report["ok"] = ok
    return (EXIT_OK if ok else EXIT_MISSING), report


# ---------- analyze ----------

def probe(video):
    out = run([need("ffprobe"), "-v", "error", "-show_entries",
               "stream=codec_type,width,height,avg_frame_rate,nb_frames:format=duration",
               "-of", "json", str(video)]).stdout
    data = json.loads(out)
    v = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    if not v:
        raise Failure(EXIT_INVALID, "no video stream in %s" % video)
    num, den = (v["avg_frame_rate"].split("/") + ["1"])[:2]
    fps = float(num) / float(den or 1)
    return {"width": v["width"], "height": v["height"], "fps": round(fps, 3),
            "duration": round(float(data["format"]["duration"]), 3),
            "has_audio": any(s["codec_type"] == "audio" for s in data["streams"])}


def cmd_analyze(args):
    video = Path(args.video).resolve()
    if not video.is_file():
        raise Failure(EXIT_INVALID, "video not found: %s" % video)
    ffmpeg = need("ffmpeg")
    out = Path(args.out).resolve()
    frames_dir, sheets_dir = out / "frames", out / "sheets"
    for d in (frames_dir, sheets_dir):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
    info = probe(video)
    fps = info["fps"]

    # Pass 1: every frame as a thumbnail, scene score and frame difference per frame (paths relative to cwd=out).
    # No format=gray here: split negotiates one pixel format for all outputs and would turn the frames gray.
    graph = ("[0:v]scale=%d:-2,split=3[a][b][c];"
             "[a]select='gte(scene,0)',metadata=print:key=lavfi.scene_score:file=scene.txt,nullsink;"
             "[b]tblend=all_mode=difference,signalstats,"
             "metadata=print:key=lavfi.signalstats.YAVG:file=diff.txt,nullsink" % args.thumb_width)
    run([ffmpeg, "-v", "error", "-y", "-i", str(video), "-filter_complex", graph,
         "-map", "[c]", "-fps_mode", "passthrough", "-q:v", "4", "frames/f%05d.jpg"], cwd=out)
    scene = parse_metadata_print((out / "scene.txt").read_text(), "lavfi.scene_score")
    diff = parse_metadata_print((out / "diff.txt").read_text(), "lavfi.signalstats.YAVG")
    n_frames = len(list(frames_dir.glob("f*.jpg")))
    motion = [0.0] + [round(diff.get(f, 0.0), 3) for f in range(n_frames - 1)]   # tblend drops frame 0

    # Pass 2: tiny gray frames for global pan and zoom.
    raw = run([ffmpeg, "-v", "error", "-i", str(video), "-vf",
               "scale=%d:%d,format=gray" % (PROFILE_W, PROFILE_H), "-f", "rawvideo", "-"]).stdout
    size = PROFILE_W * PROFILE_H
    gm = global_motion([raw[i:i + size] for i in range(0, len(raw) - size + 1, size)][:n_frames], PROFILE_W, PROFILE_H)
    gm += [(0.0, 0.0, 1.0)] * (n_frames - len(gm))

    # Pass 3: audio level per frame.
    levels = []
    if info["has_audio"]:
        rate = 48000
        per_frame = max(1, int(round(rate / fps)))
        run([ffmpeg, "-v", "error", "-y", "-i", str(video), "-vn", "-af",
             "aresample=%d,asetnsamples=n=%d:p=0,astats=metadata=1:reset=1,"
             "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=audio.txt" % (rate, per_frame),
             "-f", "null", "-"], cwd=out)
        lv = parse_metadata_print((out / "audio.txt").read_text(), "lavfi.astats.Overall.RMS_level")
        levels = [round(max(-90.0, lv.get(f, -90.0)), 2) for f in range(n_frames)]
    for name in ("scene.txt", "diff.txt", "audio.txt"):
        (out / name).unlink(missing_ok=True)

    if args.cuts:
        cuts = sorted(int(round(float(c) * fps)) for c in args.cuts.split(",") if c.strip())
    else:
        cuts = detect_cuts(scene, n_frames, args.cut_floor, args.cut_ratio, args.min_shot_frames)
    shots = build_shots(cuts, n_frames, fps, motion, gm, args.hold_threshold)

    # Contact sheets: every frame of every shot, SHEET_COLS x SHEET_ROWS per sheet, row-major,
    # each tile stamped with its frame index when a font is available (copied next to the frames:
    # a relative path avoids escaping a Windows drive colon inside the filter).
    font = next((f for f in FONT_CANDIDATES if Path(f).is_file()), None)
    if font:
        shutil.copy2(font, out / ("label" + Path(font).suffix))
    per_sheet = SHEET_COLS * SHEET_ROWS
    for shot in shots:
        shot["sheets"] = []
        for p, a in enumerate(range(shot["start_frame"], shot["end_frame"], per_sheet), 1):
            count = min(per_sheet, shot["end_frame"] - a)
            name = "s%02d_p%02d.jpg" % (shot["index"], p)
            label = (",drawtext=fontfile=label%s:text='%%{eif\\:n+%d\\:d}':x=6:y=6:fontsize=26:"
                     "fontcolor=red:box=1:boxcolor=white@0.7" % (Path(font).suffix, a)) if font else ""
            run([ffmpeg, "-v", "error", "-y", "-start_number", str(a + 1), "-i", "frames/f%05d.jpg",
                 "-frames:v", str(count), "-vf",
                 "scale=%d:-2%s,tile=%dx%d:padding=4:color=white" % (THUMB_W, label, SHEET_COLS, SHEET_ROWS),
                 "-frames:v", "1", "sheets/" + name], cwd=out)
            shot["sheets"].append({"file": "sheets/" + name, "first_frame": a, "last_frame": a + count - 1})
    if font:
        (out / ("label" + Path(font).suffix)).unlink(missing_ok=True)

    analysis = {
        "source": video.name, **info, "frames": n_frames,
        "frames_dir": "frames", "frame_file": "frames/f%05d.jpg (1-based: frame index + 1)",
        "sheet_layout": {"cols": SHEET_COLS, "rows": SHEET_ROWS, "order": "row-major"},
        "cuts": [round(c / fps, 3) for c in cuts], "cut_frames": cuts,
        "shots": shots,
        "per_frame": {
            "motion": motion,
            "scene_score": [round(scene.get(f, 0.0), 3) for f in range(n_frames)],
            "pan_x": [round(g[0], 4) for g in gm], "pan_y": [round(g[1], 4) for g in gm],
            "zoom": [round(g[2], 3) for g in gm],
            "audio_rms_db": levels,
        },
        "audio_onsets": [round(f / fps, 3) for f in audio_onsets(levels, fps)] if levels else [],
        "blur_plan": blur_plan(motion),
    }
    (out / "analysis.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "analysis.md").write_text(render_markdown(analysis), encoding="utf-8")
    return EXIT_OK, {"analysis": str(out / "analysis.json"), "report": str(out / "analysis.md"),
                     "frames": n_frames, "shots": len(shots), "sheets": sum(len(s["sheets"]) for s in shots)}


def render_markdown(a):
    lines = ["# Analysis of %s" % a["source"], "",
             "%dx%d, %s fps, %.2f s, %d frames, %d shots, audio: %s." % (
                 a["width"], a["height"], a["fps"], a["duration"], a["frames"], len(a["shots"]),
                 "yes" if a["has_audio"] else "no"), "",
             "Every frame is in `frames/`. Each sheet shows %d frames row-major, %d per row." % (
                 a["sheet_layout"]["cols"] * a["sheet_layout"]["rows"], a["sheet_layout"]["cols"]), "",
             "Fill the **What happens** column by reading every sheet of the shot, frame by frame: what enters, "
             "how it moves, where the motion peaks, how the shot hands over to the next one.", "",
             "| # | Frames | Time (s) | Dur | Easing | Motion mean | Peak frame | Pan x/y | Zoom | Sheets | What happens |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in a["shots"]:
        lines.append("| %d | %d-%d | %.2f-%.2f | %.2f | %s | %.2f | %d | %+.2f / %+.2f | %.2f | %s | |" % (
            s["index"], s["start_frame"], s["end_frame"] - 1, s["start"], s["end"], s["duration"], s["easing"],
            s["motion_mean"], s["motion_peak_frame"], s["pan_x_total"], s["pan_y_total"], s["zoom_total"],
            ", ".join(Path(x["file"]).name for x in s["sheets"])))
    if a["audio_onsets"]:
        lines += ["", "Audio onsets (s): " + ", ".join("%.2f" % t for t in a["audio_onsets"])]
    lines += ["", "Pan is the summed frame-to-frame shift as a fraction of the frame size; zoom is the product "
              "of frame-to-frame scale factors (above 1 = pushing in). Both are approximate."]
    return "\n".join(lines) + "\n"


# ---------- scaffold ----------

def fill(text, values):
    for k, v in values.items():
        text = text.replace("{{%s}}" % k, str(v))
    return text


def cmd_scaffold(args):
    analysis = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    dest = Path(args.dir).resolve()
    if dest.exists() and any(dest.iterdir()) and not args.force:
        raise Failure(EXIT_INVALID, "%s is not empty (use --force to write into it)" % dest)
    fps = int(round(args.fps or analysis["fps"]))
    duration = round(args.duration or analysis["duration"], 3)
    shots = [{"start": s["start"], "end": s["end"], "easing": s["easing"]} for s in analysis["shots"]]
    shots[-1]["end"] = duration
    audio = ""
    if args.music:
        music = Path(args.music)
        (dest / "assets").mkdir(parents=True, exist_ok=True)
        shutil.copy2(music, dest / "assets" / ("music" + music.suffix))
        audio = ('  <audio id="music" src="assets/music%s" data-start="0" data-duration="%s" data-volume="1" '
                 'data-track-index="1"></audio>\n' % (music.suffix, duration))
    values = {"WIDTH": args.width, "HEIGHT": args.height, "FPS": fps, "DURATION": duration,
              "ZOOM": round(args.width / 1920, 4), "TITLE": args.title, "LANG": args.lang, "AUDIO": audio,
              "CUTS": json.dumps(analysis["cuts"]), "SHOTS": json.dumps(shots)}
    for src in TEMPLATES.rglob("*"):
        if src.is_file():
            target = dest / src.relative_to(TEMPLATES)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(fill(src.read_text(encoding="utf-8"), values), encoding="utf-8")
    plan = analysis["blur_plan"][:int(round(duration * fps))]
    (dest / "js" / "plan.js").write_text(
        "// Per frame: 1 = still (drawn sharp), 3 = slow, 5 = fast. From the reference analysis; edit freely.\n"
        "window.BLUR_PLAN = %s;\n" % json.dumps(plan), encoding="utf-8")
    (dest / "package.json").write_text(json.dumps({
        "name": re.sub(r"[^a-z0-9-]+", "-", dest.name.lower()).strip("-") or "film", "private": True,
        "type": "module",
        "scripts": {"preview": "hyperframes preview", "check": "hyperframes check",
                    "snapshot": "hyperframes snapshot", "render": "node render-blur.mjs"},
        "dependencies": {"gsap": GSAP_VERSION, "hyperframes": HYPERFRAMES_VERSION}}, indent=2) + "\n",
        encoding="utf-8")
    (dest / "meta.json").write_text(json.dumps({"id": dest.name, "name": dest.name}) + "\n", encoding="utf-8")
    installed = False
    if not args.no_install:
        run([need("npm"), "install", "--no-audit", "--no-fund"], cwd=dest)
        shutil.copy2(dest / "node_modules" / "gsap" / "dist" / "gsap.min.js", dest / "js" / "gsap.min.js")
        installed = True
    return EXIT_OK, {"project": str(dest), "shots": len(shots), "fps": fps, "duration": duration,
                     "installed": installed, "edit": str(dest / "js" / "scenes.js")}


# ---------- render ----------

def verify(path):
    out = run([need("ffprobe"), "-v", "error", "-show_entries",
               "stream=codec_type,width,height:format=duration", "-of", "json", str(path)]).stdout
    data = json.loads(out)
    v = next(s for s in data["streams"] if s["codec_type"] == "video")
    return {"width": v["width"], "height": v["height"], "duration": round(float(data["format"]["duration"]), 3),
            "has_audio": any(s["codec_type"] == "audio" for s in data["streams"]),
            "size_mb": round(Path(path).stat().st_size / 2 ** 20, 1)}


def cmd_render(args):
    dest = Path(args.dir).resolve()
    if not (dest / "render-blur.mjs").is_file() or not (dest / "node_modules" / "hyperframes").is_dir():
        raise Failure(EXIT_INVALID, "%s is not a scaffolded project with node_modules (run scaffold)" % dest)
    cmd = [need("node"), "render-blur.mjs", "--samples", str(args.samples)]
    if args.workers:
        cmd += ["--workers", str(args.workers)]
    if args.test:
        cmd += ["--test", str(args.test[0]), str(args.test[1])]
    if args.no_gpu_encode:
        cmd.append("--no-gpu-encode")
    if args.out:
        cmd += ["--out", str(Path(args.out).resolve())]
    started = time.time()
    proc = subprocess.run(cmd, cwd=dest)
    if proc.returncode != 0:
        raise Failure(EXIT_RENDER, "render failed (exit %d); see the log above" % proc.returncode)
    output = Path(args.out).resolve() if args.out else dest / "renders" / ("test.mp4" if args.test else "final.mp4")
    return EXIT_OK, {"output": str(output), "seconds": round(time.time() - started, 1), **verify(output)}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    a = sub.add_parser("analyze")
    a.add_argument("video")
    a.add_argument("--out", required=True)
    a.add_argument("--thumb-width", type=int, default=320)
    a.add_argument("--cut-floor", type=float, default=0.015)
    a.add_argument("--cut-ratio", type=float, default=3.0)
    a.add_argument("--cuts", help="comma-separated cut times in seconds; skips detection")
    a.add_argument("--min-shot-frames", type=int, default=8)
    a.add_argument("--hold-threshold", type=float, default=0.4)
    s = sub.add_parser("scaffold")
    s.add_argument("dir")
    s.add_argument("--analysis", required=True)
    s.add_argument("--width", type=int, default=3840)
    s.add_argument("--height", type=int, default=2160)
    s.add_argument("--fps", type=float)
    s.add_argument("--duration", type=float)
    s.add_argument("--title", default="Film")
    s.add_argument("--lang", default="en")
    s.add_argument("--music")
    s.add_argument("--force", action="store_true")
    s.add_argument("--no-install", action="store_true")
    r = sub.add_parser("render")
    r.add_argument("dir")
    r.add_argument("--samples", type=int, default=16)
    r.add_argument("--workers", type=int)
    r.add_argument("--test", nargs=2, type=float, metavar=("START", "LENGTH"))
    r.add_argument("--no-gpu-encode", action="store_true")
    r.add_argument("--out")
    args = p.parse_args(argv)
    handlers = {"doctor": cmd_doctor, "analyze": cmd_analyze, "scaffold": cmd_scaffold, "render": cmd_render}
    try:
        code, result = handlers[args.cmd](args)
    except Failure as e:
        code, result = e.code, {"error": e.message}
    except Exception as e:  # noqa: BLE001 - report as JSON, the agent repairs the script
        code, result = EXIT_UNEXPECTED, {"error": "%s: %s" % (type(e).__name__, e)}
    print(json.dumps(result, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
