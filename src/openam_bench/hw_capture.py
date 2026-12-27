"""Hardware capture engine: plays MIDI test suites to real synths and records audio interface input."""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf

from .midi_io import WinMidiOut, play_scheduled_events, resolve_midi_output, sleep_until
from .schema import SynthProfile, TestCase, TestSuite, filter_cases


@dataclass(frozen=True)
class AudioInputInfo:
    index: int
    name: str
    max_input_channels: int
    default_samplerate: float
    hostapi: str


def list_audio_inputs() -> list[AudioInputInfo]:
    inputs: list[AudioInputInfo] = []
    for idx, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            ha = sd.query_hostapis(d["hostapi"])["name"]
            inputs.append(
                AudioInputInfo(
                    index=idx,
                    name=str(d["name"]),
                    max_input_channels=int(d["max_input_channels"]),
                    default_samplerate=float(d["default_samplerate"]),
                    hostapi=str(ha),
                )
            )
    return inputs


def resolve_audio_input(selector: str | int, prefer_hostapi: str | None = "Windows WASAPI") -> AudioInputInfo:
    inputs = list_audio_inputs()
    if not inputs:
        raise RuntimeError("No audio input devices found.")
    if isinstance(selector, int) or (isinstance(selector, str) and selector.isdigit()):
        idx = int(selector)
        for d in inputs:
            if d.index == idx:
                return d
        raise ValueError(f"Audio input index {idx} not found.")

    needle = str(selector).lower()
    matches = [d for d in inputs if needle in d.name.lower()]
    if not matches:
        avail = [f"[{d.index}] {d.name} ({d.hostapi})" for d in inputs]
        raise ValueError(f"Audio input {selector!r} not found. Available: {avail}")
    if len(matches) == 1:
        return matches[0]
    if prefer_hostapi:
        preferred = [d for d in matches if d.hostapi.lower() == prefer_hostapi.lower()]
        if len(preferred) == 1:
            return preferred[0]
    avail = [f"[{d.index}] {d.name} ({d.hostapi}, in={d.max_input_channels})" for d in matches]
    raise ValueError(f"Ambiguous audio input {selector!r}; pass numeric index. Matches: {avail}")


def parse_channel_map(spec: str | None) -> tuple[int, ...]:
    """Parse 1-based channel selection like '1,2' or '3,4' or '1' into 0-based indices."""
    if not spec:
        return (0, 1)
    chans = tuple(int(tok.strip()) - 1 for tok in spec.split(",") if tok.strip())
    if not chans or any(c < 0 for c in chans):
        raise ValueError(f"Invalid --channels value {spec!r}; use 1-based indices like '1,2' or '1'.")
    return chans


def _send_case_setup(
    midi_out: WinMidiOut,
    profile: SynthProfile,
    case: TestCase,
    cc_pace_ms: float = 2.0,
    prev_notes: set[int] | None = None,
) -> None:
    ch = profile.midi_channel
    ch0 = (ch - 1) & 0xF
    # Force-kill any long or infinite release tail from the previous case (Lead 3 ignores CC 123 alone)
    midi_out.send_cc(ch, 72, 0)
    midi_out.send_cc(ch, 64, 0)
    for n in sorted(prev_notes or ()):
        midi_out.send_bytes(bytes([0x80 | ch0, n & 0x7F, 0]))
    midi_out.all_notes_off(ch)
    time.sleep(0.06)
    # Reset pitch bend, mod wheel, channel aftertouch, and pan to neutral
    midi_out.send_bytes(bytes([0xE0 | ch0, 0x00, 0x40]))
    midi_out.send_cc(ch, 1, 0)
    midi_out.send_bytes(bytes([0xD0 | ch0, 0]))
    midi_out.send_cc(ch, 10, 64)

    if case.setup_sysex:
        midi_out.send_bytes(case.setup_sysex[:261])
        time.sleep(profile.settle_ms / 1000.0)
        for setting in profile.post_pc_ccs:
            midi_out.send_cc(ch, setting.cc, setting.val)
            time.sleep(cc_pace_ms / 1000.0)

    if case.bank_msb is not None:
        midi_out.send_cc(ch, 0, case.bank_msb)
        time.sleep(cc_pace_ms / 1000.0)
    if case.bank_lsb is not None:
        midi_out.send_cc(ch, 32, case.bank_lsb)
        time.sleep(cc_pace_ms / 1000.0)
    if case.program is not None:
        midi_out.send_bytes(bytes([0xC0 | ch0, case.program & 0x7F]))
        time.sleep(0.05)
        for setting in profile.post_pc_ccs:
            midi_out.send_cc(ch, setting.cc, setting.val)
            time.sleep(cc_pace_ms / 1000.0)

    if case.use_init_ccs:
        for setting in profile.init_ccs:
            midi_out.send_cc(ch, setting.cc, setting.val)
            time.sleep(cc_pace_ms / 1000.0)

    # Silently latch hardware's last-played pitch BEFORE setup_ccs turns Portamento ON,
    # eliminating cross-case pitch bleed on the first note of portamento tests.
    if case.anchor_note is not None:
        note = max(0, min(127, int(case.anchor_note)))
        midi_out.send_bytes(bytes([0x90 | ch0, note, 64]))
        time.sleep(0.025)
        midi_out.send_bytes(bytes([0x80 | ch0, note, 0]))
        midi_out.all_notes_off(ch)
        time.sleep(0.06)

    for setting in case.setup_ccs:
        midi_out.send_cc(ch, setting.cc, setting.val)
        time.sleep(cc_pace_ms / 1000.0)


