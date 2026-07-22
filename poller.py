"""Background poller that refreshes the USD/CLP rate on an interval.

Uses a plain loop gated on a `threading.Event` so shutdown is clean (unlike the
old code's unbounded-recursion `run()`). Subscribers register a callback that is
invoked with each new `RateSnapshot`. Fetch failures are logged and skipped so
the display keeps showing the last known good value instead of crashing.
"""

import logging
import threading
from typing import Callable, List, Optional

from rate_source import RateFetchError, RateSnapshot, get_usd_clp

logger = logging.getLogger(__name__)

Subscriber = Callable[[RateSnapshot], None]


class RatePoller:
    def __init__(self, interval_seconds: float = 30.0, fetch=get_usd_clp):
        self.interval_seconds = interval_seconds
        self._fetch = fetch
        self._subscribers: List[Subscriber] = []
        self._latest: Optional[RateSnapshot] = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def subscribe(self, callback: Subscriber) -> None:
        """Register a callback fired with each successful new snapshot."""
        self._subscribers.append(callback)

    def get_latest(self) -> Optional[RateSnapshot]:
        with self._lock:
            return self._latest

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="RatePoller", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            self._poll_once()
            # Wait for the interval, but wake immediately if asked to stop.
            self._stop.wait(self.interval_seconds)

    def _poll_once(self) -> None:
        try:
            snapshot = self._fetch()
        except RateFetchError as exc:
            logger.warning("Rate fetch failed, keeping last value: %s", exc)
            return
        with self._lock:
            self._latest = snapshot
        for callback in self._subscribers:
            try:
                callback(snapshot)
            except Exception:  # noqa: BLE001 - a bad subscriber must not kill the poller
                logger.exception("Subscriber callback raised")
