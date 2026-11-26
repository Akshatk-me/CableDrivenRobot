"""Serial link to the CDPR controller.

The board is found by USB VID:PID, never by /dev/ttyACM<n>, so replugging or a
different port changes nothing -- same rule as the justfile.
"""
from __future__ import annotations

import glob
import queue
import threading
import time
from dataclasses import dataclass, field

import serial
from serial.tools import list_ports

VID, PID = 0x1CBE, 0x00FD          # TI Stellaris/Tiva ICDI
BAUD = 115200


def find_ports() -> list[tuple[str, str]]:
    """[(device, serial_number)] for every ICDI attached."""
    out = [(p.device, p.serial_number or "?")
           for p in list_ports.comports() if p.vid == VID and p.pid == PID]
    if not out:                     # by-id fallback if pyserial can't see the ids
        for link in glob.glob("/dev/serial/by-id/*In-Circuit_Debug_Interface*"):
            out.append((link, link.rsplit("_", 1)[-1].split("-")[0]))
    return out


@dataclass
class Status:
    state: str = "OFFLINE"
    pose: tuple[float, float, float] = (0.0, 0.0, 0.0)
    lengths: tuple[float, ...] = field(default_factory=lambda: (0.0,) * 4)
    steps: tuple[int, ...] = field(default_factory=lambda: (0,) * 4)
    stamp: float = 0.0

    @classmethod
    def parse(cls, line: str) -> "Status | None":
        # ST <state> x y z l1..l4 s1..s4
        f = line.split()
        if len(f) != 13 or f[0] != "ST":
            return None
        try:
            return cls(f[1], tuple(float(v) for v in f[2:5]),
                       tuple(float(v) for v in f[5:9]),
                       tuple(int(float(v)) for v in f[9:13]), time.time())
        except ValueError:
            return None


class Link:
    """Background reader; the UI polls drain() from its event loop."""

    def __init__(self) -> None:
        self.ser: serial.Serial | None = None
        self.rx: queue.Queue[tuple[str, str]] = queue.Queue()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.port = ""

    @property
    def open(self) -> bool:
        return self.ser is not None and self.ser.is_open

    def connect(self, device: str | None = None) -> str:
        ports = find_ports()
        if device is None:
            if not ports:
                raise RuntimeError("no TIVA found on USB")
            if len(ports) > 1:
                raise RuntimeError("more than one TIVA: pick one in the port box")
            device = ports[0][0]
        self.ser = serial.Serial(device, BAUD, timeout=0.1)
        self.ser.reset_input_buffer()     # drop whatever the reset left in the pipe
        self.port = device
        self._stop.clear()
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()
        return device

    def disconnect(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=0.5)
        if self.ser:
            self.ser.close()
        self.ser = None
        self.port = ""

    def send(self, cmd: str) -> None:
        if not self.open:
            raise RuntimeError("not connected")
        self.ser.write((cmd.strip() + "\n").encode())
        self.rx.put(("tx", cmd.strip()))

    def _reader(self) -> None:
        buf = b""
        while not self._stop.is_set():
            try:
                chunk = self.ser.read(256)
            except (serial.SerialException, OSError) as e:
                self.rx.put(("err", f"link lost: {e}"))
                return
            if not chunk:
                continue
            buf += chunk
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                line = raw.decode("ascii", "replace").strip()
                if line and not all(0x20 <= ord(ch) <= 0x7E for ch in line):
                    continue              # reset noise, not protocol
                if line:
                    self.rx.put(("rx", line))

    def drain(self) -> list[tuple[str, str]]:
        out = []
        while True:
            try:
                out.append(self.rx.get_nowait())
            except queue.Empty:
                return out