def _record_case(
    midi_out: WinMidiOut,
    audio_dev: AudioInputInfo,
    channels_0based: tuple[int, ...],
    sample_rate: int,
    profile: SynthProfile,
    case: TestCase,
    cc_pace_ms: float = 2.0,
    prev_notes: set[int] | None = None,
) -> tuple[np.ndarray, dict[str, float]]:
    _send_case_setup(midi_out, profile, case, cc_pace_ms=cc_pace_ms, prev_notes=prev_notes)
    time.sleep(0.08 if case.setup_sysex else (profile.settle_ms / 1000.0))

    needed_channels = max(channels_0based) + 1
    if needed_channels > audio_dev.max_input_channels:
        raise ValueError(
            f"Requested channel {needed_channels} exceeds {audio_dev.name!r} max_input_channels="
            f"{audio_dev.max_input_channels}. Try an 8-ch MME/DirectSound/WDM-KS device index."
        )

    total_s = profile.pre_roll_s + case.duration_s + profile.post_roll_s
    total_frames = int(round(total_s * sample_rate))
    chunks: list[np.ndarray] = []
    overflow_count = 0

    def callback(indata: np.ndarray, frames: int, time_info: object, status: sd.CallbackFlags) -> None:
        nonlocal overflow_count
        if status.input_overflow:
            overflow_count += 1
        chunks.append(indata.copy())

    with sd.InputStream(
        device=audio_dev.index,
        channels=needed_channels,
        samplerate=sample_rate,
        dtype="float32",
        blocksize=2048,
        latency="high",
        callback=callback,
    ):
        t_start = time.perf_counter()
        t_zero = t_start + profile.pre_roll_s
        play_scheduled_events(midi_out, case.events, t_zero)
        sleep_until(t_start + total_s + 0.15)

    ch0 = (profile.midi_channel - 1) & 0xF
    case_notes = {ev.note for ev in case.events if ev.kind == "note_on"}
    midi_out.send_cc(profile.midi_channel, 64, 0)
    for n in sorted(case_notes):
        midi_out.send_bytes(bytes([0x80 | ch0, n & 0x7F, 0]))
    midi_out.all_notes_off(profile.midi_channel)

    raw = np.concatenate(chunks, axis=0) if chunks else np.zeros((total_frames, needed_channels), dtype=np.float32)
    if raw.shape[0] < total_frames:
        pad = np.zeros((total_frames - raw.shape[0], raw.shape[1]), dtype=np.float32)
        raw = np.concatenate([raw, pad], axis=0)
    else:
        raw = raw[:total_frames]

    selected = raw[:, list(channels_0based)]
    if selected.shape[1] == 1:
        # Duplicate mono input to 2-ch stereo for consistent downstream analysis
        selected = np.repeat(selected, 2, axis=1)

    peak = float(np.max(np.abs(selected)))
    rms = float(np.sqrt(np.mean(selected**2)))
    noise_start = min(int(0.06 * sample_rate), max(0, int(profile.pre_roll_s * 0.4 * sample_rate)))
    noise_end = max(noise_start + 1, int(profile.pre_roll_s * 0.9 * sample_rate))
    noise_rms = float(np.sqrt(np.mean(selected[noise_start:noise_end] ** 2)))
    stats = {
        "peak": peak,
        "peak_dbfs": 20.0 * float(np.log10(max(peak, 1e-9))),
        "rms": rms,
        "rms_dbfs": 20.0 * float(np.log10(max(rms, 1e-9))),
        "noise_floor_dbfs": 20.0 * float(np.log10(max(noise_rms, 1e-9))),
        "clipped": bool(peak >= 0.99),
        "input_overflows": overflow_count,
    }
    return selected, stats


