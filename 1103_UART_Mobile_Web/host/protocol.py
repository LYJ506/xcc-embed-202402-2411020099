"""Parsing and encoding for the text business protocol."""

from __future__ import annotations

import datetime as dt
from typing import Any


class ProtocolError(ValueError):
    """Raised when a line or field is not part of the supported protocol."""


def _parse_int(value: str, name: str, minimum: int | None = None,
               maximum: int | None = None) -> int:
    try:
        parsed = int(value, 10)
    except ValueError as exc:
        raise ProtocolError(f"{name} is not an integer") from exc
    if minimum is not None and parsed < minimum:
        raise ProtocolError(f"{name} is below range")
    if maximum is not None and parsed > maximum:
        raise ProtocolError(f"{name} is above range")
    return parsed


def _parse_device_time(value: str) -> dt.datetime:
    try:
        parsed = dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise ProtocolError("invalid device date or time") from exc
    if not 2000 <= parsed.year <= 2099:
        raise ProtocolError("device year is outside 2000-2099")
    return parsed


def parse_business_line(line: str) -> dict[str, Any]:
    """Parse one complete line emitted by the STM32 firmware."""

    text = line.strip("\r\n")
    fields = text.split(",")
    prefix = fields[0] if fields else ""

    if prefix == "ENV" and len(fields) == 6:
        sequence = _parse_int(fields[1], "sequence", 0)
        temperature_x10 = _parse_int(fields[2], "temperature", -500, 800)
        humidity_x10 = _parse_int(fields[3], "humidity", 0, 1000)
        if fields[4] != "OK":
            raise ProtocolError("ENV status must be OK")
        return {
            "type": "env",
            "sequence": sequence,
            "temperature_x10": temperature_x10,
            "humidity_x10": humidity_x10,
            "temperature_c": temperature_x10 / 10.0,
            "humidity_pct": humidity_x10 / 10.0,
            "sensor_status": "ok",
            "device_time": _parse_device_time(fields[5]),
        }

    if prefix == "ERR" and len(fields) == 4 and fields[1] == "SENSOR":
        return {
            "type": "error",
            "category": "sensor",
            "code": _parse_int(fields[2], "sensor code", 1, 9),
            "failures": _parse_int(fields[3], "failure count", 0),
        }

    if prefix == "ACK" and len(fields) == 3:
        valid_text = fields[2]
        if valid_text not in ("VALID", "INVALID"):
            raise ProtocolError("ACK validity must be VALID or INVALID")
        return {
            "type": "ack",
            "frame": _parse_int(fields[1], "frame", 0),
            "valid": valid_text == "VALID",
        }

    if prefix == "TIME" and len(fields) in (3, 4):
        ok = fields[1] == "OK"
        if not ok and fields[1] != "ERR":
            raise ProtocolError("TIME result must be OK or ERR")
        if ok and len(fields) != 3:
            raise ProtocolError("successful TIME has one timestamp field")
        if not ok and len(fields) != 4:
            raise ProtocolError("failed TIME requires a reason")
        return {
            "type": "time",
            "ok": ok,
            "reason": None if ok else fields[2],
            "device_time": _parse_device_time(fields[-1]),
        }

    raise ProtocolError(f"unsupported protocol line: {text!r}")


def encode_time_packet(now: dt.datetime) -> bytes:
    """Encode the unchanged seven-byte, headerless downlink packet."""

    if not 2000 <= now.year <= 2099:
        raise ProtocolError("time packet supports years 2000-2099")
    return bytes(
        (
            now.year - 2000,
            now.month,
            now.day,
            now.isoweekday(),
            now.hour,
            now.minute,
            now.second,
        )
    )


def probe_packet() -> bytes:
    """Send the invalid-in-packet sentinel before an actual time packet."""

    return b"\xff" * 7


class LineAssembler:
    """Reassemble CR/LF-terminated ASCII lines from arbitrary serial chunks."""

    def __init__(self, max_line: int = 512) -> None:
        if max_line < 8:
            raise ValueError("max_line must be at least 8")
        self.max_line = max_line
        self._buffer = bytearray()
        self._discarding = False

    def feed(self, data: bytes) -> list[str]:
        lines: list[str] = []
        for byte in data:
            if byte == 0x0A:
                if not self._discarding:
                    raw = bytes(self._buffer).rstrip(b"\r")
                    if raw:
                        lines.append(raw.decode("ascii", errors="replace"))
                self._buffer.clear()
                self._discarding = False
            elif self._discarding:
                continue
            elif len(self._buffer) >= self.max_line:
                self._buffer.clear()
                self._discarding = True
            else:
                self._buffer.append(byte)
        return lines
