"""Packets become connections: headers, directions, endings and the shared features."""

import struct
import sys
import threading
import unittest
from unittest import mock

import pandas as pd

from live_capture import (ACK, FIN, RST, SYN, TCP, UDP, Packet, Tracker, link_header_bytes,
                          capture, parse)
from live_features import window_table

SECOND = 1_000_000


def ip_frame(data=b"", protocol=TCP, flags=SYN, link=b"\0" * 14, padding=b"", length=None,
             fragment=0):
    if protocol == TCP:
        inner = struct.pack("!HHIIBBHHH", 5000, 80, 0, 0, 5 << 4, flags, 0, 0, 0) + data
    else:
        inner = struct.pack("!HHHH", 5000, 53, 8 + len(data), 0) + data
    total = 20 + len(inner) if length is None else length
    header = struct.pack("!BBHHHBBH4s4s", 0x45, 0, total, 0, fragment, 64, protocol, 0,
                         bytes([10, 0, 0, 1]), bytes([10, 0, 0, 2]))
    return link + header + inner + padding


class ParseTests(unittest.TestCase):
    def test_tcp_addresses_ports_flags_and_data_bytes(self):
        packet = parse(ip_frame(b"hello", flags=ACK), 14, 7)
        self.assertEqual(packet, Packet(7, "10.0.0.1", 5000, "10.0.0.2", 80, TCP, ACK, 5))

    def test_udp_and_loopback_link_header(self):
        packet = parse(ip_frame(b"abc", UDP, link=b"\2\0\0\0"), 4, 0)
        self.assertEqual((packet.dport, packet.flags, packet.data), (53, 0, 3))

    def test_padding_is_not_data_and_a_zero_length_field_is_handled(self):
        self.assertEqual(parse(ip_frame(padding=b"\0" * 6), 14, 0).data, 0)
        self.assertEqual(parse(ip_frame(b"x" * 9, length=0), 14, 0).data, 9)

    def test_other_traffic_is_ignored(self):
        self.assertIsNone(parse(ip_frame(protocol=1), 14, 0))
        self.assertIsNone(parse(ip_frame(fragment=5), 14, 0))
        self.assertIsNone(parse(b"\0" * 14 + b"\x60" + b"\0" * 60, 14, 0))
        self.assertIsNone(parse(b"short", 14, 0))

    def test_a_packet_with_a_wrong_header_length_is_ignored(self):
        # Any device on the network can send one. It must not stop the detector.
        frame = bytearray(ip_frame(b"x" * 18, UDP))
        for words in (15, 11, 4, 0):   # 5 is the smallest that is possible
            frame[14] = 0x40 | words
            with self.subTest(words):
                self.assertIsNone(parse(bytes(frame), 14, 0))
        frame[14] = 0x45
        self.assertEqual(parse(bytes(frame), 14, 0).data, 18)

    def test_only_ethernet_and_loopback_adapters_are_accepted(self):
        self.assertEqual((link_header_bytes(1), link_header_bytes(0)), (14, 4))
        for other in (12, 101, 105, 127):   # raw IP (some VPNs) and raw Wi-Fi
            with self.subTest(other), self.assertRaisesRegex(OSError, "Ethernet"):
                link_header_bytes(other)

    def test_capture_stops_at_once_on_an_unsuitable_adapter(self):
        scapy = mock.MagicMock()
        listener = scapy.conf.L2listen.return_value
        listener.pcap_fd.datalink.return_value = 12
        with mock.patch.dict(sys.modules, {"scapy": scapy, "scapy.all": scapy,
                                           "scapy.libs": scapy, "scapy.libs.winpcapy": scapy}):
            with self.assertRaisesRegex(OSError, "Ethernet"):
                capture("vpn", Tracker(), threading.Event())
        listener.close.assert_called_once()


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.tracker = Tracker()

    def send(self, seconds, flags=0, data=0, reply=False, protocol=TCP, sport=5000, port=80):
        ends = ("server", port, "client", sport) if reply else ("client", sport, "server", port)
        self.tracker.add(Packet(int(seconds * SECOND), *ends, protocol, flags, data))

    def rows(self, now=1000):
        self.tracker.expire(int(now * SECOND))
        return self.tracker.take_finished()

    def test_both_sides_closing_ends_it_once(self):
        self.send(0, SYN)
        self.send(0.1, SYN | ACK, reply=True)
        self.send(0.2, ACK, data=100)
        self.send(0.3, ACK, data=40, reply=True)
        self.send(0.4, FIN | ACK)
        self.assertEqual(self.tracker.take_finished(), [])  # only one side has closed
        self.send(0.5, FIN | ACK, reply=True)
        self.send(0.6, ACK)  # the last goodbye packet must not start a new connection
        self.assertEqual(self.rows(), [dict(src="client", dst="server", port=80, protocol=TCP,
                                            end_us=500_000, sent=100, received=40, seconds=0.5)])

    def test_refused_connection_has_no_reply_and_every_retry_counts(self):
        # Windows tries a refused port again. The dataset counts each new SYN, so we do too.
        for attempt in (0, 0.5, 1.0):
            self.send(attempt, SYN)
            self.send(attempt + 0.01, RST | ACK, reply=True)
        rows = self.rows()
        self.assertEqual([(r["received"], r["end_us"]) for r in rows],
                         [(0, 10_000), (0, 510_000), (0, 1_010_000)])

    def test_unanswered_repeated_syn_is_one_connection(self):
        for attempt in (0, 1, 3):
            self.send(attempt, SYN)
        rows = self.rows()
        self.assertEqual([(r["end_us"], r["seconds"]) for r in rows], [(3 * SECOND, 3.0)])

    def test_idle_end_is_the_last_packet_and_late_packets_are_ignored(self):
        self.send(0, SYN)
        self.send(1, ACK, data=10)
        self.assertEqual(self.rows(now=6), [])   # exactly 5 seconds quiet: still open
        self.send(20, ACK, data=99)              # wakes up after a long pause
        rows = self.rows()
        self.assertEqual([(r["end_us"], r["sent"]) for r in rows], [(SECOND, 10)])

    def test_one_sided_close_waits_for_the_idle_rule(self):
        self.send(0, SYN)
        self.send(1, FIN | ACK)
        self.assertEqual(self.rows(now=3), [])
        self.assertEqual(len(self.rows(now=7)), 1)

    def busy(self, seconds, expire, **options):
        """One packet a second. The clock checks before every packet, or only at the end."""
        for second in range(1, seconds):
            if expire:
                self.tracker.expire(int((second - 0.1) * SECOND))
            self.send(second, **options)

    def test_busy_connection_is_cut_at_120_seconds_and_goes_on_as_a_new_row(self):
        for expire in (False, True):
            with self.subTest(expire=expire):
                self.send(0, SYN)
                self.busy(250, expire, flags=ACK, data=1)
                rows = self.rows()
                self.assertEqual([(r["seconds"], r["sent"]) for r in rows],
                                 [(119.0, 119), (119.0, 120), (9.0, 10)])

    def test_a_cut_connection_keeps_its_direction_when_the_other_side_speaks_next(self):
        for protocol in (TCP, UDP):
            with self.subTest(protocol):
                self.send(0, SYN if protocol == TCP else 0, protocol=protocol)
                self.busy(130, True, flags=ACK if protocol == TCP else 0, data=7, reply=True,
                          protocol=protocol)
                rows = self.rows()
                self.assertEqual([(r["src"], r["port"], r["sent"], r["received"]) for r in rows],
                                 [("client", 80, 0, 119 * 7), ("client", 80, 0, 10 * 7)])

    def test_a_cut_connection_that_then_goes_quiet_does_not_come_back(self):
        self.send(0, SYN)
        self.busy(120, True, flags=ACK, data=1)
        self.send(140, ACK, data=1)          # the rest of a paused connection is still ignored
        self.assertEqual([r["seconds"] for r in self.rows()], [119.0])

    def test_new_connection_from_the_same_port_later_is_counted(self):
        for start in (0, 60):
            self.send(start, SYN)
            self.send(start + 0.1, RST, reply=True)
        self.assertEqual(len(self.rows()), 2)

    def test_connection_already_open_at_start_is_ignored(self):
        self.send(0, ACK, data=500, reply=True)
        self.assertEqual(self.rows(), [])

    def test_udp_first_sender_is_the_source(self):
        self.send(0, protocol=UDP, data=30, port=53)
        self.send(0.1, protocol=UDP, data=90, port=53, reply=True)
        row, = self.rows()
        self.assertEqual((row["src"], row["port"], row["sent"], row["received"]),
                         ("client", 53, 30, 90))

    def test_a_late_udp_reply_keeps_the_direction(self):
        for expire in (False, True):         # the once-a-second check may come first, or not
            for wait in (6, 119):
                with self.subTest(expire=expire, wait=wait):
                    self.tracker = Tracker()
                    self.send(0, protocol=UDP, data=30, port=53)
                    if expire:
                        self.tracker.expire(int((wait - 0.5) * SECOND))
                    self.send(wait, protocol=UDP, data=90, port=53, reply=True)
                    self.assertEqual([(r["src"], r["port"], r["sent"], r["received"])
                                      for r in self.rows()],
                                     [("client", 53, 30, 0), ("client", 53, 0, 90)])

    def test_udp_much_later_is_a_new_conversation_by_whoever_speaks(self):
        self.send(0, protocol=UDP, data=30, port=53)
        self.send(121, protocol=UDP, data=90, port=53, reply=True)
        self.assertEqual([(r["src"], r["sent"], r["received"]) for r in self.rows()],
                         [("client", 30, 0), ("server", 90, 0)])
        self.assertEqual(self.tracker.quiet_udp, {})   # nothing is remembered for ever

    def test_live_packets_and_dataset_rows_give_the_same_seven_numbers(self):
        for i in range(4):
            self.send(i, SYN, sport=6000 + i, port=80 + i % 2)
            self.send(i + 0.25, ACK, data=20 * i, sport=6000 + i, port=80 + i % 2)
            self.send(i + 0.5, RST, data=0, reply=True, sport=6000 + i, port=80 + i % 2)
        live = window_table(pd.DataFrame(self.rows()))
        dataset = window_table(pd.DataFrame([
            dict(src="client", dst="server", port=80 + i % 2, end_us=int((i + 0.5) * SECOND),
                 sent=20 * i, received=0, seconds=0.5) for i in range(4)]))
        pd.testing.assert_frame_equal(live, dataset)


if __name__ == "__main__":
    unittest.main()
