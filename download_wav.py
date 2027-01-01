#!/usr/bin/env python3
"""Download YouTube as MP3, WAV, or MP4 from JSON input; optional trim by time."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

MP3_BITRATE = "320K"
OUTPUT_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".opus", ".webm", ".mp4", ".mkv", ".part"}
# Web UI tạm chỉ MP3; CLI/API vẫn hỗ trợ wav/mp4 khi cần.
ALLOWED_FORMATS = frozenset({"mp3", "wav", "mp4"})
DEFAULT_FORMAT = "mp3"


def err(msg: str) -> None:
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False), file=sys.stdout)
    sys.exit(1)


def normalize_stem(title: str) -> str:
    name = title.strip()
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    name = re.sub(r"\s+", " ", name)
    name = name or "output"
    return unicodedata.normalize("NFC", name)


def parse_output_format(data: dict[str, Any]) -> str:
    raw = data.get("output_format") or data.get("format") or DEFAULT_FORMAT
    fmt = str(raw).strip().lower()
    if fmt not in ALLOWED_FORMATS:
        raise ValueError("output_format must be one of: mp3, wav, mp4")
    return fmt


def parse_time_value(value: Any, field: str, *, required: bool = True) -> float | None:
    if value is None or value == "":
        if required:
            raise ValueError(f"{field} is required when is_cut is true")
        return None
    if isinstance(value, (int, float)):
        n = float(value)
    elif isinstance(value, str):
        s = value.strip()
        if re.fullmatch(r"\d+(\.\d+)?", s):
            n = float(s)
        elif re.fullmatch(r"\d{1,2}:\d{2}(:\d{2})?", s):
            parts = [float(p) for p in s.split(":")]
            if len(parts) == 2:
                n = parts[0] * 60 + parts[1]
            else:
                n = parts[0] * 3600 + parts[1] * 60 + parts[2]
        else:
            raise ValueError(f"{field} must be seconds or mm:ss / hh:mm:ss")
    else:
        raise ValueError(f"{field} must be a number or time string")
    if n < 0:
        raise ValueError(f"{field} must be >= 0")
    return n


def parse_item(data: dict[str, Any]) -> dict[str, Any]:
    if "title" not in data or not str(data["title"]).strip():
        raise ValueError("missing or empty field: title")
    if "link_youtube" not in data or not str(data["link_youtube"]).strip():
        raise ValueError("missing or empty field: link_youtube")

    is_cut = bool(data.get("is_cut", False))
    start = end = None
    if is_cut:
        start = parse_time_value(data.get("start_second"), "start_second", required=True)
        end = parse_time_value(data.get("end_second"), "end_second", required=False)
        if end is not None and end <= start:
            raise ValueError("end_second must be greater than start_second")

    return {
        "title": str(data["title"]).strip(),
        "link_youtube": str(data["link_youtube"]).strip(),
        "output_format": parse_output_format(data),
        "is_cut": is_cut,
        "start_second": start,
        "end_second": end,
    }


def _clip_output(text: str, limit: int = 900) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return "…\n" + text[-limit:]


def run(cmd: list[str]) -> None:
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        detail = _clip_output((e.stderr or e.stdout or "").strip())
        if detail:
            raise RuntimeError(detail) from e
        raise RuntimeError(f"command failed (exit {e.returncode}): {' '.join(cmd)}") from e
    except FileNotFoundError as e:
        raise RuntimeError(f"executable not found: {cmd[0]}") from e


def remove_prior_outputs(output_dir: Path, stem: str) -> None:
    target = unicodedata.normalize("NFC", stem)
    for path in output_dir.iterdir():
        if not path.is_file():
            continue
        if path.suffix.lower() not in OUTPUT_EXTS:
            continue
        if unicodedata.normalize("NFC", path.stem) == target:
            path.unlink()


def yt_dlp_fetch(url: str, output_template: str, fmt: str) -> None:
    cmd = [
        "yt-dlp",
        url,
        "--no-playlist",
        "-o",
        output_template,
        "--no-write-info-json",
        "--no-write-thumbnail",
        "--retries",
        "3",
        "--fragment-retries",
        "3",
    ]
    if fmt == "mp4":
        cmd.extend(
            [
                "-f",
                "bv*+ba/b",
                "--merge-output-format",
                "mp4",
            ]
        )
    elif fmt == "wav":
        cmd.extend(
            [
                "-f",
                "bestaudio/best",
                "--extract-audio",
                "--audio-format",
                "wav",
                "--audio-quality",
                "0",
                "--no-keep-video",
            ]
        )
    else:
        cmd.extend(
            [
                "-f",
                "bestaudio/best",
                "--extract-audio",
                "--audio-format",
                "mp3",
                "--audio-quality",
                MP3_BITRATE,
                "--no-keep-video",
            ]
        )
    run(cmd)


def find_newest_file(directory: Path, fmt: str) -> Path:
    if fmt == "mp4":
        globs = ("mp4", "mkv", "webm")
    elif fmt == "wav":
        globs = ("wav", "flac", "m4a", "opus", "webm", "mp3")
    else:
        globs = ("mp3", "m4a", "opus", "webm", "wav")
    candidates: list[Path] = []
    for ext in globs:
        candidates.extend(directory.glob(f"*.{ext}"))
    if not candidates:
        raise RuntimeError("yt-dlp did not produce a media file")
    return max(candidates, key=lambda p: p.stat().st_mtime)


def ffmpeg_cut(source: Path, dest: Path, fmt: str, start: float, end: float | None) -> None:
    # -ss after -i: sample-accurate cut (sections download was drift-prone).
    cmd = ["ffmpeg", "-y", "-i", str(source), "-ss", str(start)]
    if end is not None:
        cmd.extend(["-to", str(end)])
    if fmt == "mp4":
        cmd.extend(
            [
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "23",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                str(dest),
            ]
        )
    elif fmt == "wav":
        cmd.extend(["-c:a", "pcm_s16le", str(dest)])
    else:
        cmd.extend(["-c:a", "libmp3lame", "-b:a", "320k", str(dest)])
    run(cmd)


def place_full(rough: Path, final_path: Path, fmt: str) -> None:
    if rough.resolve() == final_path.resolve():
        return
    if rough.suffix.lower() == final_path.suffix.lower():
        shutil.move(str(rough), str(final_path))
        return
    if fmt == "wav" and rough.suffix.lower() != ".wav":
        ffmpeg_cut(rough, final_path, "wav", 0, None)
        rough.unlink(missing_ok=True)
        return
    shutil.move(str(rough), str(final_path))


def download_full(url: str, final_path: Path, fmt: str) -> None:
    with tempfile.TemporaryDirectory(prefix="yt_media_") as tmp:
        work = Path(tmp)
        template = str(work / "%(id)s.%(ext)s")
        yt_dlp_fetch(url, template, fmt)
        rough = find_newest_file(work, fmt)
        place_full(rough, final_path, fmt)


def download_cut(url: str, final_path: Path, fmt: str, start: float, end: float | None) -> None:
    with tempfile.TemporaryDirectory(prefix="yt_media_") as tmp:
        work = Path(tmp)
        template = str(work / "%(id)s.%(ext)s")
        yt_dlp_fetch(url, template, fmt)
        rough = find_newest_file(work, fmt)
        ffmpeg_cut(rough, final_path, fmt, start, end)


def process(payload: dict[str, Any], output_dir: Path) -> Path:
    if not shutil.which("yt-dlp"):
        raise RuntimeError("yt-dlp not found; install with: brew install yt-dlp")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg not found; install with: brew install ffmpeg")

    fmt = payload["output_format"]
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = normalize_stem(payload["title"])
    final_path = output_dir / f"{stem}.{fmt}"

    remove_prior_outputs(output_dir, stem)

    if payload["is_cut"]:
        download_cut(
            payload["link_youtube"],
            final_path,
            fmt,
            payload["start_second"],
            payload["end_second"],
        )
    else:
        download_full(payload["link_youtube"], final_path, fmt)

    if not final_path.is_file():
        raise RuntimeError(f"expected output file was not created: {final_path}")

    return final_path.resolve()


def fetch_duration_sec(url: str) -> float | None:
    cmd = ["yt-dlp", "--no-playlist", "--print", "duration", url]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
        s = proc.stdout.strip()
        if s and s.upper() != "NA":
            return float(s)
    except (subprocess.CalledProcessError, ValueError):
        pass
    return None


def effective_duration_sec(payload: dict[str, Any], full_duration: float | None) -> float | None:
    if payload["is_cut"]:
        start = float(payload["start_second"])
        if payload["end_second"] is not None:
            return float(payload["end_second"]) - start
        if full_duration is not None:
            return max(0.0, full_duration - start)
        return None
    return full_duration


def check_max_duration(payload: dict[str, Any], max_sec: float | None) -> None:
    if max_sec is None or max_sec <= 0:
        return
    full = fetch_duration_sec(payload["link_youtube"])
    effective = effective_duration_sec(payload, full)
    if effective is None:
        return
    if effective > max_sec:
        mins = int(max_sec // 60)
        raise ValueError(
            f"Đoạn tải ({int(effective)}s) vượt giới hạn public ({mins} phút). "
            "Rút ngắn video hoặc bật cắt đoạn."
        )


def process_item(item: dict[str, Any], output_dir: Path) -> dict[str, Any]:
    title = str(item.get("title", "")).strip()
    try:
        payload = parse_item(item)
        out = process(payload, output_dir)
        return {
            "ok": True,
            "path": str(out),
            "title": payload["title"],
            "format": payload["output_format"],
            "is_cut": payload["is_cut"],
        }
    except Exception as e:
        return {"ok": False, "title": title or "(no title)", "error": str(e)}


def load_json(path: str) -> Any:
    if path == "-":
        raw = sys.stdin.read()
    else:
        raw = Path(path).read_text(encoding="utf-8")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        err(f"invalid JSON: {e}")


def main() -> None:
    parser = argparse.ArgumentParser(description="YouTube link → MP3/WAV/MP4 from JSON config")
    parser.add_argument(
        "input",
        nargs="?",
        default="-",
        help="Path to JSON file, or '-' for stdin (default)",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "output",
        help="Directory for output media files (default: ./output)",
    )
    args = parser.parse_args()

    data = load_json(args.input)
    if isinstance(data, list):
        results = [process_item(item, args.output_dir) for item in data]
        ok = all(r["ok"] for r in results)
        print(json.dumps({"ok": ok, "count": len(results), "results": results}, ensure_ascii=False))
        if not ok:
            sys.exit(1)
    elif isinstance(data, dict):
        result = process_item(data, args.output_dir)
        print(json.dumps(result, ensure_ascii=False))
        if not result["ok"]:
            sys.exit(1)
    else:
        err("JSON root must be an object or array of objects")


if __name__ == "__main__":
    main()