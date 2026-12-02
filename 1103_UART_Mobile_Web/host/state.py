"""Thread-safe latest-value, history, freshness, and sync state."""

from __future__ import annotations

import datetime as dt
import threading
import time
from collections import deque
from typing import Any


class SyncBusy(RuntimeError):
    """Raised while a previous time request is still awaiting confirmation."""


class TelemetryState:
    def __init__(self, history_limit: int = 180, stale_after: float = 7.0) -> None:
        self.history_limit = history_limit
        self.stale_after = stale_after
        self._lock = threading.RLock()
        self._history: deque[dict[str, Any]] = deque(maxlen=history_limit)
        self._latest: dict[str, Any] | None = None
        self._last_valid_mono: float | None = None
        self._connection = "disconnected"
        self._connection_error: str | None = None
        self._sensor_status = "unknown"
        self._sensor_error: dict[str, Any] | None = None
        self._source = "hardware"
        self._last_ack: dict[str, Any] | None = None
        self._sync_counter = 0
        self._sync: dict[str, Any] = {
            "request_id": None,
            "state": "idle",
            "message": "尚未请求校时",
            "requested_at": None,
            "confirmed_time": None,
        }

    @staticmethod
    def _clock(now: float | None = None) -> float:
        return time.monotonic() if now is None else now

    @staticmethod
    def _iso_at(mono_now: float, event_mono: float, wall_now: float) -> str:
        wall_seconds = wall_now - max(0.0, mono_now - event_mono)
        return dt.datetime.fromtimestamp(wall_seconds).astimezone().isoformat(
            timespec="seconds"
        )

    def set_connection(
        self,
        connected: bool,
        error: str | None = None,
        now: float | None = None,
    ) -> None:
        del now
        with self._lock:
            self._connection = "connected" if connected else "disconnected"
            self._connection_error = None if connected else (error or "serial disconnected")
            if not connected:
                self._sensor_status = "unknown"

    def set_source(self, source: str) -> None:
        if source not in ("hardware", "simulated"):
            raise ValueError("source must be hardware or simulated")
        with self._lock:
            self._source = source

    def apply(self, event: dict[str, Any], now: float | None = None) -> dict[str, Any]:
        current = self._clock(now)
        wall_now = time.time()
        with self._lock:
            kind = event.get("type")
            if kind == "env":
                reading = {
                    "sequence": int(event["sequence"]),
                    "temperature_x10": int(event["temperature_x10"]),
                    "humidity_x10": int(event["humidity_x10"]),
                    "temperature_c": float(event["temperature_c"]),
                    "humidity_pct": float(event["humidity_pct"]),
                    "device_time": event["device_time"].strftime("%Y-%m-%d %H:%M:%S"),
                    "received_at": self._iso_at(current, current, wall_now),
                    "source": self._source,
                }
                self._latest = reading
                self._history.append(dict(reading))
                self._last_valid_mono = current
                self._sensor_status = "ok"
                self._sensor_error = None
            elif kind == "error" and event.get("category") == "sensor":
                self._sensor_status = "error"
                self._sensor_error = {
                    "code": int(event["code"]),
                    "failures": int(event["failures"]),
                    "received_at": self._iso_at(current, current, wall_now),
                }
            elif kind == "ack":
                self._last_ack = {
                    "frame": int(event["frame"]),
                    "valid": bool(event["valid"]),
                    "received_at": self._iso_at(current, current, wall_now),
                }
            elif kind == "time":
                if self._sync["state"] in ("queued", "sent"):
                    self.complete_sync(event, now=current)
            else:
                raise ValueError(f"unsupported event: {kind!r}")
        return event

    def snapshot(self, now: float | None = None) -> dict[str, Any]:
        current = self._clock(now)
        wall_now = time.time()
        with self._lock:
            if self._last_valid_mono is None:
                age_seconds = None
                freshness = "no_data"
            else:
                age_seconds = max(0.0, current - self._last_valid_mono)
                freshness = "stale" if age_seconds > self.stale_after else "fresh"
            normal = (
                self._connection == "connected"
                and self._sensor_status == "ok"
                and freshness == "fresh"
                and self._latest is not None
            )
            latest = dict(self._latest) if self._latest is not None else None
            history = [dict(item) for item in self._history]
            sync = dict(self._sync)
            sensor_error = (
                dict(self._sensor_error) if self._sensor_error is not None else None
            )
            last_ack = dict(self._last_ack) if self._last_ack is not None else None
            return {
                "connection": self._connection,
                "connection_error": self._connection_error,
                "sensor_status": self._sensor_status,
                "sensor_error": sensor_error,
                "source": self._source,
                "latest": latest,
                "history": history,
                "history_limit": self.history_limit,
                "history_count": len(history),
                "age_seconds": None
                if age_seconds is None
                else round(age_seconds, 1),
                "freshness": freshness,
                "stale_after_seconds": self.stale_after,
                "normal": normal,
                "last_ack": last_ack,
                "sync": sync,
                "server_time": dt.datetime.fromtimestamp(wall_now)
                .astimezone()
                .isoformat(timespec="seconds"),
            }

    def begin_sync(self, now: float | None = None) -> str:
        current = self._clock(now)
        wall_now = time.time()
        with self._lock:
            if self._sync["state"] in ("queued", "sent"):
                raise SyncBusy("a time request is already pending")
            self._sync_counter += 1
            request_id = f"sync-{self._sync_counter}"
            self._sync = {
                "request_id": request_id,
                "state": "queued",
                "message": "已排队，等待开发板确认",
                "requested_at": dt.datetime.fromtimestamp(wall_now)
                .astimezone()
                .isoformat(timespec="seconds"),
                "confirmed_time": None,
            }
            del current
            return request_id

    def mark_sync_sent(self, request_id: str, now: float | None = None) -> None:
        del now
        with self._lock:
            if self._sync["request_id"] == request_id and self._sync["state"] == "queued":
                self._sync["state"] = "sent"
                self._sync["message"] = "已发送，等待 TIME 确认"

    def complete_sync(
        self, event: dict[str, Any], now: float | None = None
    ) -> None:
        del now
        with self._lock:
            if self._sync["state"] not in ("queued", "sent"):
                return
            if event.get("type") != "time":
                raise ValueError("sync completion requires a TIME event")
            if event.get("ok"):
                self._sync["state"] = "success"
                self._sync["message"] = "开发板已确认校时成功"
                self._sync["confirmed_time"] = event["device_time"].strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            else:
                self._sync["state"] = "error"
                self._sync["message"] = f"开发板拒绝校时：{event.get('reason', 'UNKNOWN')}"
                self._sync["confirmed_time"] = None

    def fail_sync(self, message: str) -> None:
        with self._lock:
            if self._sync["state"] in ("queued", "sent"):
                self._sync["state"] = "error"
                self._sync["message"] = message
