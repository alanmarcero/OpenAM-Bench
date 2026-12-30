"""Data schemas and JSON loaders for synth profiles and test suites."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class MidiMessageSpec:
    """Single atomic MIDI message at timestamp `t` (seconds from case start)."""

    t: float
    kind: str  # note_on, note_off, cc, pitch_bend, program_change, sysex
    channel: int = 1  # 1..16
    note: int = 60
    vel: int = 100
    cc: int = 0
    val: int = 0
    value: int = 8192  # 14-bit pitch bend (0..16383)
    program: int = 0
    sysex: bytes = b""

    def to_bytes(self) -> bytes:
        ch = max(0, min(15, self.channel - 1))
        if self.kind == "note_on":
            return bytes([0x90 | ch, self.note & 0x7F, self.vel & 0x7F])
        if self.kind == "note_off":
            return bytes([0x80 | ch, self.note & 0x7F, self.vel & 0x7F])
        if self.kind == "cc":
            return bytes([0xB0 | ch, self.cc & 0x7F, self.val & 0x7F])
        if self.kind == "program_change":
            return bytes([0xC0 | ch, self.program & 0x7F])
        if self.kind == "pitch_bend":
            v = max(0, min(16383, self.value))
            return bytes([0xE0 | ch, v & 0x7F, (v >> 7) & 0x7F])
        if self.kind == "aftertouch":
            return bytes([0xD0 | ch, self.val & 0x7F])
        if self.kind == "realtime":
            return bytes([self.val & 0xFF])
        if self.kind == "sysex":
            return self.sysex
        raise ValueError(f"Unsupported MIDI event kind: {self.kind!r}")


@dataclass(frozen=True)
class CcParamMap:
    """Maps a hardware MIDI CC (0..127) to a VST3 parameter for plugins without native CC bindings."""

    param: str
    mode: str = "continuous"  # "continuous" | "u8_cc2x" | "choice" | "choice_raw" | "boolean" | "raw_int"
    choices: tuple[Any, ...] = ()
    invert: bool = False


@dataclass(frozen=True)
class CcSetting:
    cc: int
    val: int
    name: str = ""


@dataclass(frozen=True)
class SynthProfile:
    id: str
    name: str
    vst3_path: str
    midi_channel: int = 1
    cc_mode: str = "native"  # "native" | "vst_param"
    sample_rate: int = 48000
    settle_ms: int = 250
    pre_roll_s: float = 0.15
    post_roll_s: float = 0.25
    mono_hardware: bool = False
    vsti_channel_mode: str = "stereo"  # "stereo" | "left" | "right"
    appdata_state_dir: str = ""
    default_midi_port_hint: str = ""
    patch_dir: str = ""
    forward_unmapped_ccs: bool = True
    vst_init_params: dict[str, Any] = field(default_factory=dict)
    cc_to_vst_param: dict[int, CcParamMap] = field(default_factory=dict)
    init_ccs: tuple[CcSetting, ...] = ()
    post_pc_ccs: tuple[CcSetting, ...] = ()
    notes: str = ""


@dataclass(frozen=True)
class TestCase:
    id: str
    name: str
    category: str
    description: str
    duration_s: float
    events: tuple[MidiMessageSpec, ...]
    setup_ccs: tuple[CcSetting, ...] = ()
    setup_sysex: bytes = b""
    use_init_ccs: bool = True
    is_calibration: bool = False
    program: int | None = None
    bank_msb: int | None = None
    bank_lsb: int | None = None
    vst_setup_params: dict[str, Any] = field(default_factory=dict)
    analysis_window: tuple[float, float] | None = None
    expected_midi_note: int | None = None
    anchor_note: int | None = None


@dataclass(frozen=True)
class TestSuite:
    id: str
    name: str
    profile_id: str
    description: str
    cases: tuple[TestCase, ...]


def _parse_sysex(raw: str | list[int]) -> bytes:
    if isinstance(raw, list):
        data = bytes(int(b) & 0xFF for b in raw)
    else:
        tokens = raw.replace(",", " ").split()
        data = bytes(int(tok, 16) for tok in tokens)
    if not data or data[0] != 0xF0 or data[-1] != 0xF7:
        raise ValueError(f"SysEx must start with F0 and end with F7: {raw!r}")
    return data


def _parse_cc_settings(raw: Any) -> tuple[CcSetting, ...]:
    if not raw:
        return ()
    out: list[CcSetting] = []
    if isinstance(raw, dict):
        for k, v in raw.items():
            out.append(CcSetting(cc=int(k), val=int(v)))
    elif isinstance(raw, list):
        for item in raw:
            out.append(
                CcSetting(
                    cc=int(item["cc"]),
                    val=int(item["val"]),
                    name=str(item.get("name", "")),
                )
            )
    else:
        raise ValueError(f"Invalid CC settings format: {type(raw)}")
    for s in out:
        if not (0 <= s.cc <= 127 and 0 <= s.val <= 127):
            raise ValueError(f"CC out of range 0..127: {s}")
    return tuple(out)


def _expand_events(raw_events: list[dict[str, Any]], default_channel: int) -> tuple[MidiMessageSpec, ...]:
    expanded: list[MidiMessageSpec] = []
    for ev in raw_events:
        kind = str(ev["type"])
        ch = int(ev.get("ch", default_channel))
        t = float(ev["t"])
        if t < 0.0:
            raise ValueError(f"Event timestamp must be >= 0: {ev}")

        if kind == "note_on":
            expanded.append(
                MidiMessageSpec(t=t, kind="note_on", channel=ch, note=int(ev["note"]), vel=int(ev.get("vel", 100)))
            )
        elif kind == "note_off":
            expanded.append(
                MidiMessageSpec(t=t, kind="note_off", channel=ch, note=int(ev["note"]), vel=int(ev.get("vel", 0)))
            )
        elif kind == "note":
            dur = float(ev["dur"])
            note = int(ev["note"])
            vel = int(ev.get("vel", 100))
            expanded.append(MidiMessageSpec(t=t, kind="note_on", channel=ch, note=note, vel=vel))
            expanded.append(MidiMessageSpec(t=t + dur, kind="note_off", channel=ch, note=note, vel=0))
        elif kind == "cc":
            cc = int(ev["cc"])
            val = int(ev["val"])
            if not (0 <= cc <= 127 and 0 <= val <= 127):
                raise ValueError(f"CC event out of range: {ev}")
            expanded.append(MidiMessageSpec(t=t, kind="cc", channel=ch, cc=cc, val=val))
        elif kind == "cc_ramp":
            t_end = float(ev["t_end"])
            cc = int(ev["cc"])
            start = int(ev["start"])
            end = int(ev["end"])
            steps = max(2, int(ev.get("steps", 24)))
            for i in range(steps):
                frac = i / (steps - 1)
                ti = t + (t_end - t) * frac
                vi = int(round(start + (end - start) * frac))
                expanded.append(MidiMessageSpec(t=ti, kind="cc", channel=ch, cc=cc, val=max(0, min(127, vi))))
        elif kind == "pitch_bend":
            expanded.append(MidiMessageSpec(t=t, kind="pitch_bend", channel=ch, value=int(ev["value"])))
        elif kind == "pitch_bend_ramp":
            t_end = float(ev["t_end"])
            start = int(ev["start"])
            end = int(ev["end"])
            steps = max(2, int(ev.get("steps", 32)))
            for i in range(steps):
                frac = i / (steps - 1)
                ti = t + (t_end - t) * frac
                vi = int(round(start + (end - start) * frac))
                expanded.append(MidiMessageSpec(t=ti, kind="pitch_bend", channel=ch, value=max(0, min(16383, vi))))
        elif kind == "aftertouch":
            expanded.append(MidiMessageSpec(t=t, kind="aftertouch", channel=ch, val=max(0, min(127, int(ev["val"])))))
        elif kind == "aftertouch_ramp":
            t_end = float(ev["t_end"])
            start = int(ev["start"])
            end = int(ev["end"])
            steps = max(2, int(ev.get("steps", 24)))
            for i in range(steps):
                frac = i / (steps - 1)
                ti = t + (t_end - t) * frac
                vi = int(round(start + (end - start) * frac))
                expanded.append(MidiMessageSpec(t=ti, kind="aftertouch", channel=ch, val=max(0, min(127, vi))))
        elif kind == "midi_clock":
            t_end = float(ev["t_end"])
            bpm = float(ev.get("bpm", 120.0))
            dt = 60.0 / (max(20.0, min(300.0, bpm)) * 24.0)
            if ev.get("send_start", True):
                expanded.append(MidiMessageSpec(t=t, kind="realtime", val=0xFA))
            tc = t
            while tc <= t_end + 1e-9:
                expanded.append(MidiMessageSpec(t=tc, kind="realtime", val=0xF8))
                tc += dt
            if ev.get("send_stop", True):
                expanded.append(MidiMessageSpec(t=t_end, kind="realtime", val=0xFC))
        elif kind == "program_change":
            if ev.get("bank_msb") is not None:
                expanded.append(MidiMessageSpec(t=t, kind="cc", channel=ch, cc=0, val=int(ev["bank_msb"])))
            if ev.get("bank_lsb") is not None:
                expanded.append(MidiMessageSpec(t=t, kind="cc", channel=ch, cc=32, val=int(ev["bank_lsb"])))
            expanded.append(MidiMessageSpec(t=t, kind="program_change", channel=ch, program=int(ev["program"])))
        elif kind == "sysex":
            expanded.append(MidiMessageSpec(t=t, kind="sysex", channel=ch, sysex=_parse_sysex(ev["data"])))
        else:
            raise ValueError(f"Unknown event type: {kind!r}")

    expanded.sort(key=lambda m: m.t)
    return tuple(expanded)


def load_profile(path: str | Path) -> SynthProfile:
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    cc_map: dict[int, CcParamMap] = {}
    for k, v in data.get("cc_to_vst_param", {}).items():
        if isinstance(v, str):
            cc_map[int(k)] = CcParamMap(param=v)
        else:
            cc_map[int(k)] = CcParamMap(
                param=str(v["param"]),
                mode=str(v.get("mode", "continuous")),
                choices=tuple(v.get("choices", ())),
                invert=bool(v.get("invert", False)),
            )

    cc_mode = str(data.get("cc_mode", "native"))
    if cc_mode not in ("native", "vst_param"):
        raise ValueError(f"Invalid cc_mode {cc_mode!r} in {p}")

    return SynthProfile(
        id=str(data["id"]),
        name=str(data["name"]),
        vst3_path=str(data["vst3_path"]),
        midi_channel=int(data.get("midi_channel", 1)),
        cc_mode=cc_mode,
        sample_rate=int(data.get("sample_rate", 48000)),
        settle_ms=int(data.get("settle_ms", 250)),
        pre_roll_s=float(data.get("pre_roll_s", 0.15)),
        post_roll_s=float(data.get("post_roll_s", 0.25)),
        mono_hardware=bool(data.get("mono_hardware", False)),
        vsti_channel_mode=str(data.get("vsti_channel_mode", "stereo")),
        appdata_state_dir=str(data.get("appdata_state_dir", "")),
        default_midi_port_hint=str(data.get("default_midi_port_hint", "")),
        patch_dir=str(data.get("patch_dir", "")),
        forward_unmapped_ccs=bool(data.get("forward_unmapped_ccs", True)),
        vst_init_params=dict(data.get("vst_init_params", {})),
        cc_to_vst_param=cc_map,
        init_ccs=_parse_cc_settings(data.get("init_ccs", [])),
        post_pc_ccs=_parse_cc_settings(data.get("post_pc_ccs", [])),
        notes=str(data.get("notes", "")),
    )


def load_suite(path: str | Path, default_channel: int = 1) -> TestSuite:
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    cases: list[TestCase] = []
    seen_ids: set[str] = set()
    for raw in data["cases"]:
        cid = str(raw["id"])
        if cid in seen_ids:
            raise ValueError(f"Duplicate test case id {cid!r} in {p}")
        seen_ids.add(cid)

        events = _expand_events(raw["events"], default_channel=default_channel)
        aw = raw.get("analysis_window")
        window = (float(aw[0]), float(aw[1])) if aw is not None else None

        expected_note = raw.get("expected_midi_note")
        if expected_note is None:
            for e in events:
                if e.kind == "note_on":
                    expected_note = e.note
                    break

        setup_sysex = _parse_sysex(raw["setup_sysex"]) if raw.get("setup_sysex") else b""
        cases.append(
            TestCase(
                id=cid,
                name=str(raw["name"]),
                category=str(raw.get("category", "general")),
                description=str(raw.get("description", "")),
                duration_s=float(raw["duration_s"]),
                events=events,
                setup_ccs=_parse_cc_settings(raw.get("setup_ccs", [])),
                setup_sysex=setup_sysex,
                use_init_ccs=bool(raw.get("use_init_ccs", not bool(setup_sysex))),
                is_calibration=bool(raw.get("is_calibration", False)),
                program=int(raw["program"]) if raw.get("program") is not None else None,
                bank_msb=int(raw["bank_msb"]) if raw.get("bank_msb") is not None else None,
                bank_lsb=int(raw["bank_lsb"]) if raw.get("bank_lsb") is not None else None,
                vst_setup_params=dict(raw.get("vst_setup_params", {})),
                analysis_window=window,
                expected_midi_note=int(expected_note) if expected_note is not None else None,
                anchor_note=int(raw["anchor_note"]) if raw.get("anchor_note") is not None else None,
            )
        )

    return TestSuite(
        id=str(data["id"]),
        name=str(data["name"]),
        profile_id=str(data["profile_id"]),
        description=str(data.get("description", "")),
        cases=tuple(cases),
    )


def filter_cases(suite: TestSuite, case_ids: list[str] | None) -> list[TestCase]:
    if not case_ids:
        return list(suite.cases)
    wanted = set(case_ids)
    matched = [c for c in suite.cases if c.id in wanted]
    missing = wanted - {c.id for c in matched}
    if missing:
        raise ValueError(f"Unknown case id(s): {', '.join(sorted(missing))}")
    return matched
