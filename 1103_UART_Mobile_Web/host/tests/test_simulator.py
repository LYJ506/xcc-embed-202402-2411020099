import datetime as dt
import unittest

from host.protocol import parse_business_line
from host.simulator import SimulatorGateway, make_simulated_event
from host.state import TelemetryState


class SimulatorTests(unittest.TestCase):
    def test_simulated_message_is_deterministic_and_uses_business_parser(self):
        start = dt.datetime(2026, 12, 1, 13, 0, 0)
        first = make_simulated_event(1, start)
        repeated = make_simulated_event(1, start)
        second = make_simulated_event(2, start)

        self.assertEqual(first, repeated)
        self.assertNotEqual(first, second)
        line = (
            f"ENV,{first['sequence']},{first['temperature_x10']},"
            f"{first['humidity_x10']},OK,"
            f"{first['device_time'].strftime('%Y-%m-%d %H:%M:%S')}"
        )
        self.assertEqual(parse_business_line(line)["sequence"], 1)

    def test_simulated_state_is_explicitly_labelled(self):
        state = TelemetryState()
        gateway = SimulatorGateway(state)
        gateway.set_active(True)
        event = make_simulated_event(7, dt.datetime(2026, 12, 1, 13, 0, 7))
        state.apply(event)
        snapshot = state.snapshot()

        self.assertEqual(snapshot["source"], "simulated")
        self.assertEqual(snapshot["latest"]["source"], "simulated")
        self.assertEqual(snapshot["latest"]["sequence"], 7)
        self.assertTrue(snapshot["normal"])


if __name__ == "__main__":
    unittest.main()
