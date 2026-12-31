"""Production helpers: jobs queue, rate limit, output TTL cleanup."""

from __future__ import annotations

import os
import threading
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal

JobStatus = Literal["pending", "running", "done", "failed"]


@dataclass
class Job:
    id: str
    status: JobStatus = "pending"
    error: str | None = None
    result: dict[str, Any] | None = None
    created_at: float = field(default_factory=time.time)
    finished_at: float | None = None


class JobStore:
    def __init__(self, worker: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
        self._worker = worker
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._process_lock = threading.Lock()

    def create(self, payload: dict[str, Any]) -> Job:
        job_id = uuid.uuid4().hex
        job = Job(id=job_id)
        with self._lock:
            self._jobs[job_id] = job
        threading.Thread(target=self._run, args=(job_id, payload), daemon=True).start()
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def _run(self, job_id: str, payload: dict[str, Any]) -> None:
        with self._process_lock:
            self._set_status(job_id, "running")
            try:
                result = self._worker(payload)
                if result.get("ok"):
                    self._finish(job_id, "done", result=result)
                else:
                    self._finish(job_id, "failed", error=result.get("error") or "Chuyển đổi thất bại")
            except Exception as e:
                self._finish(job_id, "failed", error=str(e))

    def _set_status(self, job_id: str, status: JobStatus) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.status = status

    def _finish(
        self,
        job_id: str,
        status: Literal["done", "failed"],
        *,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job.status = status
            job.result = result
            job.error = error
            job.finished_at = time.time()

    def prune_old(self, max_age_sec: float) -> None:
        cutoff = time.time() - max_age_sec
        with self._lock:
            stale = [jid for jid, j in self._jobs.items() if j.created_at < cutoff]
            for jid in stale:
                del self._jobs[jid]


class RateLimiter:
    def __init__(self, max_per_hour: int) -> None:
        self.max_per_hour = max(0, max_per_hour)
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        if self.max_per_hour <= 0:
            return True
        now = time.time()
        window_start = now - 3600.0
        with self._lock:
            hits = [t for t in self._hits[key] if t > window_start]
            if len(hits) >= self.max_per_hour:
                self._hits[key] = hits
                return False
            hits.append(now)
            self._hits[key] = hits
            return True


def output_ttl_seconds() -> int:
    hours = float(os.environ.get("OUTPUT_TTL_HOURS", "24"))
    if hours <= 0:
        return 0
    return int(hours * 3600)


def cleanup_output_dir(output_dir: Path, ttl_sec: int, serve_exts: frozenset[str]) -> int:
    if ttl_sec <= 0 or not output_dir.is_dir():
        return 0
    cutoff = time.time() - ttl_sec
    removed = 0
    for path in output_dir.iterdir():
        if not path.is_file():
            continue
        if path.suffix.lower() not in serve_exts:
            continue
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
                removed += 1
        except OSError:
            pass
    return removed


def start_output_cleanup_thread(output_dir: Path, serve_exts: frozenset[str]) -> None:
    ttl = output_ttl_seconds()
    if ttl <= 0:
        return

    def loop() -> None:
        while True:
            time.sleep(min(3600, ttl))
            cleanup_output_dir(output_dir, ttl, serve_exts)

    threading.Thread(target=loop, daemon=True).start()