import datetime as dt
import unittest

from host.protocol import (
    LineAssembler,
    ProtocolError,
    encode_time_packet,
    parse_business_line,
    probe_packet,
)


class BusinessProtocolTests(unittest.TestCase):
    def test_parses_env_message(self):
        event = parse_business_line(
            "ENV,17,235,620,OK,2026-12-01 13:02:22"
        )

        self.assertEqual(event["type"], "env")
        self.assertEqual(event["sequence"], 17)
        self.assertEqual(event["temperature_x10"], 235)
        self.assertEqual(event["humidity_x10"], 620)
        self.assertAlmostEqual(event["temperature_c"], 23.5)
        self.assertAlmostEqual(event["humidity_pct"], 62.0)
        self.assertEqual(event["sensor_status"], "ok")
        self.assertEqual(event["device_time"], dt.datetime(2026, 12, 1, 13, 2, 22))

    def test_parses_sensor_error(self):
        event = parse_business_line("ERR,SENSOR,3,12")

        self.assertEqual(
            event,
            {
                "type": "error",
                "category": "sensor",
                "code": 3,
                "failures": 12,
            },
        )

    def test_parses_ack(self):
        event = parse_business_line("ACK,9,INVALID")

        self.assertEqual(event["type"], "ack")
        self.assertEqual(event["frame"], 9)
        self.assertFalse(event["valid"])

    def test_parses_successful_time_confirmation(self):
        event = parse_business_line("TIME,OK,2026-12-01 13:02:22")

        self.assertEqual(event["type"], "time")
        self.assertTrue(event["ok"])
        self.assertEqual(event["device_time"], dt.datetime(2026, 12, 1, 13, 2, 22))

    def test_parses_rejected_time_confirmation(self):
        event = parse_business_line(
            "TIME,ERR,INVALID_DATE,2022-05-09 09:30:25"
        )

        self.assertEqual(event["type"], "time")
        self.assertFalse(event["ok"])
        self.assertEqual(event["reason"], "INVALID_DATE")
        self.assertEqual(event["device_time"], dt.datetime(2022, 5, 9, 9, 30, 25))

    def test_rejects_unknown_prefix(self):
        with self.assertRaises(ProtocolError):
            parse_business_line("HELLO,1")

    def test_rejects_invalid_env_range(self):
        with self.assertRaises(ProtocolError):
            parse_business_line("ENV,1,9000,620,OK,2026-12-01 13:02:22")

    def test_rejects_impossible_device_date(self):
        with self.assertRaises(ProtocolError):
            parse_business_line("ENV,1,235,620,OK,2026-02-30 13:02:22")

    def test_reassembles_line_split_at_every_interior_offset(self):
        payload = b"ENV,17,235,620,OK,2026-12-01 13:02:22\r\n"

        for offset in range(1, len(payload)):
            assembler = LineAssembler()
            lines = assembler.feed(payload[:offset])
            lines.extend(assembler.feed(payload[offset:]))
            self.assertEqual(
                lines,
                ["ENV,17,235,620,OK,2026-12-01 13:02:22"],
                f"failed at split offset {offset}",
            )

    def test_discards_oversized_unterminated_line(self):
        assembler = LineAssembler(max_line=64)
        self.assertEqual(assembler.feed(b"A" * 128), [])
        self.assertEqual(assembler.feed(b"\r\nENV,1,235,620,OK,2026-12-01 13:02:22\r\n"), [
            "ENV,1,235,620,OK,2026-12-01 13:02:22"
        ])

    def test_encodes_unchanged_seven_byte_time_packet(self):
        now = dt.datetime(2026, 12, 1, 13, 2, 22)
        self.assertEqual(
            encode_time_packet(now),
            bytes((26, 12, 1, now.isoweekday(), 13, 2, 22)),
        )
        self.assertEqual(probe_packet(), b"\xff" * 7)

    def test_encoder_rejects_year_outside_protocol(self):
        with self.assertRaises(ProtocolError):
            encode_time_packet(dt.datetime(2100, 1, 1))


if __name__ == "__main__":
    unittest.main()
