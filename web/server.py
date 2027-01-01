#!/usr/bin/env python3
"""Serve Link2File UI (local) and /api/* for download jobs."""

from __future__ import annotations

import json
import os
import sys
import threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import unquote, quote, urlparse

WEB_DIR = Path(__file__).resolve().parent
PROJECT_DIR = WEB_DIR.parent
OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", PROJECT_DIR / "output"))

sys.path.insert(0, str(PROJECT_DIR))
sys.path.insert(0, str(WEB_DIR))
import download_wav  # noqa: E402

from production import (  # noqa: E402
    JobStore,
    RateLimiter,
    output_ttl_seconds,
    start_output_cleanup_thread,
)

_lock = threading.Lock()

API_ONLY = os.environ.get("API_ONLY", "").lower() in ("1", "true", "yes")
PUBLIC_API_BASE = os.environ.get("PUBLIC_API_BASE", "").rstrip("/")


def _normalize_origin(value: str) -> str:
    return value.strip().rstrip("/")


_ALLOWED = [
    _normalize_origin(o)
    for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",")
    if o.strip()
]
_MAX_DURATION_SEC = float(os.environ.get("MAX_DURATION_SEC", "1200" if API_ONLY else "0"))
_RATE_LIMIT = int(os.environ.get("RATE_LIMIT_PER_HOUR", "10" if API_ONLY else "0"))

_rate_limiter = RateLimiter(_RATE_LIMIT)

_SERVE_EXTS = frozenset({".mp3", ".wav", ".mp4"})

MSG_RATE_LIMIT = (
    "Bạn đã dùng hết lượt chuyển đổi trong giờ qua. Thử lại sau hoặc chạy local."
)
MSG_API_SYNC_DISABLED = (
    "API production chỉ nhận job bất đồng bộ. Gửi POST /api/jobs thay vì /api/download."
)
MSG_MP3_ONLY = "Trên cloud chỉ hỗ trợ MP3. Dùng CLI local cho WAV/MP4."


def _client_ip(handler: SimpleHTTPRequestHandler) -> str:
    forwarded = handler.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return handler.client_address[0]


def _enforce_api_item(data: dict) -> dict:
    if API_ONLY:
        fmt = (data.get("output_format") or data.get("format") or "mp3").strip().lower()
        if fmt != "mp3":
            raise ValueError(MSG_MP3_ONLY)
        data = {**data, "output_format": "mp3"}
    payload = download_wav.parse_item(data)
    if API_ONLY and _MAX_DURATION_SEC > 0:
        download_wav.check_max_duration(payload, _MAX_DURATION_SEC)
    return payload


def _process_item_dict(data: dict, handler: SimpleHTTPRequestHandler) -> dict[str, object]:
    try:
        _enforce_api_item(data)
    except ValueError as e:
        return {"ok": False, "title": str(data.get("title", "")), "error": str(e)}
    with _lock:
        result = download_wav.process_item(data, OUTPUT_DIR)
    if result.get("ok"):
        result["download_url"] = _download_url(
            handler, result["title"], result.get("format", "mp3")
        )
    return result


def _job_worker(data: dict) -> dict[str, object]:
    try:
        _enforce_api_item(data)
    except ValueError as e:
        return {"ok": False, "title": str(data.get("title", "")), "error": str(e)}
    with _lock:
        result = download_wav.process_item(data, OUTPUT_DIR)
    if result.get("ok"):
        stem = download_wav.normalize_stem(result["title"])
        ext = result.get("format", "mp3")
        if ext not in download_wav.ALLOWED_FORMATS:
            ext = "mp3"
        rel = f"/api/file/{quote(stem)}.{ext}"
        result["download_url"] = f"{PUBLIC_API_BASE}{rel}" if PUBLIC_API_BASE else rel
    return result


