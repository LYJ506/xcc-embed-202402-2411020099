import datetime as dt
import unittest

from host.state import SyncBusy, TelemetryState


def env_event(sequence, temperature_x10=235, humidity_x10=620):
    return {
        "type": "env",
        "sequence": sequence,
        "temperature_x10": temperature_x10,
        "humidity_x10": humidity_x10,
        "temperature_c": temperature_x10 / 10.0,
        "humidity_pct": humidity_x10 / 10.0,
        "sensor_status": "ok",
        "device_time": dt.datetime(2026, 12, 1, 13, 2, 22),
    }


class TelemetryStateTests(unittest.TestCase):
    def setUp(self):
        self.state = TelemetryState()
        self.state.set_connection(True, now=100.0)

    def test_env_updates_latest_reading_and_receive_time(self):
        self.state.apply(env_event(10), now=100.0)
        snapshot = self.state.snapshot(now=102.0)

        self.assertEqual(snapshot["latest"]["sequence"], 10)
        self.assertAlmostEqual(snapshot["latest"]["temperature_c"], 23.5)
        self.assertEqual(snapshot["age_seconds"], 2.0)
        self.assertEqual(snapshot["freshness"], "fresh")
        self.assertTrue(snapshot["normal"])

    def test_history_keeps_only_latest_180_samples(self):
        for sequence in range(1, 182):
            self.state.apply(env_event(sequence), now=100.0 + sequence)

        snapshot = self.state.snapshot(now=300.0)
        self.assertEqual(len(snapshot["history"]), 180)
        self.assertEqual(snapshot["history"][0]["sequence"], 2)
        self.assertEqual(snapshot["history"][-1]["sequence"], 181)

    def test_sensor_error_retains_last_valid_values_and_marks_abnormal(self):
        self.state.apply(env_event(10), now=100.0)
        self.state.apply(
            {"type": "error", "category": "sensor", "code": 3, "failures": 4},
            now=102.0,
        )
        snapshot = self.state.snapshot(now=103.0)

        self.assertEqual(snapshot["latest"]["sequence"], 10)
        self.assertAlmostEqual(snapshot["latest"]["temperature_c"], 23.5)
        self.assertEqual(snapshot["sensor_status"], "error")
        self.assertEqual(snapshot["sensor_error"]["code"], 3)
        self.assertFalse(snapshot["normal"])

    def test_seven_seconds_is_fresh_but_longer_is_stale(self):
        self.state.apply(env_event(10), now=100.0)

        self.assertEqual(self.state.snapshot(now=107.0)["freshness"], "fresh")
        self.assertEqual(self.state.snapshot(now=107.001)["freshness"], "stale")

    def test_disconnect_never_reports_normal(self):
        self.state.apply(env_event(10), now=100.0)
        self.state.set_connection(False, error="device not present", now=101.0)
        snapshot = self.state.snapshot(now=101.0)

        self.assertEqual(snapshot["connection"], "disconnected")
        self.assertFalse(snapshot["normal"])
        self.assertEqual(snapshot["latest"]["sequence"], 10)

    def test_only_successful_time_event_confirms_sync(self):
        request_id = self.state.begin_sync(now=100.0)
        with self.assertRaises(SyncBusy):
            self.state.begin_sync(now=101.0)

        self.state.mark_sync_sent(request_id, now=101.0)
        rejected = {
            "type": "time",
            "ok": False,
            "reason": "INVALID_DATE",
            "device_time": dt.datetime(2022, 5, 9, 9, 30, 25),
        }
        self.state.complete_sync(rejected, now=102.0)
        self.assertEqual(self.state.snapshot(now=102.0)["sync"]["state"], "error")

        second_id = self.state.begin_sync(now=103.0)
        accepted = {
            "type": "time",
            "ok": True,
            "reason": None,
            "device_time": dt.datetime(2026, 12, 1, 13, 2, 22),
        }
        self.state.complete_sync(accepted, now=104.0)
        snapshot = self.state.snapshot(now=104.0)
        self.assertEqual(snapshot["sync"]["request_id"], second_id)
        self.assertEqual(snapshot["sync"]["state"], "success")
        self.assertEqual(
            snapshot["sync"]["confirmed_time"], "2026-12-01 13:02:22"
        )


if __name__ == "__main__":
    unittest.main()
