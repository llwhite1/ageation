#!/usr/bin/env python3
"""Verify assembled chapter videos and write markdown reports.

This is the post-assembly QA layer: locate each chapter's single deliverable
.mp4, ffprobe its container/streams, compute a SHA-256 checksum, and write a
small human-readable report next to the assembled video.

Usage:
  python tools/verify_video.py [--project DIR] [-q l|m|h|k] [slug ...]
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import subprocess
import sys
from typing import Callable, Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _project import project_parser, resolve_project, load_project
from assemble import QUALITY_DIR, RENDERABLE, default_scene_file, scene_module_stem


def _normalize_quality(quality: str) -> str:
    q = (quality or "l").lstrip("q")
    if q not in QUALITY_DIR:
        known = ", ".join(sorted(QUALITY_DIR))
        raise ValueError(f"unknown quality {quality!r} (known: {known})")
    return q


def find_assembled_video(root: str, chapter: dict, quality: str) -> str:
    """Return the expected assembled .mp4 path for a chapter and quality."""
    q = _normalize_quality(quality)
    slug = chapter.get("slug", "")
    scene_file = chapter.get("scene_file") or default_scene_file(slug)
    module = scene_module_stem(scene_file)
    return os.path.join(
        root,
        "media",
        "videos",
        module,
        QUALITY_DIR[q],
        "_assembled",
        f"{slug}.mp4",
    )


def sha256_file(path: str) -> str:
    """Hex SHA-256 of a file, streamed in chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _fps(value: Any) -> float | None:
    if not value:
        return None
    text = str(value)
    if "/" in text:
        num, den = text.split("/", 1)
        try:
            den_f = float(den)
            if den_f == 0:
                return None
            return float(num) / den_f
        except ValueError:
            return None
    return _as_float(text)


def parse_probe_json(data: dict) -> dict:
    """Extract stable metadata from ffprobe JSON output."""
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
    fmt = data.get("format") or {}

    width = _as_int(video.get("width"))
    height = _as_int(video.get("height"))
    resolution = f"{width}x{height}" if width and height else None

    return {
        "duration_sec": _as_float(fmt.get("duration")),
        "size_bytes": _as_int(fmt.get("size")),
        "bit_rate": _as_int(fmt.get("bit_rate")),
        "video_codec": video.get("codec_name"),
        "resolution": resolution,
        "width": width,
        "height": height,
        "fps": _fps(video.get("avg_frame_rate") or video.get("r_frame_rate")),
        "audio_codec": audio.get("codec_name"),
        "audio_sample_rate": _as_int(audio.get("sample_rate")),
        "audio_channels": _as_int(audio.get("channels")),
    }


def probe_video(path: str) -> dict:
    """Run ffprobe and return parsed video metadata."""
    r = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            path,
        ],
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        msg = r.stderr.strip() or r.stdout.strip() or f"ffprobe exited {r.returncode}"
        raise RuntimeError(msg)
    return parse_probe_json(json.loads(r.stdout))


def build_report(
    *,
    root: str,
    chapter: dict,
    video_path: str,
    quality: str,
    metadata: dict,
    sha256: str,
) -> dict:
    """Build a report dictionary, classifying hard problems vs warnings."""
    problems: list[str] = []
    warnings: list[str] = []

    if not metadata.get("video_codec"):
        problems.append("no video stream found")
    duration = metadata.get("duration_sec")
    if duration is None or duration <= 0:
        problems.append("missing or non-positive duration")
    if not metadata.get("resolution"):
        problems.append("missing video resolution")
    if not metadata.get("audio_codec"):
        warnings.append("no audio stream found")

    report_path = os.path.splitext(video_path)[0] + "-verification.md"
    return {
        "ok": not problems,
        "chapter_slug": chapter.get("slug", ""),
        "chapter_title": chapter.get("title") or chapter.get("slug", ""),
        "quality": _normalize_quality(quality),
        "video_path": video_path,
        "relative_video_path": os.path.relpath(video_path, root),
        "report_path": report_path,
        "relative_report_path": os.path.relpath(report_path, root),
        "generated_at_utc": _dt.datetime.now(_dt.UTC).replace(microsecond=0).isoformat(),
        "sha256": sha256,
        "metadata": metadata,
        "problems": problems,
        "warnings": warnings,
    }


def _fmt(value: Any, suffix: str = "") -> str:
    if value is None:
        return "unknown"
    if isinstance(value, float):
        text = f"{value:.3f}".rstrip("0").rstrip(".")
    else:
        text = str(value)
    return text + suffix


