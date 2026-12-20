"""Optional background queue for pure compute (does not touch host state)."""

from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Optional


@dataclass
class WorkItem:
    fn: Callable[[], None]
    label: str = ""
    created_at: float = field(default_factory=time.monotonic)


class SafeBackgroundQueue:
    """
    Thread-pool style queue for *pure* computation.

    WARNING: callbacks must NOT mutate host/game state.
    Use only for analysis, path precompute copies, hashing, etc.
    Results should be published back via a main-thread enqueue if needed.
    """

    def __init__(self, workers: int = 1, maxsize: int = 128) -> None:
        self._q: queue.Queue = queue.Queue(maxsize=maxsize)
        self._workers: list[threading.Thread] = []
        self._stop = threading.Event()
        self._started = False
        self._worker_count = max(1, workers)

    def start(self) -> None:
        if self._started:
            return
        self._stop.clear()
        for i in range(self._worker_count):
            t = threading.Thread(target=self._loop, name=f"SafeBG-{i}", daemon=True)
            t.start()
            self._workers.append(t)
        self._started = True

    def stop(self, wait: bool = False) -> None:
        self._stop.set()
        if wait:
            for t in self._workers:
                t.join(timeout=1.0)
        self._workers.clear()
        self._started = False

    def submit(self, fn: Callable[[], None], label: str = "") -> bool:
        if not self._started:
            self.start()
        try:
            self._q.put_nowait(WorkItem(fn=fn, label=label))
            return True
        except queue.Full:
            return False

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                item: WorkItem = self._q.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                item.fn()
            except Exception:
                pass
            finally:
                self._q.task_done()

    @property
    def pending(self) -> int:
        return self._q.qsize()
