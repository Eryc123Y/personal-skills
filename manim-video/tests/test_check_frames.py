"""Real ffmpeg checks for silent, timed, and embedded frame extraction.

Run with: python -m unittest discover -s manim-video/tests -v
No Manim installation, speech service, or third-party Python package is needed.
"""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires ffmpeg and ffprobe")
class CheckFramesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.script = Path(__file__).resolve().parents[1] / "scripts/check_frames.py"
        cls.video = cls.root / "silent.mp4"
        command = ["ffmpeg", "-v", "error", "-y"]
        for color in ["red", "green", "blue"]:
            command += ["-f", "lavfi", "-i", f"color=c={color}:s=128x72:r=10:d=1"]
        command += ["-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]",
                    "-map", "[v]", "-c:v", "mpeg4", "-q:v", "2", str(cls.video)]
        subprocess.run(command, check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def setUp(self) -> None:
        self.output = self.root / self.id().split(".")[-1]

    def run_check(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(self.script), str(self.video),
                               *arguments, "-o", str(self.output), "--width", "128"],
                              capture_output=True, text=True, timeout=30)

    def timeline(self, data: dict) -> str:
        target = self.root / f"{self.output.name}.json"
        target.write_text(json.dumps(data))
        return str(target)

    def assert_color(self, image: Path, dominant: int) -> None:
        pixels = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(image),
                                          "-vf", "scale=1:1", "-frames:v", "1",
                                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        self.assertEqual(len(pixels), 3)
        self.assertGreater(pixels[dominant], 90)
        for index in range(3):
            if index != dominant:
                self.assertLess(pixels[index], 30)

    def test_silent_timestamps_extract_correct_visual_states(self) -> None:
        result = self.run_check("--at", "0.2", "1.2", "2.2")
        self.assertEqual(result.returncode, 0, result.stderr)
        frames = sorted(self.output.glob("at_*.png"))
        self.assertEqual(len(frames), 3)
        for color, frame in enumerate(frames):
            self.assert_color(frame, color)
        self.assertTrue((self.output / "contact.png").is_file())
        self.assertIn("audio stream: no", result.stdout)
        self.assertNotIn("vs timings", result.stdout)

    def test_single_timestamp_produces_contact_sheet(self) -> None:
        result = self.run_check("--at", "1.2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_color(self.output / "contact.png", 1)

    def test_existing_timeline_invocation_retains_boundaries_and_duration(self) -> None:
        timing = self.timeline({"duration": 3, "segments": [{"id": "intro", "start": 0, "end": 1}]})
        result = self.run_check(timing)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_color(self.output / "intro_in.png", 0)
        self.assert_color(self.output / "intro_out.png", 0)
        self.assertIn("vs timings 3.00s", result.stdout)

    def test_embedded_clip_applies_offset_once(self) -> None:
        timing = self.timeline({"duration": 1, "segments": [{"id": "clip", "start": 0, "end": 1}]})
        result = self.run_check(timing, "--offset", "1", "--at", "1.2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_color(self.output / "clip_in.png", 1)
        self.assert_color(self.output / "clip_out.png", 1)
        self.assert_color(self.output / "at_0001.20.png", 2)
        self.assertNotIn("vs timings", result.stdout)

    def test_empty_segments_with_explicit_duration_and_timestamp(self) -> None:
        timing = self.timeline({"duration": 3, "segments": []})
        result = self.run_check(timing, "--at", "0.2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("vs timings 3.00s", result.stdout)

    def test_missing_selection_and_invalid_timestamps_fail(self) -> None:
        for arguments in [(), ("--at", "-1"), ("--at", "nan"), ("--at", "inf")]:
            with self.subTest(arguments=arguments):
                result = self.run_check(*arguments)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertFalse(self.output.exists())

    def test_out_of_range_selection_does_not_leave_stale_contact_sheet(self) -> None:
        good = self.run_check("--at", "0.2")
        self.assertEqual(good.returncode, 0, good.stderr)
        bad = self.run_check("--at", "9")
        self.assertEqual(bad.returncode, 2, bad.stderr)
        self.assertFalse((self.output / "contact.png").exists())

    def test_qc_flags_missing_audio_unless_allow_silent(self) -> None:
        strict = self.run_check("--qc", "--qc-strict")
        self.assertEqual(strict.returncode, 1)
        data = json.loads((self.output / "qc.json").read_text(encoding="utf-8"))
        self.assertFalse(data["ok"])
        self.assertTrue(any("missing_audio_stream" in e for e in data["errors"]))

        allowed = self.run_check("--qc", "--qc-strict", "--allow-silent", "--first-frame-min-std", "0")
        self.assertEqual(allowed.returncode, 0, allowed.stdout + allowed.stderr)
        data_ok = json.loads((self.output / "qc.json").read_text(encoding="utf-8"))
        self.assertTrue(data_ok["ok"])
        self.assertEqual(data_ok["black_gaps"], [])

    def test_qc_passes_clean_narrated_clip_and_catches_black_opening_and_gap(self) -> None:
        good_clip = self.root / "narrated_good.mp4"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-f", "lavfi", "-i", "color=c=0x0B0F17:s=128x72:r=10:d=2",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                "-vf", "drawbox=x=20:y=20:w=88:h=32:color=white:t=fill",
                "-af", "volume=-14dB",
                "-c:v", "mpeg4", "-q:v", "2", "-c:a", "aac", "-b:a", "128k",
                str(good_clip),
            ],
            check=True,
            capture_output=True,
        )
        res_good = subprocess.run(
            [sys.executable, str(self.script), str(good_clip), "-o", str(self.output / "good"), "--qc", "--qc-strict"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(res_good.returncode, 0, res_good.stdout + res_good.stderr)
        good_qc = json.loads((self.output / "good/qc.json").read_text(encoding="utf-8"))
        self.assertTrue(good_qc["ok"])
        self.assertIsNotNone(good_qc["loudness"]["integrated_lufs"])
        self.assertLessEqual(good_qc["loudness"]["true_peak_dbtp"], -1.0)

        bad_clip = self.root / "black_gap.mp4"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-f", "lavfi", "-i", "color=c=black:s=128x72:r=10:d=1",
                "-f", "lavfi", "-i", "color=c=red:s=128x72:r=10:d=1",
                "-f", "lavfi", "-i", "color=c=black:s=128x72:r=10:d=1",
                "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]",
                "-map", "[v]", "-c:v", "mpeg4", "-q:v", "2",
                str(bad_clip),
            ],
            check=True,
            capture_output=True,
        )
        res_bad = subprocess.run(
            [
                sys.executable, str(self.script), str(bad_clip),
                "-o", str(self.output / "bad"), "--qc", "--qc-strict", "--allow-silent",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(res_bad.returncode, 1)
        bad_qc = json.loads((self.output / "bad/qc.json").read_text(encoding="utf-8"))
        self.assertTrue(any("black_first_frame" in e for e in bad_qc["errors"]))
        self.assertGreaterEqual(len(bad_qc["black_gaps"]), 2)

    def test_qc_handles_fade_in_opening_vs_stuck_blank_and_strict_opening(self) -> None:
        fade_clip = self.root / "fade_opening.mp4"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-f", "lavfi", "-i", "color=c=0x181C24:s=128x72:r=10:d=1",
                "-f", "lavfi", "-i", "color=c=0x181C24:s=128x72:r=10:d=2",
                "-filter_complex", "[1:v]drawbox=x=20:y=20:w=88:h=32:color=white:t=fill[v1];[0:v][v1]concat=n=2:v=1:a=0[v]",
                "-map", "[v]", "-c:v", "mpeg4", "-q:v", "2",
                str(fade_clip),
            ],
            check=True,
            capture_output=True,
        )
        res_default = subprocess.run(
            [sys.executable, str(self.script), str(fade_clip), "-o", str(self.output / "fade_default"),
             "--qc", "--qc-strict", "--allow-silent"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(res_default.returncode, 0, res_default.stdout + res_default.stderr)
        fade_qc = json.loads((self.output / "fade_default/qc.json").read_text(encoding="utf-8"))
        self.assertTrue(fade_qc["ok"])
        self.assertTrue(any("blank_first_frame" in w for w in fade_qc["warnings"]))

        res_strict = subprocess.run(
            [sys.executable, str(self.script), str(fade_clip), "-o", str(self.output / "fade_strict"),
             "--qc", "--qc-strict", "--allow-silent", "--strict-opening"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(res_strict.returncode, 1)
        strict_qc = json.loads((self.output / "fade_strict/qc.json").read_text(encoding="utf-8"))
        self.assertTrue(any("blank_first_frame" in e for e in strict_qc["errors"]))

        stuck_clip = self.root / "stuck_blank.mp4"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-f", "lavfi", "-i", "color=c=0x181C24:s=128x72:r=10:d=3",
                "-c:v", "mpeg4", "-q:v", "2",
                str(stuck_clip),
            ],
            check=True,
            capture_output=True,
        )
        res_stuck = subprocess.run(
            [sys.executable, str(self.script), str(stuck_clip), "-o", str(self.output / "stuck"),
             "--qc", "--qc-strict", "--allow-silent"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(res_stuck.returncode, 1)
        stuck_qc = json.loads((self.output / "stuck/qc.json").read_text(encoding="utf-8"))
        self.assertTrue(any("blank_opening" in e for e in stuck_qc["errors"]))

    def test_srt_audit_catches_overlap_and_em_dash_and_passes_clean_cues(self) -> None:
        clean_srt = self.root / "clean.srt"
        clean_srt.write_text(
            "1\n00:00:00,100 --> 00:00:01,200\nFirst clean subtitle line.\n\n"
            "2\n00:00:01,300 --> 00:00:02,600\nSecond clean subtitle line.\n",
            encoding="utf-8",
        )
        ok_res = self.run_check("--qc", "--qc-strict", "--allow-silent", "--first-frame-min-std", "0", "--srt", str(clean_srt))
        self.assertEqual(ok_res.returncode, 0, ok_res.stdout + ok_res.stderr)
        ok_qc = json.loads((self.output / "qc.json").read_text(encoding="utf-8"))
        self.assertTrue(ok_qc["srt_qc"]["ok"])
        self.assertEqual(ok_qc["srt_qc"]["cue_count"], 2)

        bad_srt = self.root / "bad.srt"
        bad_srt.write_text(
            "1\n00:00:00,200 --> 00:00:01,800\nBad cue \u2014 with forbidden dash.\n\n"
            "2\n00:00:01,500 --> 00:00:02,500\nOverlapping second cue.\n",
            encoding="utf-8",
        )
        bad_res = subprocess.run(
            [
                sys.executable, str(self.script), str(self.video),
                "-o", str(self.output / "bad_srt"), "--qc", "--qc-strict",
                "--allow-silent", "--first-frame-min-std", "0", "--srt", str(bad_srt),
            ],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(bad_res.returncode, 1)
        bad_qc = json.loads((self.output / "bad_srt/qc.json").read_text(encoding="utf-8"))
        self.assertTrue(any("srt_overlap" in e for e in bad_qc["errors"]))
        self.assertTrue(any("srt_em_dash_forbidden" in e for e in bad_qc["errors"]))


if __name__ == "__main__":
    unittest.main()
