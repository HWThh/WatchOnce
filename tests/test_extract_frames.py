"""Automated tests for WatchOnce extraction script and skill package integrity."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EXTRACT_SCRIPT = REPO_ROOT / "scripts" / "extract_frames.py"


def find_ffmpeg() -> str | None:
    found = shutil.which("ffmpeg")
    if found:
        return found
    for prefix in ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"):
        candidate = Path(prefix) / "ffmpeg"
        if candidate.is_file():
            return str(candidate)
    return None


FFMPEG = find_ffmpeg()


def run_ffmpeg(args: list[str]) -> None:
    assert FFMPEG is not None, "ffmpeg is required for synthetic video tests"
    proc = subprocess.run([FFMPEG, "-v", "error", "-y", *args], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {proc.stderr.strip()}")


def run_extractor(video: Path, out_dir: Path, extra_args: list[str] | None = None) -> tuple[subprocess.CompletedProcess[str], dict]:
    cmd = [sys.executable, str(EXTRACT_SCRIPT), str(video), "--out", str(out_dir)]
    if extra_args:
        cmd.extend(extra_args)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    manifest: dict = {}
    manifest_path = out_dir / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return proc, manifest


class TestSkillPackageIntegrity(unittest.TestCase):
    def test_skill_package_integrity(self) -> None:
        skill_md = REPO_ROOT / "SKILL.md"
        self.assertTrue(skill_md.is_file(), "SKILL.md must exist at repo root (Scheme B)")

        text = skill_md.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"), "SKILL.md must start with YAML frontmatter")
        parts = text.split("---", 2)
        self.assertGreaterEqual(len(parts), 3, "SKILL.md frontmatter must be closed with ---")
        frontmatter = parts[1]

        name_match = re.search(r"^name:\s*(\S+)\s*$", frontmatter, re.MULTILINE)
        self.assertIsNotNone(name_match, "SKILL.md frontmatter missing 'name'")
        self.assertEqual(name_match.group(1), "watch-once")

        self.assertRegex(
            frontmatter,
            r"(?m)^description:\s*\S",
            "SKILL.md frontmatter missing 'description'",
        )

        # Verify all relative ./ paths referenced in SKILL.md exist on disk.
        rel_paths = set(re.findall(r"\./[A-Za-z0-9_./-]+\.(?:py|md)", text))
        self.assertGreaterEqual(len(rel_paths), 4, "Expected SKILL.md to link script/refs/template")
        for rel in sorted(rel_paths):
            target = (REPO_ROOT / rel).resolve()
            self.assertTrue(target.is_file(), f"Broken relative reference in SKILL.md: {rel}")

        template_md = REPO_ROOT / "templates" / "skill_template.md"
        example_md = REPO_ROOT / "examples" / "web-article-to-markdown" / "SKILL.md"
        self.assertTrue(template_md.is_file() and template_md.stat().st_size > 100)
        self.assertTrue(example_md.is_file() and example_md.stat().st_size > 100)

    def test_missing_video_returns_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist.mp4"
            out_dir = Path(tmp) / "out"
            proc, _ = run_extractor(missing, out_dir)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("not found", proc.stderr.lower())


@unittest.skipUnless(FFMPEG is not None, "ffmpeg is not installed")
class TestExtractFrames(unittest.TestCase):
    def test_static_dedup_and_global_scene_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            video = tmp_path / "scene_change.mp4"
            out_dir = tmp_path / "out"

            # 8s video: blue 0-4s, green 4-8s (at 320x180, 10fps).
            run_ffmpeg([
                "-f", "lavfi", "-i", "color=c=blue:s=320x180:d=4:r=10",
                "-f", "lavfi", "-i", "color=c=green:s=320x180:d=4:r=10",
                "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
                "-map", "[v]",
                "-pix_fmt", "yuv420p",
                str(video),
            ])

            proc, manifest = run_extractor(video, out_dir, ["--scan-fps", "2.0"])
            self.assertEqual(proc.returncode, 0, f"stderr: {proc.stderr}")

            frames = manifest["frames"]
            # Static segments should be heavily deduplicated (far fewer than 16 scanned frames).
            self.assertLessEqual(len(frames), 5, f"Too many frames extracted: {frames}")
            self.assertGreaterEqual(len(frames), 2)

            global_events = [f for f in frames if f["reason"] == "global_change"]
            self.assertTrue(global_events, f"Expected a global_change frame, got: {frames}")
            self.assertTrue(
                any(3.5 <= f["timestamp_sec"] <= 6.0 for f in global_events),
                f"Expected transition near t=4.0s, got: {global_events}",
            )

            contact_sheet = out_dir / "contact_sheet.jpg"
            self.assertTrue(contact_sheet.is_file() and contact_sheet.stat().st_size > 0)
            for frame in frames:
                self.assertTrue(Path(frame["path"]).is_file())

    def test_local_small_ui_change_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            video = tmp_path / "local_ui.mp4"
            out_dir = tmp_path / "out"

            # 8s dark static canvas with a small white box (~3.1% area) in the top-right quadrant from t>=4.0s.
            # Box at x=250, y=10, w=60, h=30 on 320x180 => (1800 / 57600) = 3.125% area.
            run_ffmpeg([
                "-f", "lavfi", "-i", "color=c=0x111111:s=320x180:d=8:r=10",
                "-vf", "drawbox=x=250:y=10:w=60:h=30:color=white:t=fill:enable='gte(t,4)'",
                "-pix_fmt", "yuv420p",
                str(video),
            ])

            proc, manifest = run_extractor(video, out_dir, ["--scan-fps", "2.0"])
            self.assertEqual(proc.returncode, 0, f"stderr: {proc.stderr}")

            frames = manifest["frames"]
            ui_events = [
                f for f in frames
                if f["reason"] in ("local_ui_change", "global_change")
                and 3.5 <= f["timestamp_sec"] <= 6.0
            ]
            self.assertTrue(ui_events, f"Expected local UI change near t=4.0s, got: {frames}")

            bbox = ui_events[0]["change_bbox"]
            center_x = bbox[0] + bbox[2] / 2.0
            center_y = bbox[1] + bbox[3] / 2.0
            self.assertGreaterEqual(center_x, 0.5, f"Expected bbox in right half, got {bbox}")
            self.assertLessEqual(center_y, 0.5, f"Expected bbox in top half, got {bbox}")

    def test_max_frames_budget_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            video = tmp_path / "rapid_changes.mp4"
            out_dir = tmp_path / "out"

            # 10s video alternating strongly distinct colors every 0.5s (20 transitions).
            colors = ["red", "white", "blue", "yellow", "black", "cyan", "magenta", "green"]
            inputs: list[str] = []
            concat_refs: list[str] = []
            for i in range(12):
                c = colors[i % len(colors)]
                inputs.extend(["-f", "lavfi", "-i", f"color=c={c}:s=320x180:d=1:r=10"])
                concat_refs.append(f"[{i}:v]")
            run_ffmpeg([
                *inputs,
                "-filter_complex", f"{''.join(concat_refs)}concat=n=12:v=1:a=0[v]",
                "-map", "[v]",
                "-pix_fmt", "yuv420p",
                str(video),
            ])

            proc, manifest = run_extractor(
                video, out_dir, ["--scan-fps", "2.0", "--max-frames", "6", "--max-settle-wait", "0.6"]
            )
            self.assertEqual(proc.returncode, 0, f"stderr: {proc.stderr}")

            frames = manifest["frames"]
            self.assertLessEqual(len(frames), 6, f"Budget exceeded: {len(frames)} frames")
            self.assertGreaterEqual(len(frames), 2)
            self.assertEqual(frames[0]["reason"], "start")
            self.assertGreater(frames[-1]["timestamp_sec"], frames[0]["timestamp_sec"])

    def test_mov_format_and_audio_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            video = tmp_path / "demo.mov"
            out_dir = tmp_path / "out"

            run_ffmpeg([
                "-f", "lavfi", "-i", "color=c=navy:s=320x180:d=4:r=10",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-shortest",
                str(video),
            ])

            proc, manifest = run_extractor(video, out_dir, ["--scan-fps", "2.0"])
            self.assertEqual(proc.returncode, 0, f"stderr: {proc.stderr}")

            self.assertTrue(manifest["video_metadata"]["has_audio"])
            self.assertTrue(manifest["audio"]["extracted"])
            audio_path = Path(manifest["audio"]["audio_path"])
            self.assertTrue(audio_path.is_file() and audio_path.stat().st_size > 0)


if __name__ == "__main__":
    unittest.main()