def capture_suite(
    profile: SynthProfile,
    suite: TestSuite,
    out_dir: str | Path,
    midi_port: str | int,
    audio_device: str | int,
    channels: str | None = None,
    sample_rate: int | None = None,
    case_ids: list[str] | None = None,
    cc_pace_ms: float = 2.0,
    resume: bool = False,
) -> Path:
    midi_info = resolve_midi_output(midi_port)
    audio_info = resolve_audio_input(audio_device)
    ch_map = parse_channel_map(channels)
    sr = int(sample_rate or profile.sample_rate)
    cases = filter_cases(suite, case_ids)

    hw_dir = Path(out_dir) / "hw"
    hw_dir.mkdir(parents=True, exist_ok=True)

    case_records: dict[str, dict] = {}
    meta_path = hw_dir / "capture_meta.json"
    if meta_path.exists():
        try:
            existing = json.loads(meta_path.read_text(encoding="utf-8"))
            case_records.update(existing.get("cases", {}))
        except Exception:
            pass

    print(
        f"Hardware capture: profile={profile.id}, suite={suite.id}, cases={len(cases)}\n"
        f"  MIDI Out : [{midi_info.index}] {midi_info.name} (ch {profile.midi_channel})\n"
        f"  Audio In : [{audio_info.index}] {audio_info.name} ({audio_info.hostapi}), "
        f"ch={[c + 1 for c in ch_map]}, sr={sr} Hz"
    )

    with WinMidiOut(midi_info) as midi_out:
        prev_notes: set[int] = set()
        for i, case in enumerate(cases, start=1):
            wav_path = hw_dir / f"{case.id}.wav"
            if resume and wav_path.exists() and case.id in case_records:
                print(f"  [{i:03d}/{len(cases):03d}] {case.id:<28s} (cached, skipping)")
                continue
            print(f"  [{i:03d}/{len(cases):03d}] {case.id:<28s} ({case.duration_s:.2f}s) ... ", end="", flush=True)
            audio, stats = _record_case(
                midi_out=midi_out,
                audio_dev=audio_info,
                channels_0based=ch_map,
                sample_rate=sr,
                profile=profile,
                case=case,
                cc_pace_ms=cc_pace_ms,
                prev_notes=prev_notes,
            )
            prev_notes = {ev.note for ev in case.events if ev.kind == "note_on"}
            sf.write(wav_path, audio, sr, subtype="PCM_24")
            case_records[case.id] = {
                "wav": wav_path.name,
                "duration_s": case.duration_s,
                "pre_roll_s": profile.pre_roll_s,
                "post_roll_s": profile.post_roll_s,
                **stats,
            }
            # Periodically flush metadata so partial sessions can always resume cleanly
            if i % 10 == 0:
                meta_partial = {
                    "captured_at_utc": datetime.now(timezone.utc).isoformat(),
                    "profile_id": profile.id,
                    "suite_id": suite.id,
                    "sample_rate": sr,
                    "midi_port": asdict(midi_info),
                    "audio_device": asdict(audio_info),
                    "channels_1based": [c + 1 for c in ch_map],
                    "pre_roll_s": profile.pre_roll_s,
                    "post_roll_s": profile.post_roll_s,
                    "cases": case_records,
                }
                meta_path.write_text(json.dumps(meta_partial, indent=2), encoding="utf-8")
            warn = " [CLIPPED!]" if stats["clipped"] else ""
            if stats["peak"] < 0.005:
                warn += " [VERY QUIET / SILENT!]"
            if stats["noise_floor_dbfs"] > -80.0:
                warn += " [HIGH NOISE FLOOR — check hidden chorus / Windows Listen loopback]"
            if stats["input_overflows"] > 0:
                warn += f" [OVERFLOW x{stats['input_overflows']}]"
            print(f"peak={stats['peak_dbfs']:6.1f} dBFS, noise={stats['noise_floor_dbfs']:6.1f} dBFS{warn}")

    meta = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "profile_id": profile.id,
        "suite_id": suite.id,
        "sample_rate": sr,
        "midi_port": asdict(midi_info),
        "audio_device": asdict(audio_info),
        "channels_1based": [c + 1 for c in ch_map],
        "pre_roll_s": profile.pre_roll_s,
        "post_roll_s": profile.post_roll_s,
        "cases": case_records,
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return hw_dir


def level_check(
    profile: SynthProfile,
    midi_port: str | int,
    audio_device: str | int,
    channels: str | None = None,
    sample_rate: int | None = None,
    note: int = 60,
) -> dict[str, float]:
    """Play a single 1-second Init Saw note on hardware and report peak/RMS/noise levels."""
    from .schema import MidiMessageSpec

    midi_info = resolve_midi_output(midi_port)
    audio_info = resolve_audio_input(audio_device)
    ch_map = parse_channel_map(channels)
    sr = int(sample_rate or profile.sample_rate)

    probe = TestCase(
        id="level_check",
        name="Level Check",
        category="calibration",
        description="Preamp gain calibration note",
        duration_s=1.0,
        events=(
            MidiMessageSpec(t=0.05, kind="note_on", channel=profile.midi_channel, note=note, vel=100),
            MidiMessageSpec(t=0.75, kind="note_off", channel=profile.midi_channel, note=note, vel=0),
        ),
    )
    with WinMidiOut(midi_info) as midi_out:
        _, stats = _record_case(midi_out, audio_info, ch_map, sr, profile, probe)
    return stats
