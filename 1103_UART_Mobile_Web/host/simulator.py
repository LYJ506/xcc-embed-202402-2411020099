"""Deterministic, clearly labelled data source for software-only testing."""

from __future__ import annotations

import datetime as dt
import threading
import time
from typing import Any

from host.state import SyncBusy, TelemetryState


def make_simulated_event(sequence: int, started_at: dt.datetime) -> dict[str, Any]:
    if sequence < 1:
        raise ValueError("sequence must be positive")
    temperature_x10 = 215 + (sequence * 7) % 27
    humidity_x10 = 580 + (sequence * 13) % 45
    device_time = started_at + dt.timedelta(seconds=sequence)
    line = (
        f"ENV,{sequence},{temperature_x10},{humidity_x10},OK,"
        f"{device_time.strftime('%Y-%m-%d %H:%M:%S')}"
    )
    from host.protocol import parse_business_line

    return parse_business_line(line)


class SimulatorGateway:
    def __init__(self, state: TelemetryState, period: float = 1.0) -> None:
        self.state = state
        self.period = period
        self._active = False
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._pending: tuple[str, float] | None = None

    def set_active(self, active: bool) -> None:
        with self._lock:
            self._active = active
        self.state.set_source("simulated")
        self.state.set_connection(active, error=None if active else "simulator stopped")

    def is_connected(self) -> bool:
        with self._lock:
            return self._active

    def queue_time_sync(self) -> str:
        from host.server import GatewayBusy, GatewayOffline

        if not self.is_connected():
            raise GatewayOffline("simulator is not running")
        try:
            request_id = self.state.begin_sync()
        except SyncBusy as exc:
            raise GatewayBusy(str(exc)) from exc
        self.state.mark_sync_sent(request_id)
        with self._lock:
            self._pending = (request_id, time.monotonic() + 0.25)
        return request_id

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        self.set_active(True)
        started_at = dt.datetime.now().replace(microsecond=0)
        sequence = 0
        while not self._stop.is_set():
            sequence += 1
            self.state.apply(make_simulated_event(sequence, started_at))
            with self._lock:
                pending = self._pending
                if pending is not None and time.monotonic() >= pending[1]:
                    self._pending = None
                else:
                    pending = None
            if pending is not None:
                self.state.complete_sync(
                    {
                        "type": "time",
                        "ok": True,
                        "reason": None,
                        "device_time": dt.datetime.now().replace(microsecond=0),
                    }
                )
            self._stop.wait(self.period)
        with self._lock:
            self._active = False
        self.state.set_connection(False, "simulator stopped")
