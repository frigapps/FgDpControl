"""Sequential background HID worker thread for non-blocking PyQt5 UI."""
from __future__ import annotations

import queue
import threading
from typing import Any, Callable

from PyQt5.QtCore import QThread, pyqtSignal


class HidWorker(QThread):
    job_started = pyqtSignal(str)
    job_progress = pyqtSignal(int, int, str)
    job_finished = pyqtSignal(str, bool, object)
    log_line = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._queue: queue.Queue[tuple[str, Callable[[Callable[[int, int, str], None], threading.Event], Any]] | None] = queue.Queue()
        self._cancel_event = threading.Event()
        self._running = True
        self._busy = False

    def is_busy(self) -> bool:
        return self._busy or not self._queue.empty()

    def submit(
        self,
        name: str,
        fn: Callable[[Callable[[int, int, str], None], threading.Event], Any],
    ) -> None:
        self._queue.put((name, fn))

    def cancel_current(self) -> None:
        self._cancel_event.set()

    def stop(self) -> None:
        self._running = False
        self._cancel_event.set()
        self._queue.put(None)
        self.wait(3000)

    def run(self) -> None:
        while self._running:
            item = self._queue.get()
            if item is None:
                break
            name, fn = item
            self._cancel_event.clear()
            self._busy = True
            self.job_started.emit(name)

            def _progress(cur: int, total: int, text: str = "") -> None:
                self.job_progress.emit(cur, total, text)

            try:
                result = fn(_progress, self._cancel_event)
                self.job_finished.emit(name, True, result)
            except Exception as exc:
                self.log_line.emit(f"Ошибка [{name}]: {exc}")
                self.job_finished.emit(name, False, str(exc))
            finally:
                self._busy = False
