"""Serial-to-HTTP gateway for the STM32 smart environment laboratory."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import queue
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from host.protocol import (
    LineAssembler,
    ProtocolError,
    encode_time_packet,
    parse_business_line,
    probe_packet,
)
from host.state import SyncBusy, TelemetryState


class GatewayOffline(RuntimeError):
    """Raised when the serial worker is not connected."""


class GatewayBusy(RuntimeError):
    """Raised when another time request is still pending."""


class SerialCoordinator:
    """Own the only serial handle and exchange time packets with one worker."""

    def __init__(
        self,
        port: str,
        baud: int,
        state: TelemetryState,
        serial_factory: Any = None,
        reconnect_delay: float = 2.0,
        sync_timeout: float = 3.0,
    ) -> None:
        self.port = port
        self.baud = baud
        self.state = state
        self._serial_factory = serial_factory
        self.reconnect_delay = reconnect_delay
        self.sync_timeout = sync_timeout
        self._connected = False
        self._connected_lock = threading.Lock()
        self._sync_requests: queue.Queue[str] = queue.Queue(maxsize=1)
        self._stop = threading.Event()

    def is_connected(self) -> bool:
        with self._connected_lock:
            return self._connected

    def _set_connected(self, connected: bool, error: str | None = None) -> None:
        with self._connected_lock:
            self._connected = connected
        self.state.set_connection(connected, error=error)

    def queue_time_sync(self) -> str:
        if not self.is_connected():
            raise GatewayOffline("serial port is not connected")
        try:
            request_id = self.state.begin_sync()
        except SyncBusy as exc:
            raise GatewayBusy(str(exc)) from exc
        try:
            self._sync_requests.put_nowait(request_id)
        except queue.Full:
            self.state.fail_sync("串口忙，请稍后重试")
            raise GatewayBusy("time request queue is full")
        return request_id

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        serial_error = OSError
        if self._serial_factory is None:
            import serial

            serial_error = serial.SerialException

            def open_serial() -> Any:
                return serial.Serial(
                    self.port,
                    self.baud,
                    timeout=0.1,
                    write_timeout=1.0,
                )

        else:
            open_serial = self._serial_factory

        assembler = LineAssembler()
        serial_port = None
        next_open = 0.0
        pending_request: str | None = None
        pending_deadline = 0.0

        while not self._stop.is_set():
            if (
                pending_request is not None
                and time.monotonic() >= pending_deadline
            ):
                self.state.fail_sync("等待开发板 TIME 确认超时")
                pending_request = None

            if serial_port is None:
                if time.monotonic() >= next_open:
                    try:
                        serial_port = open_serial()
                        serial_port.reset_input_buffer()
                        assembler = LineAssembler()
                        self._set_connected(True)
                    except (OSError, serial_error) as exc:
                        self._set_connected(False, f"{self.port}: {exc}")
                        next_open = time.monotonic() + self.reconnect_delay
                        time.sleep(0.1)
                else:
                    time.sleep(0.1)
                continue

            try:
                request_id = self._sync_requests.get_nowait()
            except queue.Empty:
                request_id = None

            if request_id is not None:
                now = dt.datetime.now()
                try:
                    serial_port.write(probe_packet())
                    serial_port.flush()
                    time.sleep(0.05)
                    serial_port.write(encode_time_packet(now))
                    serial_port.flush()
                    self.state.mark_sync_sent(request_id)
                    pending_request = request_id
                    pending_deadline = time.monotonic() + self.sync_timeout
                except (OSError, serial_error) as exc:
                    self.state.fail_sync(f"校时发送失败：{exc}")
                    serial_port.close()
                    serial_port = None
                    self._set_connected(False, f"{self.port}: {exc}")
                    pending_request = None
                    next_open = time.monotonic() + self.reconnect_delay
                    continue

            try:
                data = serial_port.read(
                    max(1, min(512, getattr(serial_port, "in_waiting", 1)))
                )
            except (OSError, serial_error) as exc:
                self.state.fail_sync(f"串口读取中断：{exc}")
                serial_port.close()
                serial_port = None
                self._set_connected(False, f"{self.port}: {exc}")
                pending_request = None
                next_open = time.monotonic() + self.reconnect_delay
                continue

            if not data:
                continue
            for line in assembler.feed(data):
                try:
                    event = parse_business_line(line)
                except ProtocolError:
                    continue
                try:
                    self.state.apply(event)
                except (KeyError, TypeError, ValueError):
                    continue
                if event["type"] == "time":
                    pending_request = None

        if serial_port is not None:
            serial_port.close()
        self._set_connected(False, "serial worker stopped")


class _RequestHandler(BaseHTTPRequestHandler):
    server_version = "SmartEnvLab/1.0"

    def _json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            body = self.server.page_bytes  # type: ignore[attr-defined]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/api/status":
            self._json(200, self.server.state.snapshot())  # type: ignore[attr-defined]
            return
        if self.path == "/api/health":
            self._json(200, {"ok": True})
            return
        self._json(404, {"error": "not_found"})

    def do_POST(self) -> None:
        if self.path != "/api/time":
            self._json(404, {"error": "not_found"})
            return
        gateway = self.server.gateway  # type: ignore[attr-defined]
        try:
            request_id = gateway.queue_time_sync()
        except GatewayOffline as exc:
            self._json(503, {"error": "offline", "message": str(exc)})
        except (GatewayBusy, SyncBusy) as exc:
            self._json(409, {"error": "busy", "message": str(exc)})
        else:
            self._json(
                202,
                {
                    "state": "queued",
                    "request_id": request_id,
                    "message": "已排队，等待开发板 TIME 确认",
                },
            )

    def log_message(self, format_string: str, *args: object) -> None:
        return


def create_app(
    state: TelemetryState,
    gateway: Any,
    host: str = "0.0.0.0",
    port: int = 8765,
) -> ThreadingHTTPServer:
    page_path = Path(__file__).with_name("index.html")
    page_bytes = page_path.read_bytes()
    server = ThreadingHTTPServer((host, port), _RequestHandler)
    server.daemon_threads = True
    server.state = state  # type: ignore[attr-defined]
    server.gateway = gateway  # type: ignore[attr-defined]
    server.page_bytes = page_bytes  # type: ignore[attr-defined]
    return server


def advertised_ipv4_addresses() -> list[str]:
    addresses: set[str] = set()
    try:
        for result in socket.getaddrinfo(
            socket.gethostname(), None, family=socket.AF_INET
        ):
            address = result[4][0]
            if not address.startswith("127."):
                addresses.add(address)
    except OSError:
        pass
    return sorted(addresses)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="STM32 DHT11 串口到 HTTP 网关"
    )
    parser.add_argument("--port", help="串口名，例如 COM5")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--http-port", type=int, default=8765)
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument(
        "--list-ports", action="store_true", help="列出可用串口后退出"
    )
    parser.add_argument(
        "--simulator",
        action="store_true",
        help="使用明确标注的确定性模拟数据（不能代替实板验收）",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.list_ports:
        try:
            from serial.tools import list_ports
        except ImportError:
            print("请先安装 pyserial：python -m pip install -r host/requirements.txt")
            return 2
        for item in list_ports.comports():
            print(f"{item.device}\t{item.description}")
        return 0
    if not args.simulator and not args.port:
        print("必须指定 --port COMx；用 --list-ports 查找端口。")
        return 2
    if not args.simulator:
        try:
            import serial  # noqa: F401
        except ImportError:
            print("缺少 pyserial，请执行：python -m pip install -r host/requirements.txt")
            return 2

    state = TelemetryState()
    if args.simulator:
        from host.simulator import SimulatorGateway

        gateway = SimulatorGateway(state)
    else:
        gateway = SerialCoordinator(args.port, args.baud, state)

    server = create_app(
        state, gateway, host=args.bind, port=args.http_port
    )
    worker = threading.Thread(target=gateway.run, daemon=True)
    worker.start()
    print(
        f"SmartEnvLab local: http://127.0.0.1:{args.http_port}  "
        f"source={'SIMULATED' if args.simulator else args.port}"
    )
    for address in advertised_ipv4_addresses():
        print(f"SmartEnvLab WLAN/LAN: http://{address}:{args.http_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        gateway.stop()
        server.server_close()
        worker.join(timeout=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
