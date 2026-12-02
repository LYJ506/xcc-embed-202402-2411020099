import contextlib
import io
import unittest
from unittest import mock

from host import server as server_module


class CliShutdownTests(unittest.TestCase):
    def test_keyboard_interrupt_closes_listener_without_calling_shutdown(self):
        class FakeServer:
            def __init__(self):
                self.shutdown_calls = 0
                self.closed = False

            def serve_forever(self):
                raise KeyboardInterrupt

            def shutdown(self):
                self.shutdown_calls += 1

            def server_close(self):
                self.closed = True

        class FakeGateway:
            def __init__(self):
                self.stopped = False

            def stop(self):
                self.stopped = True

            def run(self):
                return None

        class FakeThread:
            def __init__(self, *args, **kwargs):
                self.args = args
                self.kwargs = kwargs

            def start(self):
                return None

            def join(self, timeout=None):
                return None

        fake_server = FakeServer()
        fake_gateway = FakeGateway()
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(server_module, "TelemetryState"))
            stack.enter_context(
                mock.patch.object(
                    server_module,
                    "create_app",
                    return_value=fake_server,
                )
            )
            stack.enter_context(
                mock.patch(
                    "host.simulator.SimulatorGateway",
                    return_value=fake_gateway,
                )
            )
            stack.enter_context(
                mock.patch.object(server_module.threading, "Thread", FakeThread)
            )
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            result = server_module.main(
                ["--simulator", "--http-port", "18777"]
            )

        self.assertEqual(result, 0)
        self.assertTrue(fake_server.closed)
        self.assertEqual(fake_server.shutdown_calls, 0)
        self.assertTrue(fake_gateway.stopped)


if __name__ == "__main__":
    unittest.main()
