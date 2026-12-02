import threading
import time
import unittest

from host.server import SerialCoordinator
from host.state import TelemetryState


def wait_until(predicate, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


class FakeSerial:
    def __init__(self):
        self._buffer = bytearray()
        self._lock = threading.Lock()
        self.writes = []
        self.closed = False
        self.raise_on_read = False

    @property
    def in_waiting(self):
        with self._lock:
            return max(1, len(self._buffer))

    def reset_input_buffer(self):
        with self._lock:
            self._buffer.clear()

    def feed(self, data):
        with self._lock:
            self._buffer.extend(data)

    def read(self, size):
        if self.raise_on_read:
            self.raise_on_read = False
            raise OSError("usb removed")
        with self._lock:
            if not self._buffer:
                time.sleep(0.01)
                return b""
            count = min(size, len(self._buffer))
            result = bytes(self._buffer[:count])
            del self._buffer[:count]
            return result

    def write(self, data):
        payload = bytes(data)
        self.writes.append(payload)
        if len(payload) == 7 and payload != b"\xff" * 7:
            self.feed(
                b"ACK,1,VALID\r\n"
                b"TIME,OK,2026-12-01 13:02:22\r\n"
            )
        return len(payload)

    def flush(self):
        return None

    def close(self):
        self.closed = True


class SerialCoordinatorTests(unittest.TestCase):
    def test_worker_resynchronizes_reports_env_and_confirms_time(self):
        state = TelemetryState()
        device = FakeSerial()
        coordinator = SerialCoordinator(
            "COM_TEST",
            115200,
            state,
            serial_factory=lambda: device,
            reconnect_delay=0.02,
            sync_timeout=0.5,
        )
        thread = threading.Thread(target=coordinator.run, daemon=True)
        thread.start()
        try:
            self.assertTrue(wait_until(coordinator.is_connected))
            device.feed(
                b"ENV,4,235,620,OK,2026-12-01 13:02:22\r\n"
            )
            self.assertTrue(
                wait_until(lambda: state.snapshot()["latest"] is not None)
            )
            request_id = coordinator.queue_time_sync()
            self.assertTrue(
                wait_until(
                    lambda: state.snapshot()["sync"]["state"] == "success"
                )
            )

            self.assertEqual(device.writes[0], b"\xff" * 7)
            self.assertEqual(len(device.writes[1]), 7)
            self.assertNotEqual(device.writes[1], b"\xff" * 7)
            self.assertEqual(
                state.snapshot()["sync"]["request_id"], request_id
            )
        finally:
            coordinator.stop()
            thread.join(timeout=2)

    def test_worker_marks_disconnect_and_reconnects_same_port(self):
        state = TelemetryState()
        devices = [FakeSerial(), FakeSerial()]
        factory_calls = 0

        def factory():
            nonlocal factory_calls
            device = devices[min(factory_calls, len(devices) - 1)]
            factory_calls += 1
            return device

        coordinator = SerialCoordinator(
            "COM_TEST",
            115200,
            state,
            serial_factory=factory,
            reconnect_delay=0.02,
            sync_timeout=0.5,
        )
        thread = threading.Thread(target=coordinator.run, daemon=True)
        thread.start()
        try:
            self.assertTrue(wait_until(coordinator.is_connected))
            devices[0].raise_on_read = True
            self.assertTrue(
                wait_until(
                    lambda: state.snapshot()["connection"] == "disconnected"
                )
            )
            self.assertTrue(
                wait_until(
                    lambda: factory_calls >= 2 and coordinator.is_connected()
                )
            )
            self.assertTrue(devices[0].closed)
        finally:
            coordinator.stop()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