_job_store = JobStore(_job_worker)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def log_message(self, format: str, *args) -> None:
        if self.path.startswith("/api/"):
            super().log_message(format, *args)

    def _origin_allowed(self, origin: str | None) -> bool:
        if "*" in _ALLOWED:
            return True
        if not origin:
            return False
        return _normalize_origin(origin) in _ALLOWED

    def _apply_cors(self) -> None:
        if not self.path.startswith("/api/"):
            return
        origin = self.headers.get("Origin")
        if self._origin_allowed(origin):
            if "*" in _ALLOWED:
                self.send_header("Access-Control-Allow-Origin", "*")
            elif origin:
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

    def _check_rate_limit(self) -> bool:
        if not _rate_limiter.allow(_client_ip(self)):
            self._send_json({"ok": False, "error": MSG_RATE_LIMIT, "code": "rate_limit"}, 429)
            return False
        return True

    def _file_path_safe(self, filename: str) -> Path | None:
        name = Path(unquote(filename)).name
        suffix = Path(name).suffix.lower()
        if suffix not in _SERVE_EXTS:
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

    def _download_url(self, title: str, fmt: str = "mp3") -> str:
        return _download_url(self, title, fmt)

    def _job_public_view(self, job) -> dict[str, object]:
        base: dict[str, object] = {
            "ok": True,
            "jobId": job.id,
            "status": job.status,
        }
        if job.status == "done" and job.result:
            base.update(
                {
                    "ok": True,
                    "title": job.result.get("title"),
                    "format": job.result.get("format"),
                    "download_url": job.result.get("download_url"),
                }
            )
        if job.status == "failed":
            base["ok"] = False
            base["error"] = job.error or "Chuyển đổi thất bại"
        return base

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            deps = {
                "yt_dlp": bool(download_wav.shutil.which("yt-dlp")),
                "ffmpeg": bool(download_wav.shutil.which("ffmpeg")),
                "deno": bool(download_wav.shutil.which("deno")),
            }
            self._send_json(
                {
                    "ok": True,
                    "deps": deps,
                    "output": str(OUTPUT_DIR),
                    "api_only": API_ONLY,
                    "async_jobs": True,
                    "cors_wildcard": "*" in _ALLOWED,
                    "cors_origin_ok": self._origin_allowed(self.headers.get("Origin")),
                }
            )
            return
        if path == "/api/playlist":
            src = PROJECT_DIR / "playlist-tiec.json"
            if not src.is_file():
                self._send_json({"ok": False, "error": "playlist-tiec.json not found"}, 404)
                return
            data = json.loads(src.read_text(encoding="utf-8"))
            self._send_json({"ok": True, "items": data})
            return
        if path.startswith("/api/jobs/"):
            job_id = path.removeprefix("/api/jobs/").strip("/")
            if not job_id or "/" in job_id:
                self.send_error(404)
                return
            job = _job_store.get(job_id)
            if not job:
                self._send_json(
                    {"ok": False, "error": "Không tìm thấy job. Có thể đã hết hạn.", "code": "job_gone"},
                    404,
                )
                return
            self._send_json(self._job_public_view(job))
            return
        if path.startswith("/api/file/"):
            file_path = self._file_path_safe(path.removeprefix("/api/file/"))
            if not file_path:
                self.send_error(404)
                return
            data = file_path.read_bytes()
            self.send_response(200)
            mime = {
                ".mp3": "audio/mpeg",
                ".wav": "audio/wav",
                ".mp4": "video/mp4",
            }.get(file_path.suffix.lower(), "application/octet-stream")
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header(
                "Content-Disposition",
                f'attachment; filename="{file_path.name}"',
            )
            self.end_headers()
            self.wfile.write(data)
            return
        if API_ONLY:
            self.send_error(404)
            return
        super().do_GET()

    def do_POST(self) -> None:
        path = urlparse(self.path).path

        if path == "/api/jobs":
            if not self._check_rate_limit():
                return
            try:
                data = self._read_json()
            except json.JSONDecodeError:
                self._send_json({"ok": False, "error": "JSON không hợp lệ"}, 400)
                return
            if not isinstance(data, dict):
                self._send_json({"ok": False, "error": "Body phải là một object JSON"}, 400)
                return
            try:
                _enforce_api_item(data)
            except ValueError as e:
                self._send_json({"ok": False, "error": str(e)}, 400)
                return
            job = _job_store.create(data)
            self._send_json(
                {"ok": True, "jobId": job.id, "status": job.status},
                202,
            )
            return

        if path != "/api/download":
            self.send_error(404)
            return

        if API_ONLY:
            self._send_json({"ok": False, "error": MSG_API_SYNC_DISABLED, "code": "use_jobs"}, 410)
            return

        if not self._check_rate_limit():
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
                result = _process_item_dict(data, self)
                status = 200 if result.get("ok") else 500
                self._send_json(result, status)
                return
            self._send_json({"ok": False, "error": "body must be object or array"}, 400)


def _download_url(handler: SimpleHTTPRequestHandler, title: str, fmt: str = "mp3") -> str:
    stem = download_wav.normalize_stem(title)
    ext = fmt if fmt in download_wav.ALLOWED_FORMATS else "mp3"
    rel = f"/api/file/{quote(stem)}.{ext}"
    if PUBLIC_API_BASE:
        return f"{PUBLIC_API_BASE}{rel}"
    origin = handler.headers.get("Origin")
    if origin:
        return f"{origin.rstrip('/')}{rel}"
    host = handler.headers.get("Host", "")
    if host:
        scheme = "https" if API_ONLY else "http"
        return f"{scheme}://{host}{rel}"
    return rel


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    start_output_cleanup_thread(OUTPUT_DIR, _SERVE_EXTS)
    if output_ttl_seconds() > 0:
        print(f"Output TTL: {output_ttl_seconds() // 3600}h", flush=True)
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8765"))
    server = ThreadingHTTPServer((host, port), Handler)
    mode = "API only" if API_ONLY else "UI + API"
    print(f"Link2File ({mode}): http://{host}:{port}/", flush=True)
    if API_ONLY:
        print("Set PUBLIC_API_BASE to the public URL (e.g. Railway) for absolute download links.", flush=True)
        if _MAX_DURATION_SEC > 0:
            print(f"MAX_DURATION_SEC={int(_MAX_DURATION_SEC)}", flush=True)
        if _RATE_LIMIT > 0:
            print(f"RATE_LIMIT_PER_HOUR={_RATE_LIMIT}", flush=True)
    print("Stop with Ctrl+C", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()