def render_report_markdown(report: dict) -> str:
    """Human-readable markdown verification report."""
    meta = report.get("metadata") or {}
    status = "PASS" if report.get("ok") else "FAIL"
    lines = [
        f"# Video verification: {report['chapter_title']}",
        "",
        f"- Status: {status}",
        f"- Chapter: `{report['chapter_slug']}`",
        f"- Quality: `{report['quality']}`",
        f"- Video: `{report['relative_video_path']}`",
        f"- Generated: {report['generated_at_utc']}",
        "",
        "## Container",
        "",
        f"- Duration: {_fmt(meta.get('duration_sec'), ' sec')}",
        f"- Size: {_fmt(meta.get('size_bytes'), ' bytes')}",
        f"- Bit rate: {_fmt(meta.get('bit_rate'), ' bps')}",
        f"- SHA-256: `{report['sha256']}`",
        "",
        "## Streams",
        "",
        f"- Video codec: {_fmt(meta.get('video_codec'))}",
        f"- Resolution: {_fmt(meta.get('resolution'))}",
        f"- FPS: {_fmt(meta.get('fps'))}",
        f"- Audio codec: {_fmt(meta.get('audio_codec'))}",
        f"- Audio sample rate: {_fmt(meta.get('audio_sample_rate'), ' Hz')}",
        f"- Audio channels: {_fmt(meta.get('audio_channels'))}",
    ]

    if report.get("problems"):
        lines.extend(["", "## Problems", ""])
        lines.extend(f"- {p}" for p in report["problems"])
    if report.get("warnings"):
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {w}" for w in report["warnings"])
    lines.append("")
    return "\n".join(lines)


def verify_chapter(
    root: str,
    chapter: dict,
    quality: str,
    *,
    probe: Callable[[str], dict] = probe_video,
    write: bool = True,
) -> tuple[bool, dict]:
    """Verify one chapter's assembled video and optionally write its report."""
    video_path = find_assembled_video(root, chapter, quality)
    if not os.path.exists(video_path):
        return False, {
            "ok": False,
            "chapter_slug": chapter.get("slug", ""),
            "video_path": video_path,
            "problems": ["missing assembled video"],
        }

    try:
        metadata = probe(video_path)
    except Exception as exc:  # noqa: BLE001 - CLI report should surface probe failures
        return False, {
            "ok": False,
            "chapter_slug": chapter.get("slug", ""),
            "video_path": video_path,
            "problems": [f"ffprobe failed: {exc}"],
        }

    report = build_report(
        root=root,
        chapter=chapter,
        video_path=video_path,
        quality=quality,
        metadata=metadata,
        sha256=sha256_file(video_path),
    )
    if write:
        os.makedirs(os.path.dirname(report["report_path"]), exist_ok=True)
        with open(report["report_path"], "w", encoding="utf-8") as f:
            f.write(render_report_markdown(report))
    return bool(report["ok"]), report


def _selected_chapters(manifest: dict, slugs: list[str]) -> list[dict]:
    chapters = manifest.get("chapters") or []
    if slugs:
        wanted = set(slugs)
        return [ch for ch in chapters if ch.get("slug") in wanted]
    return [ch for ch in chapters if ch.get("status") in RENDERABLE]


def main() -> None:
    parser = project_parser(__doc__ or "Verify assembled chapter videos")
    parser.add_argument("-q", "--quality", default=None, choices=list("lmhk"),
                        help="which assembled quality to verify "
                             "(default: project.yaml render.quality, else l)")
    parser.add_argument("slugs", nargs="*",
                        help="only these chapter slugs (default: all renderable)")
    parser.add_argument("--no-write", action="store_true",
                        help="verify and print status without writing markdown reports")
    args = parser.parse_args()

    root = resolve_project(args.project)
    manifest = load_project(root)
    if args.quality is None:
        cfg = ((manifest.get("project") or {}).get("render") or {}).get("quality", "ql")
        args.quality = cfg.lstrip("q") if cfg.lstrip("q") in list("lmhk") else "l"

    targets = _selected_chapters(manifest, args.slugs)
    if not targets:
        raise SystemExit("no chapters selected for video verification")

    failures = 0
    for ch in targets:
        ok, report = verify_chapter(root, ch, args.quality, write=not args.no_write)
        slug = ch.get("slug", "")
        if ok:
            warn = " with warnings" if report.get("warnings") else ""
            print(f">>> verified {slug}{warn}: {report.get('relative_report_path')}")
        else:
            failures += 1
            print(f"!!! {slug}: verification failed")
            for p in report.get("problems") or []:
                print(f"      {p}")

    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
