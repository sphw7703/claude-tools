import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "remake.py"
sys.path.insert(0, str(SCRIPT.parent))
import remake as rm  # noqa: E402


class Parsing(unittest.TestCase):
    def test_metadata_print(self):
        text = ("frame:0    pts:0       pts_time:0\nlavfi.scene_score=0.000000\n"
                "frame:1    pts:512     pts_time:0.0333\nlavfi.scene_score=0.250000\n"
                "frame:2    pts:1024    pts_time:0.0667\nlavfi.astats.Overall.RMS_level=-inf\n")
        self.assertEqual(rm.parse_metadata_print(text, "lavfi.scene_score"), {0: 0.0, 1: 0.25})
        self.assertEqual(rm.parse_metadata_print(text, "lavfi.astats.Overall.RMS_level"), {2: float("-inf")})

    def test_cuts_are_local_peaks_not_busy_motion(self):
        scores = {f: 0.002 for f in range(60)}
        scores[20] = 0.03                                 # small but isolated: a real cut on a plain background
        for f in range(40, 50):
            scores[f] = 0.05 + 0.001 * (f % 3)            # fast motion inside a shot: high but not isolated
        self.assertEqual(rm.detect_cuts(scores, 60, floor=0.015, ratio=3.0, min_len=8), [20])

    def test_cuts_respect_min_length(self):
        scores = {f: 0.0 for f in range(40)}
        scores[10] = scores[13] = 0.2
        self.assertEqual(rm.detect_cuts(scores, 40, floor=0.015, ratio=3.0, min_len=8), [10])

    def test_easing(self):
        self.assertEqual(rm.classify_easing([0.1] * 10, 0.4), "hold")
        self.assertEqual(rm.classify_easing([9, 6, 4, 2, 1, 1, 0.5, 0.5, 0.2, 0.1], 0.4), "ease-out")
        self.assertEqual(rm.classify_easing(list(reversed([9, 6, 4, 2, 1, 1, 0.5, 0.5, 0.2, 0.1])), 0.4), "ease-in")
        self.assertEqual(rm.classify_easing([2] * 10, 0.4), "linear")
        self.assertEqual(rm.classify_easing([0.5, 1, 3, 8, 9, 8, 3, 1, 0.5, 0.5], 0.4), "ease-in-out")

    def test_blur_plan(self):
        self.assertEqual(rm.blur_plan([0.0, 1.0, 5.0]), "135")

    def test_profile_shift_and_zoom(self):
        a = [float((i * 7) % 23) for i in range(80)]
        b = [a[i - 3] if i >= 3 else a[0] for i in range(80)]
        self.assertEqual(rm.profile_shift(a, b, 10), 3)
        c, n = 39.5, 80
        zoomed = []
        for i in range(n):
            j = c + (i - c) / 1.05
            lo = int(j)
            zoomed.append(a[lo] + (a[min(lo + 1, n - 1)] - a[lo]) * (j - lo))
        self.assertAlmostEqual(rm.profile_zoom(a, zoomed, [1 + k / 100 for k in range(-8, 9)]), 1.05)

    def test_onsets(self):
        levels = [-60.0] * 10 + [-20.0] + [-22.0] * 5 + [-60.0] * 5 + [-10.0]
        self.assertEqual(rm.audio_onsets(levels, 30), [10, 21])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
class EndToEnd(unittest.TestCase):
    def test_analyze_and_scaffold(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            video = tmp / "ref.mp4"
            # three 1 s shots on different backgrounds, a moving box in the middle one, a tone throughout
            graph = ("color=c=white:s=320x180:r=30:d=1[a];color=c=gray:s=320x180:r=30:d=1[b0];"
                     "color=c=black:s=40x40:r=30:d=1[box];[b0][box]overlay=x='t*250':y=70[b];"
                     "color=c=navy:s=320x180:r=30:d=1[c];[a][b][c]concat=n=3:v=1:a=0[v]")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-filter_complex", graph,
                            "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-map", "[v]", "-map", "0:a",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest", str(video)], check=True)
            out = tmp / "analysis"
            self.assertEqual(rm.main(["analyze", str(video), "--out", str(out)]), 0)
            a = json.loads((out / "analysis.json").read_text(encoding="utf-8"))
            self.assertEqual(a["frames"], 90)
            self.assertEqual(len(list((out / "frames").glob("*.jpg"))), 90)
            self.assertEqual(a["cut_frames"], [30, 60])
            self.assertEqual([s["frames"] for s in a["shots"]], [30, 30, 30])
            self.assertEqual(a["shots"][0]["easing"], "hold")
            self.assertGreater(a["shots"][1]["motion_mean"], 0.1)
            self.assertEqual(len(a["per_frame"]["motion"]), 90)
            self.assertEqual(len(a["blur_plan"]), 90)
            self.assertTrue(all((out / s["file"]).is_file() for sh in a["shots"] for s in sh["sheets"]))

            project = tmp / "film"
            self.assertEqual(rm.main(["scaffold", str(project), "--analysis", str(out / "analysis.json"),
                                      "--width", "1280", "--height", "720", "--no-install"]), 0)
            html = (project / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-width="1280"', html)
            self.assertNotIn("{{", html + (project / "js" / "scenes.js").read_text(encoding="utf-8"))
            self.assertIn("[1.0, 2.0]", (project / "js" / "scenes.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
