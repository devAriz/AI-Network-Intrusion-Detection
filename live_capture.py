"""Read live traffic and turn packets into finished connections.

Only packet headers are used. Packet contents are never kept, printed or saved.
live_detector.py takes the finished connections from here and looks for attacks.
"""

import ctypes
import struct
import threading
import time
from dataclasses import dataclass, field
from socket import inet_ntoa

IDLE_US = 5 * 1_000_000          # no packets for 5 seconds: the connection has ended
LONGEST_US = 120 * 1_000_000     # the training dataset also cuts connections at 120 seconds
BUFFER_BYTES = 32 * 1024 * 1024  # room for packets that arrive faster than we read them
TCP, UDP = 6, 17
FIN, SYN, RST, ACK = 0x01, 0x02, 0x04, 0x10


@dataclass
class Packet:
    time_us: int
    src: str
    sport: int
    dst: str
    dport: int
    protocol: int
    flags: int       # TCP flags, 0 for UDP
    data: int        # data bytes, without any headers


@dataclass
class Connection:
    start_us: int
    last_us: int
    sent: int = 0
    received: int = 0
    finished_sides: set = field(default_factory=set)


def parse(frame: bytes, link_bytes: int, time_us: int) -> Packet | None:
    """Read the IPv4 and TCP/UDP headers. Return None for anything else.

    IP header:  byte 0 = version and header length, 2-3 = total length, 6-7 = piece number,
                9 = protocol, 12-15 = source address, 16-19 = destination address.
    TCP header: bytes 0-3 = the two ports, 12 = header length, 13 = flags such as SYN.
    """
    ip = frame[link_bytes:]
    if len(ip) < 28 or ip[0] >> 4 != 4 or ip[9] not in (TCP, UDP):
        return None
    if struct.unpack_from("!H", ip, 6)[0] & 0x1FFF:
        return None  # a later piece of a split packet has no port numbers
    ip_header = (ip[0] & 15) * 4
    if ip_header < 20 or len(ip) < ip_header + (20 if ip[9] == TCP else 8):
        return None  # a broken packet, or too short to hold the ports
    # The length field ignores Ethernet padding. The network card may leave it at 0.
    total = struct.unpack_from("!H", ip, 2)[0] or len(ip)
    protocol, flags, header = ip[9], 0, 8
    if protocol == TCP:
        header, flags = (ip[ip_header + 12] >> 4) * 4, ip[ip_header + 13]
    sport, dport = struct.unpack_from("!HH", ip, ip_header)
    return Packet(time_us, inet_ntoa(ip[12:16]), sport, inet_ntoa(ip[16:20]), dport,
                  protocol, flags, max(0, total - ip_header - header))


def link_header_bytes(link_type):
    """How many bytes come before the IP header. Npcap gives every adapter a type number."""
    if link_type == 1:
        return 14   # Ethernet, and Wi-Fi as Windows shows it
    if link_type == 0:
        return 4    # loopback: this laptop talking to itself
    # Reading other headers wrongly would look like a quiet network, so stop instead.
    raise OSError("This adapter does not use Ethernet-style packets (some VPNs do not). "
                  "Choose the Wi-Fi adapter.")


