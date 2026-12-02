#!/usr/bin/env python3
"""Inspect serial lines or send one seven-byte time packet."""

from __future__ import annotations

import argparse
import datetime as dt
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from host.protocol import (  # noqa: E402
    LineAssembler,
    ProtocolError,
    encode_time_packet,
    parse_business_line,
    probe_packet,
)


def open_serial(port: str, baud: int):
    try:
        import serial
    except ImportError as exc:
        raise SystemExit(
            "缺少 pyserial，请执行：python -m pip install -r host/requirements.txt"
        ) from exc
    return serial.Serial(port, baud, timeout=0.2, write_timeout=1)


def list_ports() -> int:
    try:
        from serial.tools import list_ports as ports
    except ImportError as exc:
        raise SystemExit(
            "缺少 pyserial，请执行：python -m pip install -r host/requirements.txt"
        ) from exc
    for item in ports.comports():
        print(f"{item.device}\t{item.description}")
    return 0


def monitor(port: str, baud: int) -> int:
    assembler = LineAssembler()
    print(f"监听 {port}，Ctrl+C 结束。运行 HTTP 上位机时必须先关闭本工具。")
    with open_serial(port, baud) as connection:
        while True:
            data = connection.read(max(1, connection.in_waiting))
            for line in assembler.feed(data):
                try:
                    event = parse_business_line(line)
                except ProtocolError:
                    print(f"RAW  {line}")
                else:
                    print(f"{dt.datetime.now():%H:%M:%S}  {event}")


def build_sender() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="SmartEnvLab 串口协议工具")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="列出串口")

    watch = sub.add_parser("monitor", help="监视 ENV/ERR/ACK/TIME 文本行")
    watch.add_argument("--port", required=True)
    watch.add_argument("--baud", type=int, default=115200)

    send = sub.add_parser("set-time", help="7 个 0xFF 重同步后发送本机时间")
    send.add_argument("--port", required=True)
    send.add_argument("--baud", type=int, default=115200)
    send.add_argument("--dry-run", action="store_true")
    send.add_argument(
        "--invalid-demo",
        action="store_true",
        help="发送 2026-02-30 作为 T6 可复现非法日期",
    )
    return parser


def set_time(args: argparse.Namespace) -> int:
    if args.invalid_demo:
        packet = bytes((26, 2, 30, 1, 12, 0, 0))
    else:
        packet = encode_time_packet(dt.datetime.now())
    print("PROBE", probe_packet().hex(" ").upper())
    print("DATE ", packet.hex(" ").upper())
    if args.dry_run:
        return 0
    with open_serial(args.port, args.baud) as connection:
        connection.reset_input_buffer()
        connection.write(probe_packet())
        connection.flush()
        time.sleep(0.05)
        connection.write(packet)
        connection.flush()
        deadline = time.monotonic() + 2.0
        assembler = LineAssembler()
        while time.monotonic() < deadline:
            data = connection.read(max(1, connection.in_waiting))
            for line in assembler.feed(data):
                print("RX   ", line)
                if line.startswith("TIME,"):
                    return 0 if line.startswith("TIME,OK,") else 1
    print("未收到 TIME 结果；HTTP 202 也不能代替该确认。")
    return 1


def main() -> int:
    parser = build_sender()
    args = parser.parse_args()
    if args.command == "list":
        return list_ports()
    if args.command == "monitor":
        return monitor(args.port, args.baud)
    if args.command == "set-time":
        return set_time(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
