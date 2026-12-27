"""Zero-compilation Windows MIDI output via winmm.dll (supports short messages & SysEx)."""

from __future__ import annotations

import ctypes
import sys
import time
from dataclasses import dataclass
from typing import Iterable

from .schema import MidiMessageSpec

if sys.platform == "win32":
    _winmm = ctypes.windll.winmm
    _HMIDIOUT = ctypes.c_void_p
    _HMIDIIN = ctypes.c_void_p

    class _MIDIINCAPSW(ctypes.Structure):
        _fields_ = [
            ("wMid", ctypes.c_uint16),
            ("wPid", ctypes.c_uint16),
            ("vDriverVersion", ctypes.c_uint32),
            ("szPname", ctypes.c_wchar * 32),
            ("dwSupport", ctypes.c_uint32),
        ]

    class _MIDIOUTCAPSW(ctypes.Structure):
        _fields_ = [
            ("wMid", ctypes.c_uint16),
            ("wPid", ctypes.c_uint16),
            ("vDriverVersion", ctypes.c_uint32),
            ("szPname", ctypes.c_wchar * 32),
            ("wTechnology", ctypes.c_uint16),
            ("wVoices", ctypes.c_uint16),
            ("wNotes", ctypes.c_uint16),
            ("wChannelMask", ctypes.c_uint16),
            ("dwSupport", ctypes.c_uint32),
        ]

    class _MIDIHDR(ctypes.Structure):
        _fields_ = [
            ("lpData", ctypes.c_char_p),
            ("dwBufferLength", ctypes.c_uint32),
            ("dwBytesRecorded", ctypes.c_uint32),
            ("dwUser", ctypes.c_size_t),
            ("dwFlags", ctypes.c_uint32),
            ("lpNext", ctypes.c_void_p),
            ("reserved", ctypes.c_size_t),
            ("dwOffset", ctypes.c_uint32),
            ("dwReserved", ctypes.c_size_t * 8),
        ]

    _winmm.midiOutGetNumDevs.restype = ctypes.c_uint
    _winmm.midiOutGetDevCapsW.argtypes = [ctypes.c_uint, ctypes.POINTER(_MIDIOUTCAPSW), ctypes.c_uint]
    _winmm.midiOutGetDevCapsW.restype = ctypes.c_uint
    _winmm.midiOutOpen.argtypes = [
        ctypes.POINTER(_HMIDIOUT),
        ctypes.c_uint,
        ctypes.c_size_t,
        ctypes.c_size_t,
        ctypes.c_uint32,
    ]
    _winmm.midiOutOpen.restype = ctypes.c_uint
    _winmm.midiOutShortMsg.argtypes = [_HMIDIOUT, ctypes.c_uint32]
    _winmm.midiOutShortMsg.restype = ctypes.c_uint
    _winmm.midiOutPrepareHeader.argtypes = [_HMIDIOUT, ctypes.POINTER(_MIDIHDR), ctypes.c_uint]
    _winmm.midiOutPrepareHeader.restype = ctypes.c_uint
    _winmm.midiOutLongMsg.argtypes = [_HMIDIOUT, ctypes.POINTER(_MIDIHDR), ctypes.c_uint]
    _winmm.midiOutLongMsg.restype = ctypes.c_uint
    _winmm.midiOutUnprepareHeader.argtypes = [_HMIDIOUT, ctypes.POINTER(_MIDIHDR), ctypes.c_uint]
    _winmm.midiOutUnprepareHeader.restype = ctypes.c_uint
    _winmm.midiOutReset.argtypes = [_HMIDIOUT]
    _winmm.midiOutReset.restype = ctypes.c_uint
    _winmm.midiOutClose.argtypes = [_HMIDIOUT]
    _winmm.midiOutClose.restype = ctypes.c_uint

    _winmm.midiInGetNumDevs.restype = ctypes.c_uint
    _winmm.midiInGetDevCapsW.argtypes = [ctypes.c_uint, ctypes.POINTER(_MIDIINCAPSW), ctypes.c_uint]
    _winmm.midiInGetDevCapsW.restype = ctypes.c_uint
    _winmm.midiInOpen.argtypes = [
        ctypes.POINTER(_HMIDIIN),
        ctypes.c_uint,
        ctypes.c_size_t,
        ctypes.c_size_t,
        ctypes.c_uint32,
    ]
    _winmm.midiInOpen.restype = ctypes.c_uint
    _winmm.midiInPrepareHeader.argtypes = [_HMIDIIN, ctypes.POINTER(_MIDIHDR), ctypes.c_uint]
    _winmm.midiInPrepareHeader.restype = ctypes.c_uint
    _winmm.midiInAddBuffer.argtypes = [_HMIDIIN, ctypes.POINTER(_MIDIHDR), ctypes.c_uint]
    _winmm.midiInAddBuffer.restype = ctypes.c_uint
    _winmm.midiInUnprepareHeader.argtypes = [_HMIDIIN, ctypes.POINTER(_MIDIHDR), ctypes.c_uint]
    _winmm.midiInUnprepareHeader.restype = ctypes.c_uint
    _winmm.midiInStart.argtypes = [_HMIDIIN]
    _winmm.midiInStart.restype = ctypes.c_uint
    _winmm.midiInStop.argtypes = [_HMIDIIN]
    _winmm.midiInStop.restype = ctypes.c_uint
    _winmm.midiInReset.argtypes = [_HMIDIIN]
    _winmm.midiInReset.restype = ctypes.c_uint
    _winmm.midiInClose.argtypes = [_HMIDIIN]
    _winmm.midiInClose.restype = ctypes.c_uint

    _MHDR_DONE = 0x00000001


