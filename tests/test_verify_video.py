from pathlib import Path

from verify_video import (
    build_report,
    find_assembled_video,
    parse_probe_json,
    sha256_file,
    verify_chapter,
)


def test_find_assembled_video_uses_scene_file_and_quality(tmp_path):
    ch = {
        "slug": "01-demo",
        "scene_file": "scenes/custom_module.py",
    }

    assert find_assembled_video(str(tmp_path), ch, "l") == str(
        tmp_path
        / "media"
        / "videos"
        / "custom_module"
        / "480p15"
        / "_assembled"
        / "01-demo.mp4"
    )


def test_parse_probe_json_extracts_video_audio_metadata():
    data = {
        "format": {"duration": "12.345", "size": "4096", "bit_rate": "900000"},
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "h264",
                "width": 1920,
                "height": 1080,
                "avg_frame_rate": "60/1",
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "sample_rate": "48000",
                "channels": 2,
            },
        ],
    }

    meta = parse_probe_json(data)

    assert meta["duration_sec"] == 12.345
    assert meta["size_bytes"] == 4096
    assert meta["video_codec"] == "h264"
    assert meta["resolution"] == "1920x1080"
    assert meta["fps"] == 60.0
    assert meta["audio_codec"] == "aac"
    assert meta["audio_sample_rate"] == 48000
    assert meta["audio_channels"] == 2


def test_verify_chapter_hashes_and_writes_markdown_report(tmp_path):
    ch = {
        "slug": "01-demo",
        "title": "Demo Chapter",
        "scene_file": "scenes/demo.py",
    }
    video = (
        tmp_path
        / "media"
        / "videos"
        / "demo"
        / "480p15"
        / "_assembled"
        / "01-demo.mp4"
    )
    video.parent.mkdir(parents=True)
    video.write_bytes(b"demo video bytes")

    def fake_probe(path):
        assert path == str(video)
        return {
            "duration_sec": 10.5,
            "size_bytes": video.stat().st_size,
            "video_codec": "h264",
            "resolution": "854x480",
            "fps": 15.0,
            "audio_codec": "aac",
            "audio_sample_rate": 48000,
            "audio_channels": 2,
        }

    ok, report = verify_chapter(str(tmp_path), ch, "l", probe=fake_probe)

    assert ok is True
    assert report["sha256"] == sha256_file(str(video))
    report_path = video.with_name("01-demo-verification.md")
    assert report_path.exists()
    text = report_path.read_text()
    assert "# Video verification: Demo Chapter" in text
    assert "Status: PASS" in text
    assert "media/videos/demo/480p15/_assembled/01-demo.mp4" in text
    assert "854x480" in text
    assert report["report_path"] == str(report_path)


def test_verify_chapter_reports_missing_video_without_writing(tmp_path):
    ch = {"slug": "01-missing", "scene_file": "scenes/missing.py"}

    ok, report = verify_chapter(str(tmp_path), ch, "l", probe=lambda path: {})

    assert ok is False
    assert "missing assembled video" in report["problems"]
    assert not list(tmp_path.rglob("*-verification.md"))


def test_build_report_marks_missing_audio_as_warning_not_failure(tmp_path):
    video = tmp_path / "out.mp4"
    video.write_bytes(b"x")
    report = build_report(
        root=str(tmp_path),
        chapter={"slug": "out", "title": "No Audio"},
        video_path=str(video),
        quality="l",
        metadata={
            "duration_sec": 3.0,
            "size_bytes": 1,
            "video_codec": "h264",
            "resolution": "854x480",
            "fps": 15.0,
            "audio_codec": None,
            "audio_sample_rate": None,
            "audio_channels": None,
        },
        sha256="abc123",
    )

    assert report["ok"] is True
    assert "no audio stream found" in report["warnings"]
    assert "problems" not in report or report["problems"] == []