class Tracker:
    """Group packets into connections and collect each one when it ends.

    A connection's key is (source, source port, destination, destination port, protocol).
    The source is whoever spoke first, and it stays the source until the connection ends.
    """

    def __init__(self):
        self.open = {}
        self.quiet_udp = {}  # key -> last packet of UDP conversations that went quiet
        self.finished = []   # rows for live_features.window_table()
        self.dropped = 0     # packets Npcap had to throw away because we were too slow
        self.read_until_us = None  # everything sent before this time has been read
        self.lock = threading.Lock()  # capture and scoring run in different threads

    def add(self, packet: Packet):
        with self.lock:
            now_us = packet.time_us
            forward = (packet.src, packet.sport, packet.dst, packet.dport, packet.protocol)
            backward = (packet.dst, packet.dport, packet.src, packet.sport, packet.protocol)
            # A reply belongs to the connection that the other side opened.
            key = backward if backward in self.open and forward not in self.open else forward
            connection = self.open.get(key)
            if connection and self._is_idle(connection, now_us):
                self._finish(key)
                connection = None
            elif connection and now_us - connection.start_us >= LONGEST_US:
                # Still busy after 120 seconds: it goes on as a new row, same direction.
                self._finish(key)
                connection = self.open[key] = Connection(now_us, now_us)
            if connection is None:
                key = forward
                if packet.protocol == TCP and (packet.flags & (SYN | ACK)) != SYN:
                    return  # only a SYN without ACK opens a connection; this is a late packet
                if now_us - self.quiet_udp.get(backward, -LONGEST_US) < LONGEST_US:
                    key = backward  # a late UDP reply: the first speaker is still the source
                connection = self.open[key] = Connection(now_us, now_us)
            self._update(key, connection, packet)

    def _update(self, key, connection, packet):
        connection.last_us = packet.time_us
        from_source = (packet.src, packet.sport) == key[:2]
        if from_source:
            connection.sent += packet.data
        else:
            connection.received += packet.data
        if packet.flags & FIN:
            connection.finished_sides.add(from_source)
        if packet.flags & RST or len(connection.finished_sides) == 2:
            self._finish(key)

    def _is_idle(self, connection, now_us):
        return now_us - connection.last_us > IDLE_US

    def _finish(self, key):
        connection = self.open.pop(key)
        src, _, dst, port, protocol = key
        if protocol == UDP:
            self.quiet_udp[key] = connection.last_us
        # The end is the last packet, like Timestamp + Flow Duration in the dataset.
        self.finished.append(dict(
            src=src, dst=dst, port=port, protocol=protocol,
            end_us=connection.last_us, sent=connection.sent, received=connection.received,
            seconds=(connection.last_us - connection.start_us) / 1_000_000))

    def expire(self, now_us):
        """End idle connections. Call this about once a second.

        A busy one that is too long is cut in add(), when its next packet arrives.
        """
        with self.lock:
            for key in [k for k, c in self.open.items() if self._is_idle(c, now_us)]:
                self._finish(key)
            self.quiet_udp = {k: t for k, t in self.quiet_udp.items() if now_us - t < LONGEST_US}

    def take_finished(self):
        with self.lock:
            rows, self.finished = self.finished, []
            return rows


def capture(interface, tracker, stop, only="", on_packet=None):
    """Feed packets from one network adapter to the tracker until stop is set."""
    from scapy.all import conf  # imported here so tests and the dashboard don't need it
    from scapy.libs.winpcapy import pcap_next_ex, pcap_setbuff, pcap_stat, pcap_stats

    # promisc=False: take only this computer's own traffic, never other people's.
    listener = conf.L2listen(iface=interface, promisc=False,
                             filter="ip and (tcp or udp)" + (f" and ({only})" if only else ""))
    source, counters, next_check = listener.pcap_fd, pcap_stat(), 0
    header, data = source.header, source.pkt_data
    try:
        link_bytes = link_header_bytes(source.datalink())
        if pcap_setbuff(source.pcap, BUFFER_BYTES) != 0:
            raise OSError("Npcap could not reserve its packet buffer")
        while not stop.is_set():
            asked_us = time.time_ns() // 1000
            answer = pcap_next_ex(source.pcap, ctypes.byref(header), ctypes.byref(data))
            if answer < 0:  # must not look like a quiet network
                raise OSError("The network adapter stopped responding")
            if time.monotonic() >= next_check:
                next_check = time.monotonic() + 1
                if pcap_stats(source.pcap, counters) != 0:
                    raise OSError("Npcap could not report dropped packets")
                tracker.dropped = counters.ps_drop
            if answer == 0:  # nothing waiting, so we are up to date
                tracker.read_until_us = max(tracker.read_until_us or 0, asked_us)
                continue
            info = header.contents
            time_us = info.ts.tv_sec * 1_000_000 + info.ts.tv_usec
            packet = parse(ctypes.string_at(data, info.caplen), link_bytes, time_us)
            if packet:
                tracker.add(packet)
                if on_packet:
                    on_packet(packet)
            tracker.read_until_us = max(tracker.read_until_us or 0, time_us)
    finally:
        listener.close()
