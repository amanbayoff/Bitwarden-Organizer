"""Background workers so large vault processing never blocks the GUI thread."""

from __future__ import annotations

import logging
import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

log = logging.getLogger(__name__)


class WorkerSignals(QObject):
    progress = Signal(int, str)
    finished = Signal(object)
    failed = Signal(str)


class Worker(QRunnable):
    """Runs ``fn(progress=callback)`` in the global thread pool."""

    def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs
        self.signals = WorkerSignals()
        self.setAutoDelete(True)

    def run(self) -> None:  # executed in a worker thread
        try:
            result = self.fn(*self.args, progress=self._progress, **self.kwargs)
        except Exception as exc:  # noqa: BLE001 - reported to the UI
            log.warning("Background task failed: %s", type(exc).__name__)
            log.debug("%s", traceback.format_exc())
            self.signals.failed.emit(str(exc) or type(exc).__name__)
            return
        self.signals.finished.emit(result)

    def _progress(self, pct: int, text: str) -> None:
        self.signals.progress.emit(int(pct), text)


def start(worker: Worker) -> None:
    QThreadPool.globalInstance().start(worker)
