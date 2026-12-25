#!/usr/bin/env python3
"""Serve Link2File UI (local) and /api/* for download jobs."""

from __future__ import annotations

import json
import os
import sys
import threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import unquote, quote

WEB_DIR = Path(__file__).resolve().parent
PROJECT_DIR = WEB_DIR.parent
OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", PROJECT_DIR / "output"))

sys.path.insert(0, str(PROJECT_DIR))
import download_wav  # noqa: E402

_lock = threading.Lock()

API_ONLY = os.environ.get("API_ONLY", "").lower() in ("1", "true", "yes")
PUBLIC_API_BASE = os.environ.get("PUBLIC_API_BASE", "").rstrip("/")
_ALLOWED = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",") if o.strip()]


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def log_message(self, format: str, *args) -> None:
        if self.path.startswith("/api/"):
            super().log_message(format, *args)

    def _apply_cors(self) -> None:
        if not self.path.startswith("/api/"):
            return
        origin = self.headers.get("Origin")
        if "*" in _ALLOWED:
            self.send_header("Access-Control-Allow-Origin", "*")
        elif origin and origin in _ALLOWED:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def end_headers(self) -> None:
        if self.path.startswith("/api/"):
            self._apply_cors()
        super().end_headers()

    def do_OPTIONS(self) -> None:
        if self.path.startswith("/api/"):
            self.send_response(204)
            self.end_headers()
            return
        super().do_OPTIONS()

    def _read_json(self) -> object:
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8"))

    def _send_json(self, payload: object, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    _SERVE_EXTS = {
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".mp4": "video/mp4",
    }

    def _file_path_safe(self, filename: str) -> Path | None:
        name = Path(unquote(filename)).name
        suffix = Path(name).suffix.lower()
        if suffix not in self._SERVE_EXTS:
            return None
        stem = name[: -len(suffix)]
        candidate = OUTPUT_DIR / f"{stem}{suffix}"
        try:
            resolved = candidate.resolve()
            if not resolved.is_file():
                return None
            if OUTPUT_DIR.resolve() not in resolved.parents:
                return None
        except OSError:
            return None
        return resolved

    def do_GET(self) -> None:
        if self.path == "/api/health":
            deps = {
                "yt_dlp": bool(download_wav.shutil.which("yt-dlp")),
                "ffmpeg": bool(download_wav.shutil.which("ffmpeg")),
            }
            self._send_json({"ok": True, "deps": deps, "output": str(OUTPUT_DIR)})
            return
        if self.path == "/api/playlist":
            src = PROJECT_DIR / "playlist-tiec.json"
            if not src.is_file():
                self._send_json({"ok": False, "error": "playlist-tiec.json not found"}, 404)
                return
            data = json.loads(src.read_text(encoding="utf-8"))
            self._send_json({"ok": True, "items": data})
            return
        if self.path.startswith("/api/file/"):
            path = self._file_path_safe(self.path.removeprefix("/api/file/"))
            if not path:
                self.send_error(404)
                return
            data = path.read_bytes()
            self.send_response(200)
            mime = self._SERVE_EXTS.get(path.suffix.lower(), "application/octet-stream")
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header(
                "Content-Disposition",
                f'attachment; filename="{path.name}"',
            )
            self.end_headers()
            self.wfile.write(data)
            return
        if API_ONLY:
            self.send_error(404)
            return
        super().do_GET()

    def do_POST(self) -> None:
        if self.path != "/api/download":
            self.send_error(404)
            return
        try:
            data = self._read_json()
        except json.JSONDecodeError:
            self._send_json({"ok": False, "error": "invalid JSON"}, 400)
            return

        with _lock:
            if isinstance(data, list):
                results = [download_wav.process_item(item, OUTPUT_DIR) for item in data]
                for r in results:
                    if r.get("ok"):
                        r["download_url"] = self._download_url(r["title"], r.get("format", "mp3"))
                ok = all(r["ok"] for r in results)
                self._send_json({"ok": ok, "count": len(results), "results": results})
                return
            if isinstance(data, dict):
                result = download_wav.process_item(data, OUTPUT_DIR)
                if result.get("ok"):
                    result["download_url"] = self._download_url(
                        result["title"], result.get("format", "mp3")
                    )
                status = 200 if result.get("ok") else 500
                self._send_json(result, status)
                return
            self._send_json({"ok": False, "error": "body must be object or array"}, 400)

    def _download_url(self, title: str, fmt: str = "mp3") -> str:
        stem = download_wav.normalize_stem(title)
        ext = fmt if fmt in download_wav.ALLOWED_FORMATS else "mp3"
        path = f"/api/file/{quote(stem)}.{ext}"
        if PUBLIC_API_BASE:
            return f"{PUBLIC_API_BASE}{path}"
        return path


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8765"))
    server = ThreadingHTTPServer((host, port), Handler)
    mode = "API only" if API_ONLY else "UI + API"
    print(f"Link2File ({mode}): http://{host}:{port}/", flush=True)
    if API_ONLY:
        print("Set PUBLIC_API_BASE to the public URL (e.g. Railway) for absolute download links.", flush=True)
    print("Stop with Ctrl+C", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()