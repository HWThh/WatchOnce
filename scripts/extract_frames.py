#!/usr/bin/env python3
"""UI-aware keyframe, contact sheet, and audio extractor for WatchOnce.

Uses ONLY the Python 3 standard library plus system ``ffmpeg`` / ``ffprobe``.
No ``pip install`` dependencies required.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
SCAN_WIDTH = 80
SCAN_HEIGHT = 45
FRAME_BYTES = SCAN_WIDTH * SCAN_HEIGHT
GRID_COLS = 8
GRID_ROWS = 6


def find_binary(name: str) -> str | None:
    """Locate a CLI binary on PATH or common Homebrew / POSIX install dirs."""
    found = shutil.which(name)
    if found:
        return found
    for prefix in ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"):
        candidate = Path(prefix) / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def require_ffmpeg_tools() -> tuple[str, str]:
    """Return paths to (ffmpeg, ffprobe) or exit with install guidance."""
    ffmpeg = find_binary("ffmpeg")
    ffprobe = find_binary("ffprobe")
    if ffmpeg and ffprobe:
        return ffmpeg, ffprobe

    missing = []
    if not ffmpeg:
        missing.append("ffmpeg")
    if not ffprobe:
        missing.append("ffprobe")

    sys.stderr.write(
        f"Error: missing required tool(s): {', '.join(missing)}\n"
        "Install ffmpeg (which includes ffprobe) for your platform:\n"
        "  macOS:   brew install ffmpeg\n"
        "  Ubuntu:  sudo apt update && sudo apt install -y ffmpeg\n"
        "  Windows: winget install Gyan.FFmpeg\n"
    )
    sys.exit(2)


def parse_rational(value: str | None) -> float:
    """Safely parse an ffprobe rational string like '30000/1001' into a float."""
    if not value:
        return 0.0
    text = str(value).strip()
    if "/" in text:
        parts = text.split("/", 1)
        try:
            num = float(parts[0])
            den = float(parts[1])
            return num / den if den != 0.0 else 0.0
        except ValueError:
            return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def format_timestamp(seconds: float) -> str:
    """Format seconds as MMmSSs (e.g. 01m23s) for filenames and labels."""
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}h{minutes:02d}m{secs:02d}s"
    return f"{minutes:02d}m{secs:02d}s"


def format_clock(seconds: float) -> str:
    """Format seconds as MM:SS.s (or HH:MM:SS.s) for human-readable reports."""
    secs = max(0.0, seconds)
    total_int = int(secs)
    frac = secs - total_int
    hours, rem = divmod(total_int, 3600)
    minutes, whole_secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{whole_secs:02d}.{int(frac * 10)}"
    return f"{minutes:02d}:{whole_secs:02d}.{int(frac * 10)}"


def probe_video(ffprobe: str, video_path: Path) -> dict[str, Any]:
    """Extract container and stream metadata via ffprobe."""
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(video_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"ffprobe failed for '{video_path}': {proc.stderr.strip() or 'unknown error'}"
        )

    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams") or []
    fmt = data.get("format") or {}

    video_stream = next(
        (s for s in streams if s.get("codec_type") == "video"),
        None,
    )
    if video_stream is None:
        raise RuntimeError(f"No video stream found in '{video_path}'.")

    audio_stream = next(
        (s for s in streams if s.get("codec_type") == "audio"),
        None,
    )

    duration = 0.0
    for candidate in (fmt.get("duration"), video_stream.get("duration")):
        if candidate is not None:
            try:
                parsed = float(candidate)
                if parsed > 0:
                    duration = parsed
                    break
            except ValueError:
                pass

    fps = parse_rational(video_stream.get("avg_frame_rate"))
    if fps <= 0.0:
        fps = parse_rational(video_stream.get("r_frame_rate"))

    return {
        "duration_sec": round(duration, 3),
        "width": int(video_stream.get("width") or 0),
        "height": int(video_stream.get("height") or 0),
        "fps": round(fps, 3),
        "video_codec": video_stream.get("codec_name") or "unknown",
        "has_audio": audio_stream is not None,
        "audio_codec": (audio_stream or {}).get("codec_name"),
    }


def choose_scan_fps(duration_sec: float, requested_fps: float) -> float:
    """Pick an adaptive scan rate when --scan-fps is 0 (auto)."""
    if requested_fps > 0.0:
        return requested_fps
    if duration_sec <= 180.0:
        return 2.0
    if duration_sec <= 600.0:
        return 1.0
    return 0.5


def build_tile_bounds() -> list[tuple[int, int, int, int, int, int]]:
    """Precompute pixel bounds (col, row, x0, x1, y0, y1) for an 8x6 grid."""
    tiles: list[tuple[int, int, int, int, int, int]] = []
    for row in range(GRID_ROWS):
        y0 = (row * SCAN_HEIGHT) // GRID_ROWS
        y1 = ((row + 1) * SCAN_HEIGHT) // GRID_ROWS
        for col in range(GRID_COLS):
            x0 = (col * SCAN_WIDTH) // GRID_COLS
            x1 = ((col + 1) * SCAN_WIDTH) // GRID_COLS
            tiles.append((col, row, x0, x1, y0, y1))
    return tiles


TILES = build_tile_bounds()


def compute_frame_diff(
    prev_frame: bytes,
    curr_frame: bytes,
    local_threshold: float,
    global_threshold: float,
) -> tuple[float, float, list[float]]:
    """Compute normalized global MAD, max tile MAD, and change bounding box."""
    total_abs = 0
    for a, b in zip(prev_frame, curr_frame):
        diff = a - b
        total_abs += diff if diff >= 0 else -diff
    global_diff = total_abs / (FRAME_BYTES * 255.0)

    max_tile_diff = 0.0
    active_cols: list[int] = []
    active_rows: list[int] = []

    for col, row, x0, x1, y0, y1 in TILES:
        tile_abs = 0
        count = 0
        for y in range(y0, y1):
            base = y * SCAN_WIDTH
            for x in range(x0, x1):
                diff = prev_frame[base + x] - curr_frame[base + x]
                tile_abs += diff if diff >= 0 else -diff
                count += 1
        tile_mad = tile_abs / (count * 255.0) if count else 0.0
        if tile_mad > max_tile_diff:
            max_tile_diff = tile_mad
        if tile_mad >= local_threshold:
            active_cols.append(col)
            active_rows.append(row)

    if active_cols and active_rows:
        c0, c1 = min(active_cols), max(active_cols) + 1
        r0, r1 = min(active_rows), max(active_rows) + 1
        # Wide coverage with high global diff indicates a full-screen change.
        if global_diff >= global_threshold and len(active_cols) >= (GRID_COLS * GRID_ROWS) // 2:
            bbox = [0.0, 0.0, 1.0, 1.0]
        else:
            x = round(c0 / GRID_COLS, 3)
            y = round(r0 / GRID_ROWS, 3)
            w = round((c1 - c0) / GRID_COLS, 3)
            h = round((r1 - r0) / GRID_ROWS, 3)
            bbox = [x, y, w, h]
    elif global_diff >= global_threshold:
        bbox = [0.0, 0.0, 1.0, 1.0]
    else:
        bbox = [0.0, 0.0, 0.0, 0.0]

    return global_diff, max_tile_diff, bbox


def union_bbox(a: list[float], b: list[float]) -> list[float]:
    """Return the union of two normalized [x, y, w, h] bounding boxes."""
    if a[2] <= 0.0 or a[3] <= 0.0:
        return list(b)
    if b[2] <= 0.0 or b[3] <= 0.0:
        return list(a)
    x0 = min(a[0], b[0])
    y0 = min(a[1], b[1])
    x1 = max(a[0] + a[2], b[0] + b[2])
    y1 = max(a[1] + a[3], b[1] + b[3])
    return [round(x0, 3), round(y0, 3), round(x1 - x0, 3), round(y1 - y0, 3)]


def read_exact_frame(stream: Any, size: int) -> bytes | None:
    """Read exactly ``size`` bytes from a binary pipe, or None at clean EOF."""
    chunks: list[bytes] = []
    remaining = size
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            return None
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def scan_video_changes(
    ffmpeg: str,
    video_path: Path,
    duration_sec: float,
    scan_fps: float,
    global_threshold: float,
    local_threshold: float,
    min_interval: float,
    max_interval: float,
    max_settle_wait: float,
) -> tuple[list[dict[str, Any]], int]:
    """Stream downscaled grayscale frames and detect settled UI state transitions."""
    cmd = [
        ffmpeg,
        "-v",
        "error",
        "-i",
        str(video_path),
        "-vf",
        f"fps={scan_fps},scale={SCAN_WIDTH}:{SCAN_HEIGHT}:flags=area,format=gray",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "pipe:1",
    ]

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdout is not None
    assert proc.stderr is not None

    selected: list[dict[str, Any]] = []
    scanned_count = 0

    prev_frame: bytes | None = None
    last_emitted_frame: bytes | None = None
    last_emitted_t = 0.0
    last_emitted_idx = -1

    in_motion = False
    motion_start_t = 0.0
    peak_global = 0.0
    peak_local = 0.0
    motion_bbox = [0.0, 0.0, 0.0, 0.0]
    motion_reason = "local_ui_change"

    last_frame: bytes | None = None
    last_t = 0.0
    last_idx = -1

    def emit(
        idx: int,
        t_sec: float,
        frame_bytes: bytes,
        reason: str,
        g_diff: float,
        l_diff: float,
        bbox: list[float],
    ) -> None:
        nonlocal last_emitted_frame, last_emitted_t, last_emitted_idx
        selected.append(
            {
                "scan_index": idx,
                "timestamp_sec": round(t_sec, 3),
                "reason": reason,
                "global_diff": round(g_diff, 4),
                "max_tile_diff": round(l_diff, 4),
                "change_bbox": bbox,
            }
        )
        last_emitted_frame = frame_bytes
        last_emitted_t = t_sec
        last_emitted_idx = idx

    try:
        while True:
            frame = read_exact_frame(proc.stdout, FRAME_BYTES)
            if frame is None:
                break

            idx = scanned_count
            t_sec = idx / scan_fps
            scanned_count += 1
            last_frame = frame
            last_t = t_sec
            last_idx = idx

            if prev_frame is None:
                emit(idx, t_sec, frame, "start", 0.0, 0.0, [0.0, 0.0, 1.0, 1.0])
                prev_frame = frame
                continue

            g_diff, l_diff, bbox = compute_frame_diff(
                prev_frame, frame, local_threshold, global_threshold
            )
            is_changing = (g_diff >= global_threshold) or (l_diff >= local_threshold)

            if is_changing:
                frame_reason = (
                    "global_change" if g_diff >= global_threshold else "local_ui_change"
                )
                if not in_motion:
                    in_motion = True
                    motion_start_t = t_sec
                    peak_global = g_diff
                    peak_local = l_diff
                    motion_bbox = bbox
                    motion_reason = frame_reason
                else:
                    if g_diff > peak_global:
                        peak_global = g_diff
                    if l_diff > peak_local:
                        peak_local = l_diff
                    motion_bbox = union_bbox(motion_bbox, bbox)
                    if frame_reason == "global_change":
                        motion_reason = "global_change"

                if (t_sec - motion_start_t) >= max_settle_wait and (
                    t_sec - last_emitted_t
                ) >= min_interval:
                    emit(
                        idx,
                        t_sec,
                        frame,
                        motion_reason,
                        peak_global,
                        peak_local,
                        motion_bbox,
                    )
                    in_motion = False
                    peak_global = 0.0
                    peak_local = 0.0
                    motion_bbox = [0.0, 0.0, 0.0, 0.0]
            else:
                if in_motion:
                    assert last_emitted_frame is not None
                    s_global, s_local, s_bbox = compute_frame_diff(
                        last_emitted_frame, frame, local_threshold * 0.7, global_threshold * 0.6
                    )
                    is_settled_distinct = (
                        s_global >= global_threshold * 0.6
                        or s_local >= local_threshold * 0.7
                    )
                    if is_settled_distinct and (t_sec - last_emitted_t) >= min_interval:
                        emit_bbox = s_bbox if s_bbox[2] > 0.0 else motion_bbox
                        emit_reason = (
                            "global_change"
                            if (s_global >= global_threshold or motion_reason == "global_change")
                            else "local_ui_change"
                        )
                        emit(
                            idx,
                            t_sec,
                            frame,
                            emit_reason,
                            max(peak_global, s_global),
                            max(peak_local, s_local),
                            emit_bbox,
                        )
                    in_motion = False
                    peak_global = 0.0
                    peak_local = 0.0
                    motion_bbox = [0.0, 0.0, 0.0, 0.0]
                elif max_interval > 0.0 and (t_sec - last_emitted_t) >= max_interval:
                    emit(idx, t_sec, frame, "heartbeat", g_diff, l_diff, [0.0, 0.0, 0.0, 0.0])

            prev_frame = frame

        stderr_output = proc.stderr.read().decode("utf-8", errors="replace").strip()
        returncode = proc.wait()
        if returncode != 0:
            raise RuntimeError(f"ffmpeg scan failed: {stderr_output or 'unknown error'}")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()

    if scanned_count == 0 or last_frame is None:
        raise RuntimeError(f"No frames could be decoded from '{video_path}'.")

    # Flush pending motion or ensure final frame is captured when distinct/meaningful.
    if in_motion and last_emitted_frame is not None and last_idx != last_emitted_idx:
        s_global, s_local, s_bbox = compute_frame_diff(
            last_emitted_frame, last_frame, local_threshold * 0.7, global_threshold * 0.6
        )
        if s_global >= global_threshold * 0.6 or s_local >= local_threshold * 0.7:
            emit_bbox = s_bbox if s_bbox[2] > 0.0 else motion_bbox
            emit_reason = (
                "global_change"
                if (s_global >= global_threshold or motion_reason == "global_change")
                else "local_ui_change"
            )
            emit(
                last_idx,
                last_t,
                last_frame,
                emit_reason,
                max(peak_global, s_global),
                max(peak_local, s_local),
                emit_bbox,
            )
    elif last_idx != last_emitted_idx and last_emitted_frame is not None:
        s_global, s_local, s_bbox = compute_frame_diff(
            last_emitted_frame, last_frame, local_threshold * 0.7, global_threshold * 0.6
        )
        if (
            s_global >= global_threshold * 0.6
            or s_local >= local_threshold * 0.7
            or (duration_sec > 1.0 and (last_t - last_emitted_t) >= min_interval)
        ):
            emit(last_idx, last_t, last_frame, "end", s_global, s_local, s_bbox)

    return selected, scanned_count


def enforce_frame_budget(
    candidates: list[dict[str, Any]], max_frames: int
) -> list[dict[str, Any]]:
    """Keep first/last frames and highest-salience interior frames within budget."""
    if max_frames <= 0 or len(candidates) <= max_frames:
        return candidates
    if max_frames == 1:
        return [candidates[0]]
    if max_frames == 2:
        return [candidates[0], candidates[-1]]

    first = candidates[0]
    last = candidates[-1]
    interior = list(enumerate(candidates[1:-1]))
    interior.sort(
        key=lambda item: max(item[1]["global_diff"] * 2.0, item[1]["max_tile_diff"]),
        reverse=True,
    )
    kept_interior = [item[1] for item in interior[: max_frames - 2]]
    result = [first] + kept_interior + [last]
    result.sort(key=lambda item: (item["timestamp_sec"], item["scan_index"]))
    return result


def extract_keyframes(
    ffmpeg: str,
    video_path: Path,
    duration_sec: float,
    candidates: list[dict[str, Any]],
    frames_dir: Path,
    max_width: int,
) -> list[dict[str, Any]]:
    """Extract high-resolution JPEG snapshots for each selected keyframe."""
    frames_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[dict[str, Any]] = []

    for out_idx, item in enumerate(candidates, start=1):
        t_sec = float(item["timestamp_sec"])
        ts_tag = format_timestamp(t_sec)
        filename = f"frame_{out_idx:03d}_{ts_tag}.jpg"
        out_path = frames_dir / filename

        # Clamp seek slightly before EOF so ffmpeg -ss always emits a frame.
        if duration_sec > 0.1:
            t_seek = max(0.0, min(t_sec, duration_sec - 0.05))
        else:
            t_seek = max(0.0, t_sec)

        scale_filter = f"scale='min({max_width},iw)':-2"
        seek_attempts = [t_seek]
        if t_seek > 0.2:
            seek_attempts.append(max(0.0, t_seek - 0.2))
        else:
            seek_attempts.append(0.0)

        succeeded = False
        last_err = ""
        for attempt_t in seek_attempts:
            cmd = [
                ffmpeg,
                "-v",
                "error",
                "-ss",
                f"{attempt_t:.3f}",
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-vf",
                scale_filter,
                "-q:v",
                "3",
                "-y",
                str(out_path),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0 and out_path.is_file() and out_path.stat().st_size > 0:
                succeeded = True
                break
            last_err = proc.stderr.strip()

        if not succeeded:
            raise RuntimeError(
                f"Failed to extract frame {out_idx} at {t_sec:.3f}s: {last_err or 'empty output'}"
            )

        extracted.append(
            {
                "index": out_idx,
                "filename": filename,
                "path": str(out_path.resolve()),
                "timestamp_sec": round(t_sec, 3),
                "timestamp_fmt": format_clock(t_sec),
                "reason": item["reason"],
                "global_diff": item["global_diff"],
                "max_tile_diff": item["max_tile_diff"],
                "change_bbox": item["change_bbox"],
            }
        )

    return extracted


def build_contact_sheet(
    ffmpeg: str,
    extracted_frames: list[dict[str, Any]],
    out_path: Path,
) -> str | None:
    """Stitch extracted keyframes into a grid contact sheet without drawtext."""
    if not extracted_frames:
        return None

    count = len(extracted_frames)
    cols = min(4, count)
    rows = math.ceil(count / cols)

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".ffconcat", encoding="utf-8", delete=False
    ) as tmp:
        concat_path = Path(tmp.name)
        tmp.write("ffconcat version 1.0\n")
        for frame in extracted_frames:
            escaped = frame["path"].replace("'", "'\\''")
            tmp.write(f"file '{escaped}'\n")
            tmp.write("duration 1\n")
        # ffmpeg concat demuxer requires repeating the final file entry.
        last_escaped = extracted_frames[-1]["path"].replace("'", "'\\''")
        tmp.write(f"file '{last_escaped}'\n")

    try:
        vf = (
            "scale=360:-2,"
            "pad=360:ceil(ih/2)*2,"
            f"tile={cols}x{rows}:padding=4:margin=4:color=black"
        )
        cmd = [
            ffmpeg,
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_path),
            "-vf",
            vf,
            "-frames:v",
            "1",
            "-q:v",
            "4",
            "-y",
            str(out_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not out_path.is_file():
            sys.stderr.write(
                f"Warning: contact sheet generation failed: {proc.stderr.strip()}\n"
            )
            return None
        return str(out_path.resolve())
    finally:
        concat_path.unlink(missing_ok=True)


def extract_audio_and_transcript(
    ffmpeg: str,
    video_path: Path,
    has_audio: bool,
    out_dir: Path,
    no_audio: bool,
    transcribe: bool,
) -> dict[str, Any]:
    """Extract compact mono narration MP3 and optionally transcribe via whisper."""
    result: dict[str, Any] = {
        "has_audio": has_audio,
        "extracted": False,
        "audio_path": None,
        "transcript_path": None,
    }
    if not has_audio or no_audio:
        return result

    audio_path = out_dir / "narration.mp3"
    cmd = [
        ffmpeg,
        "-v",
        "error",
        "-i",
        str(video_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-b:a",
        "48k",
        "-y",
        str(audio_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not audio_path.is_file() or audio_path.stat().st_size == 0:
        sys.stderr.write(
            f"Warning: audio extraction failed: {proc.stderr.strip()}\n"
        )
        return result

    result["extracted"] = True
    result["audio_path"] = str(audio_path.resolve())

    if transcribe:
        whisper = find_binary("whisper")
        if whisper:
            w_cmd = [
                whisper,
                str(audio_path),
                "--output_dir",
                str(out_dir),
                "--output_format",
                "txt",
            ]
            w_proc = subprocess.run(w_cmd, capture_output=True, text=True)
            txt_candidate = out_dir / "narration.txt"
            target_txt = out_dir / "transcript.txt"
            if w_proc.returncode == 0 and txt_candidate.is_file():
                txt_candidate.replace(target_txt)
                result["transcript_path"] = str(target_txt.resolve())
            else:
                sys.stderr.write(
                    f"Warning: whisper transcription failed: {w_proc.stderr.strip()}\n"
                )
        else:
            sys.stderr.write(
                "Note: --transcribe requested, but 'whisper' CLI was not found. "
                "Continuing with narration.mp3 only.\n"
            )

    return result


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Extract UI-aware keyframes, a contact sheet, and optional narration "
            "audio from a screen recording for WatchOnce."
        )
    )
    parser.add_argument("video", help="Path to the screen recording (.mov, .mp4, .mkv, .webm).")
    parser.add_argument(
        "--out",
        default=None,
        help="Output directory (default: ./.watch-once-tmp/<video_stem>).",
    )
    parser.add_argument(
        "--scan-fps",
        type=float,
        default=0.0,
        help="Scan rate in fps for change detection (default: 0 = auto based on duration).",
    )
    parser.add_argument(
        "--global-threshold",
        type=float,
        default=0.025,
        help="Normalized global MAD threshold for full-screen changes (default: 0.025).",
    )
    parser.add_argument(
        "--local-threshold",
        type=float,
        default=0.035,
        help="Normalized 8x6 tile MAD threshold for small UI changes (default: 0.035).",
    )
    parser.add_argument(
        "--min-interval",
        type=float,
        default=0.6,
        help="Minimum seconds between emitted keyframes (default: 0.6).",
    )
    parser.add_argument(
        "--max-interval",
        type=float,
        default=20.0,
        help="Heartbeat interval in seconds during long static segments (default: 20.0).",
    )
    parser.add_argument(
        "--max-settle-wait",
        type=float,
        default=2.5,
        help="Max seconds to wait during continuous motion before capturing a frame (default: 2.5).",
    )
    parser.add_argument(
        "--max-frames",
        type=int,
        default=36,
        help="Maximum number of keyframes to keep (default: 36).",
    )
    parser.add_argument(
        "--max-width",
        type=int,
        default=1440,
        help="Maximum pixel width of extracted JPEG keyframes (default: 1440).",
    )
    parser.add_argument(
        "--no-audio",
        action="store_true",
        help="Skip extracting narration audio even if the recording contains an audio stream.",
    )
    parser.add_argument(
        "--transcribe",
        action="store_true",
        help="Attempt offline transcription with local 'whisper' CLI if installed.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    video_path = Path(args.video).expanduser().resolve()
    if not video_path.is_file():
        sys.stderr.write(f"Error: video file not found: {video_path}\n")
        return 1

    if args.max_frames < 1:
        sys.stderr.write("Error: --max-frames must be >= 1.\n")
        return 1
    if args.max_width < 64:
        sys.stderr.write("Error: --max-width must be >= 64.\n")
        return 1
    if args.scan_fps < 0.0:
        sys.stderr.write("Error: --scan-fps must be >= 0.\n")
        return 1

    ffmpeg, ffprobe = require_ffmpeg_tools()

    out_dir = (
        Path(args.out).expanduser().resolve()
        if args.out
        else (Path.cwd() / ".watch-once-tmp" / video_path.stem).resolve()
    )
    frames_dir = out_dir / "frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    if frames_dir.exists():
        shutil.rmtree(frames_dir)

    try:
        metadata = probe_video(ffprobe, video_path)
        scan_fps = choose_scan_fps(metadata["duration_sec"], args.scan_fps)

        raw_candidates, scanned_frames = scan_video_changes(
            ffmpeg=ffmpeg,
            video_path=video_path,
            duration_sec=metadata["duration_sec"],
            scan_fps=scan_fps,
            global_threshold=args.global_threshold,
            local_threshold=args.local_threshold,
            min_interval=args.min_interval,
            max_interval=args.max_interval,
            max_settle_wait=args.max_settle_wait,
        )
        budgeted_candidates = enforce_frame_budget(raw_candidates, args.max_frames)
        extracted_frames = extract_keyframes(
            ffmpeg=ffmpeg,
            video_path=video_path,
            duration_sec=metadata["duration_sec"],
            candidates=budgeted_candidates,
            frames_dir=frames_dir,
            max_width=args.max_width,
        )
        contact_sheet_path = build_contact_sheet(
            ffmpeg=ffmpeg,
            extracted_frames=extracted_frames,
            out_path=out_dir / "contact_sheet.jpg",
        )
        audio_info = extract_audio_and_transcript(
            ffmpeg=ffmpeg,
            video_path=video_path,
            has_audio=bool(metadata["has_audio"]),
            out_dir=out_dir,
            no_audio=args.no_audio,
            transcribe=args.transcribe,
        )
    except RuntimeError as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 1

    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "source_video": str(video_path),
        "video_metadata": metadata,
        "extraction_params": {
            "scan_fps": scan_fps,
            "global_threshold": args.global_threshold,
            "local_threshold": args.local_threshold,
            "min_interval": args.min_interval,
            "max_interval": args.max_interval,
            "max_settle_wait": args.max_settle_wait,
            "max_frames": args.max_frames,
            "max_width": args.max_width,
        },
        "contact_sheet": contact_sheet_path,
        "audio": audio_info,
        "stats": {
            "scanned_frames": scanned_frames,
            "detected_candidates": len(raw_candidates),
            "extracted_frames": len(extracted_frames),
            "budget_trimmed": len(raw_candidates) > len(extracted_frames),
        },
        "frames": extracted_frames,
    }

    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    summary = {
        "manifest": str(manifest_path),
        "contact_sheet": contact_sheet_path,
        "frames_dir": str(frames_dir),
        "frame_count": len(extracted_frames),
        "scanned_frames": scanned_frames,
        "audio_path": audio_info["audio_path"],
        "transcript_path": audio_info["transcript_path"],
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