@dataclass(frozen=True)
class MidiPortInfo:
    index: int
    name: str


def list_midi_inputs() -> list[MidiPortInfo]:
    if sys.platform != "win32":
        raise RuntimeError("Built-in winmm MIDI I/O is Windows-only.")
    count = _winmm.midiInGetNumDevs()
    ports: list[MidiPortInfo] = []
    for idx in range(count):
        caps = _MIDIINCAPSW()
        if _winmm.midiInGetDevCapsW(idx, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
            ports.append(MidiPortInfo(index=idx, name=caps.szPname))
    return ports


def resolve_midi_input(selector: str | int) -> MidiPortInfo:
    ports = list_midi_inputs()
    if not ports:
        raise RuntimeError("No MIDI input devices found.")
    if isinstance(selector, int) or (isinstance(selector, str) and selector.isdigit()):
        idx = int(selector)
        for p in ports:
            if p.index == idx:
                return p
        raise ValueError(f"MIDI input index {idx} not found. Available: {[p.name for p in ports]}")

    needle = str(selector).lower()
    exact = [p for p in ports if p.name.lower() == needle]
    if exact:
        return exact[0]
    partial = [p for p in ports if needle in p.name.lower()]
    if len(partial) == 1:
        return partial[0]
    if len(partial) > 1:
        raise ValueError(
            f"Ambiguous MIDI input selector {selector!r}; matches: {[f'[{p.index}] {p.name}' for p in partial]}"
        )
    raise ValueError(
        f"MIDI input {selector!r} not found. Available: {[f'[{p.index}] {p.name}' for p in ports]}"
    )


def list_midi_outputs() -> list[MidiPortInfo]:
    if sys.platform != "win32":
        raise RuntimeError("Built-in winmm MIDI I/O is Windows-only.")
    count = _winmm.midiOutGetNumDevs()
    ports: list[MidiPortInfo] = []
    for idx in range(count):
        caps = _MIDIOUTCAPSW()
        if _winmm.midiOutGetDevCapsW(idx, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
            ports.append(MidiPortInfo(index=idx, name=caps.szPname))
    return ports


def resolve_midi_output(selector: str | int) -> MidiPortInfo:
    ports = list_midi_outputs()
    if not ports:
        raise RuntimeError("No MIDI output devices found.")
    if isinstance(selector, int) or (isinstance(selector, str) and selector.isdigit()):
        idx = int(selector)
        for p in ports:
            if p.index == idx:
                return p
        raise ValueError(f"MIDI output index {idx} not found. Available: {[p.name for p in ports]}")

    needle = str(selector).lower()
    exact = [p for p in ports if p.name.lower() == needle]
    if exact:
        return exact[0]
    partial = [p for p in ports if needle in p.name.lower()]
    if len(partial) == 1:
        return partial[0]
    if len(partial) > 1:
        raise ValueError(
            f"Ambiguous MIDI port selector {selector!r}; matches: {[f'[{p.index}] {p.name}' for p in partial]}"
        )
    raise ValueError(
        f"MIDI output {selector!r} not found. Available: {[f'[{p.index}] {p.name}' for p in ports]}"
    )


class WinMidiOut:
    """Context-managed Windows MIDI output port supporting short messages and SysEx."""

    def __init__(self, port: MidiPortInfo):
        if sys.platform != "win32":
            raise RuntimeError("WinMidiOut requires Windows.")
        self.port = port
        self._handle = _HMIDIOUT()
        res = _winmm.midiOutOpen(ctypes.byref(self._handle), port.index, 0, 0, 0)
        if res != 0:
            raise RuntimeError(f"midiOutOpen failed for [{port.index}] {port.name!r} (error {res})")
        self._closed = False

    def __enter__(self) -> "WinMidiOut":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def send_bytes(self, data: bytes) -> None:
        if self._closed or not data:
            return
        if data[0] == 0xF0:
            self._send_sysex(data)
            return
        if len(data) > 3:
            raise ValueError(f"Non-SysEx MIDI message cannot exceed 3 bytes: {data!r}")
        word = data[0]
        if len(data) > 1:
            word |= data[1] << 8
        if len(data) > 2:
            word |= data[2] << 16
        res = _winmm.midiOutShortMsg(self._handle, word)
        if res != 0:
            raise RuntimeError(f"midiOutShortMsg failed (error {res}) for {data.hex(' ')}")

    def _send_sysex(self, data: bytes) -> None:
        buf = ctypes.create_string_buffer(data, len(data))
        hdr = _MIDIHDR()
        hdr.lpData = ctypes.cast(buf, ctypes.c_char_p)
        hdr.dwBufferLength = len(data)
        hdr.dwFlags = 0
        res = _winmm.midiOutPrepareHeader(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
        if res != 0:
            raise RuntimeError(f"midiOutPrepareHeader failed (error {res})")
        try:
            res = _winmm.midiOutLongMsg(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
            if res != 0:
                raise RuntimeError(f"midiOutLongMsg failed (error {res})")
            deadline = time.perf_counter() + 2.0
            while not (hdr.dwFlags & _MHDR_DONE) and time.perf_counter() < deadline:
                time.sleep(0.001)
        finally:
            _winmm.midiOutUnprepareHeader(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr))

    def send_spec(self, msg: MidiMessageSpec) -> None:
        self.send_bytes(msg.to_bytes())

    def send_cc(self, channel: int, cc: int, val: int) -> None:
        ch = max(0, min(15, channel - 1))
        self.send_bytes(bytes([0xB0 | ch, cc & 0x7F, val & 0x7F]))

    def all_notes_off(self, channel: int) -> None:
        self.send_cc(channel, 64, 0)   # Sustain off
        self.send_cc(channel, 123, 0)  # All Notes Off
        self.send_cc(channel, 120, 0)  # All Sound Off

    def close(self) -> None:
        if not self._closed:
            _winmm.midiOutReset(self._handle)
            _winmm.midiOutClose(self._handle)
            self._closed = True


class WinMidiIn:
    """Context-managed Windows MIDI input port supporting SysEx dump capture."""

    def __init__(self, port: MidiPortInfo, num_buffers: int = 4, buffer_size: int = 4096):
        if sys.platform != "win32":
            raise RuntimeError("WinMidiIn requires Windows.")
        self.port = port
        self._handle = _HMIDIIN()
        res = _winmm.midiInOpen(ctypes.byref(self._handle), port.index, 0, 0, 0)
        if res != 0:
            raise RuntimeError(f"midiInOpen failed for [{port.index}] {port.name!r} (error {res})")
        self._bufs = [ctypes.create_string_buffer(buffer_size) for _ in range(num_buffers)]
        self._hdrs = [_MIDIHDR() for _ in range(num_buffers)]
        for buf, hdr in zip(self._bufs, self._hdrs):
            hdr.lpData = ctypes.cast(buf, ctypes.c_char_p)
            hdr.dwBufferLength = buffer_size
            hdr.dwFlags = 0
            if _winmm.midiInPrepareHeader(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr)) != 0:
                raise RuntimeError("midiInPrepareHeader failed")
            if _winmm.midiInAddBuffer(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr)) != 0:
                raise RuntimeError("midiInAddBuffer failed")
        if _winmm.midiInStart(self._handle) != 0:
            raise RuntimeError("midiInStart failed")
        self._closed = False

    def __enter__(self) -> "WinMidiIn":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def read_sysex(self, timeout_s: float = 1.0) -> bytes | None:
        deadline = time.perf_counter() + timeout_s
        chunks: list[bytes] = []
        while time.perf_counter() < deadline:
            progressed = False
            for buf, hdr in zip(self._bufs, self._hdrs):
                if hdr.dwFlags & _MHDR_DONE:
                    progressed = True
                    n = int(hdr.dwBytesRecorded)
                    if n > 0:
                        chunks.append(buf.raw[:n])
                    _winmm.midiInUnprepareHeader(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
                    hdr.dwBytesRecorded = 0
                    hdr.dwFlags = 0
                    _winmm.midiInPrepareHeader(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
                    _winmm.midiInAddBuffer(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
                    joined = b"".join(chunks)
                    if joined.startswith(b"\xF0") and joined.endswith(b"\xF7"):
                        return joined
            if not progressed:
                time.sleep(0.005)
        joined = b"".join(chunks)
        return joined if (joined.startswith(b"\xF0") and joined.endswith(b"\xF7")) else None

    def close(self) -> None:
        if not self._closed:
            _winmm.midiInStop(self._handle)
            _winmm.midiInReset(self._handle)
            for hdr in self._hdrs:
                _winmm.midiInUnprepareHeader(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
            _winmm.midiInClose(self._handle)
            self._closed = True


def sleep_until(target_perf_counter: float) -> None:
    """Hybrid sleep + short spin for sub-millisecond MIDI event scheduling."""
    while True:
        remaining = target_perf_counter - time.perf_counter()
        if remaining <= 0.0:
            return
        if remaining > 0.004:
            time.sleep(remaining - 0.002)
        elif remaining > 0.0005:
            time.sleep(0.0002)


def play_scheduled_events(
    midi_out: WinMidiOut,
    events: Iterable[MidiMessageSpec],
    t0_perf: float,
) -> None:
    for ev in events:
        sleep_until(t0_perf + ev.t)
        midi_out.send_spec(ev)
