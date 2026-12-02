import json
import threading
import unittest
import urllib.error
import urllib.request

from host.server import GatewayBusy, GatewayOffline, create_app
from host.state import TelemetryState


class FakeGateway:
    def __init__(self, state):
        self.state = state
        self.connected = True
        self.queue_calls = 0
        self.open_calls = 0
        self.last_error = None

    def is_connected(self):
        return self.connected

    def queue_time_sync(self):
        if not self.connected:
            raise GatewayOffline("serial disconnected")
        request_id = self.state.begin_sync()
        self.queue_calls += 1
        return request_id


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.state = TelemetryState()
        self.state.set_connection(True)
        self.gateway = FakeGateway(self.state)
        self.server = create_app(
            self.state, self.gateway, host="127.0.0.1", port=0
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def get_json(self, path):
        with urllib.request.urlopen(self.base_url + path, timeout=2) as response:
            return response.status, dict(response.headers), json.load(response)

    def post_json(self, path):
        request = urllib.request.Request(
            self.base_url + path, data=b"", method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=2) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.load(exc)
            finally:
                exc.close()

    def test_status_is_not_cached_and_contains_state_fields(self):
        status, headers, body = self.get_json("/api/status")

        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Cache-Control"), "no-store")
        self.assertIn("latest", body)
        self.assertIn("freshness", body)
        self.assertIn("history", body)
        self.assertIn("sync", body)

    def test_time_post_returns_202_for_queued_request(self):
        status, body = self.post_json("/api/time")

        self.assertEqual(status, 202)
        self.assertEqual(body["state"], "queued")
        self.assertTrue(body["request_id"].startswith("sync-"))
        self.assertEqual(self.gateway.queue_calls, 1)

    def test_time_post_returns_409_when_one_request_is_pending(self):
        self.assertEqual(self.post_json("/api/time")[0], 202)
        status, body = self.post_json("/api/time")

        self.assertEqual(status, 409)
        self.assertEqual(body["error"], "busy")

    def test_time_post_returns_503_when_serial_is_offline(self):
        self.gateway.connected = False
        self.state.set_connection(False)
        status, body = self.post_json("/api/time")

        self.assertEqual(status, 503)
        self.assertEqual(body["error"], "offline")

    def test_http_requests_never_open_serial(self):
        self.get_json("/api/status")
        self.post_json("/api/time")
        self.assertEqual(self.gateway.open_calls, 0)

    def test_root_serves_embedded_local_page(self):
        with urllib.request.urlopen(self.base_url + "/", timeout=2) as response:
            page = response.read().decode("utf-8")

        self.assertEqual(response.status, 200)
        self.assertIn("环境温度", page)
        self.assertIn("使用上位机时间校准开发板", page)
        self.assertNotIn("https://cdn", page)


if __name__ == "__main__":
    unittest.main()
