"""Offline deterministic VST3 synth renderer powered by Spotify pedalboard."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pedalboard
import soundfile as sf

from .schema import CcParamMap, MidiMessageSpec, SynthProfile, TestCase, TestSuite, filter_cases


def resolve_vst3_binary(path: str | Path) -> Path:
    """Resolve a .vst3 bundle directory to its platform binary for pedalboard.load_plugin()."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"VST3 path does not exist: {p}")
    if sys.platform == "win32" and p.is_dir():
        inner_dir = p / "Contents" / "x86_64-win"
        if inner_dir.is_dir():
            candidates = list(inner_dir.glob("*.vst3"))
            if candidates:
                return candidates[0]
    return p


def _apply_vst_param_value(plugin: Any, param_name: str, value: Any) -> None:
    if param_name not in plugin.parameters:
        raise KeyError(f"VST3 parameter {param_name!r} not found in plugin (available: {list(plugin.parameters)[:12]}...)")
    param = plugin.parameters[param_name]
    if isinstance(value, str) or isinstance(value, bool):
        setattr(plugin, param_name, value)
    elif isinstance(value, (int, float)):
        # If range is present and value is outside 0..1 or param has discrete numeric valid_values, set via attribute or raw_value
        lo, hi, _ = param.range
        if lo is not None and hi is not None:
            if value < 0.0 or value > 1.0 or (hi > 1.0 and isinstance(value, int)):
                setattr(plugin, param_name, value)
            else:
                param.raw_value = float(value)
        else:
            param.raw_value = float(value)
    else:
        setattr(plugin, param_name, value)


def _apply_cc_as_vst_param(plugin: Any, mapping: CcParamMap, cc_val: int) -> None:
    v = max(0, min(127, int(cc_val)))
    norm = v / 127.0
    if mapping.invert:
        norm = 1.0 - norm
    param = plugin.parameters[mapping.param]

    if mapping.mode == "boolean":
        setattr(plugin, mapping.param, bool(v >= 64 if not mapping.invert else v < 64))
        return

    if mapping.mode == "choice_raw":
        choices = mapping.choices if mapping.choices else tuple(param.valid_values)
        n = len(choices)
        if n <= 1:
            return
        idx = max(0, min(n - 1, v))
        setattr(plugin, mapping.param, choices[idx])
        return

    if mapping.mode == "choice":
        choices = mapping.choices if mapping.choices else tuple(param.valid_values)
        n = len(choices)
        if n <= 1:
            return
        idx = min(n - 1, int(norm * n)) if v < 127 else n - 1
        setattr(plugin, mapping.param, choices[idx])
        return

    # Continuous: matches JUCE MidiCcMapping::applyCc (normalized = val / 127.0f)
    param.raw_value = float(norm)


def _render_chunked_vst(
    plugin: Any,
    profile: SynthProfile,
    case: TestCase,
    sample_rate: int,
) -> np.ndarray:
    """Render one test case deterministically, matching hardware setup + timed MIDI/CC events."""
    # 1. Fresh audio engine reset + short warmup to flush any constructor pendingSet
    _ = plugin([], duration=0.02, sample_rate=sample_rate, num_channels=2, reset=True)

    # 2. Apply baseline VST init parameters (e.g., volume, quality)
    for k, v in profile.vst_init_params.items():
        _apply_vst_param_value(plugin, k, v)
    for k, v in case.vst_setup_params.items():
        _apply_vst_param_value(plugin, k, v)

    # 3. Build setup MIDI messages & VST parameter updates
    ch = profile.midi_channel
    setup_midi: list[tuple[bytes, float]] = [
        (bytes([0xB0 | ((ch - 1) & 0xF), 64, 0]), 0.0),
        (bytes([0xB0 | ((ch - 1) & 0xF), 123, 0]), 0.0),
        (bytes([0xE0 | ((ch - 1) & 0xF), 0x00, 0x40]), 0.0),
        (bytes([0xB0 | ((ch - 1) & 0xF), 1, 0]), 0.0),
    ]
    if case.bank_msb is not None:
        setup_midi.append((bytes([0xB0 | ((ch - 1) & 0xF), 0, case.bank_msb & 0x7F]), 0.0))
    if case.bank_lsb is not None:
        setup_midi.append((bytes([0xB0 | ((ch - 1) & 0xF), 32, case.bank_lsb & 0x7F]), 0.0))
    if case.program is not None:
        setup_midi.append((bytes([0xC0 | ((ch - 1) & 0xF), case.program & 0x7F]), 0.002))

    # Process program change before CC overrides if needed
    if case.program is not None:
        _ = plugin(setup_midi, duration=0.03, sample_rate=sample_rate, num_channels=2, reset=False)
        setup_midi = []

    cc_list = list(profile.init_ccs if case.use_init_ccs else ()) + list(case.setup_ccs)
    for idx, setting in enumerate(cc_list):
        if profile.cc_mode == "vst_param" and setting.cc in profile.cc_to_vst_param:
            _apply_cc_as_vst_param(plugin, profile.cc_to_vst_param[setting.cc], setting.val)
        else:
            t_cc = min(0.04, idx * 0.0005)
            setup_midi.append((bytes([0xB0 | ((ch - 1) & 0xF), setting.cc & 0x7F, setting.val & 0x7F]), t_cc))

    # Let parameter smoothers settle in silence (matching hardware settle_ms, capped for speed)
    settle_s = max(0.06, min(0.25, profile.settle_ms / 1000.0))
    _ = plugin(setup_midi, duration=settle_s, sample_rate=sample_rate, num_channels=2, reset=False)

    # 4. Separate timeline into real MIDI events vs parameter-mapped CCs (for vst_param mode)
    total_s = case.duration_s + profile.post_roll_s
    param_events: list[tuple[float, CcParamMap, int]] = []
    midi_events: list[tuple[float, bytes]] = []

    for ev in case.events:
        if ev.kind == "cc" and profile.cc_mode == "vst_param" and ev.cc in profile.cc_to_vst_param:
            param_events.append((ev.t, profile.cc_to_vst_param[ev.cc], ev.val))
        else:
            midi_events.append((ev.t, ev.to_bytes()))

    # Fast path: no mid-case VST param updates -> single process call!
    if not param_events:
        msgs = [(b, t) for (t, b) in midi_events]
        audio = plugin(msgs, duration=total_s, sample_rate=sample_rate, num_channels=2, reset=False)
        return audio.T.astype(np.float32)  # (frames, 2)

    # Chunked path: split at every unique parameter change timestamp while keeping voices alive (reset=False)
    breakpoints = sorted({0.0, total_s} | {t for (t, _, _) in param_events if 0.0 < t < total_s})
    # Group parameter updates by timestamp
    param_at_t: dict[float, list[tuple[CcParamMap, int]]] = {}
    for t, mapping, val in param_events:
        param_at_t.setdefault(t, []).append((mapping, val))

    # Apply any param events at t == 0.0 before first chunk
    for mapping, val in param_at_t.get(0.0, []):
        _apply_cc_as_vst_param(plugin, mapping, val)

    rendered_chunks: list[np.ndarray] = []
    for i in range(len(breakpoints) - 1):
        t0 = breakpoints[i]
        t1 = breakpoints[i + 1]
        if i > 0:
            for mapping, val in param_at_t.get(t0, []):
                _apply_cc_as_vst_param(plugin, mapping, val)
        chunk_dur = t1 - t0
        if chunk_dur <= 1e-6:
            continue
        is_last = i == len(breakpoints) - 2
        chunk_msgs = [
            (b, max(0.0, t - t0))
            for (t, b) in midi_events
            if (t0 <= t <= t1 if is_last else t0 <= t < t1)
        ]
        chunk_audio = plugin(chunk_msgs, duration=chunk_dur, sample_rate=sample_rate, num_channels=2, reset=False)
        rendered_chunks.append(chunk_audio.T.astype(np.float32))

    # Release all notes at end of case so state doesn't bleed
    _ = plugin([(bytes([0xB0 | ((ch - 1) & 0xF), 123, 0]), 0.0)], duration=0.01, sample_rate=sample_rate, num_channels=2, reset=False)

    return np.concatenate(rendered_chunks, axis=0) if rendered_chunks else np.zeros((int(total_s * sample_rate), 2), dtype=np.float32)


def render_suite(
    profile: SynthProfile,
    suite: TestSuite,
    out_dir: str | Path,
    vst3_path: str | Path | None = None,
    sample_rate: int | None = None,
    case_ids: list[str] | None = None,
) -> Path:
    binary = resolve_vst3_binary(vst3_path or profile.vst3_path)
    sr = int(sample_rate or profile.sample_rate)
    cases = filter_cases(suite, case_ids)

    vsti_dir = Path(out_dir) / "vsti"
    vsti_dir.mkdir(parents=True, exist_ok=True)

    print(
        f"VST3 offline render: profile={profile.id}, suite={suite.id}, cases={len(cases)}\n"
        f"  VST3 Binary: {binary}\n"
        f"  CC Mode    : {profile.cc_mode}, sr={sr} Hz"
    )

    plugin = pedalboard.load_plugin(str(binary))
    case_records: dict[str, dict] = {}
    meta_path = vsti_dir / "render_meta.json"
    if meta_path.exists():
        try:
            existing = json.loads(meta_path.read_text(encoding="utf-8"))
            case_records.update(existing.get("cases", {}))
        except Exception:
            pass

    for i, case in enumerate(cases, start=1):
        audio = _render_chunked_vst(plugin, profile, case, sample_rate=sr)
        wav_path = vsti_dir / f"{case.id}.wav"
        sf.write(wav_path, audio, sr, subtype="PCM_24")

        peak = float(np.max(np.abs(audio)))
        rms = float(np.sqrt(np.mean(audio**2)))
        case_records[case.id] = {
            "wav": wav_path.name,
            "duration_s": case.duration_s,
            "post_roll_s": profile.post_roll_s,
            "peak": peak,
            "peak_dbfs": 20.0 * float(np.log10(max(peak, 1e-9))),
            "rms": rms,
            "rms_dbfs": 20.0 * float(np.log10(max(rms, 1e-9))),
        }
        print(
            f"  [{i:02d}/{len(cases):02d}] {case.id:<28s} "
            f"peak={case_records[case.id]['peak_dbfs']:6.1f} dBFS  rms={case_records[case.id]['rms_dbfs']:6.1f} dBFS"
        )

    meta = {
        "rendered_at_utc": datetime.now(timezone.utc).isoformat(),
        "profile_id": profile.id,
        "suite_id": suite.id,
        "sample_rate": sr,
        "vst3_binary": str(binary),
        "cc_mode": profile.cc_mode,
        "cases": case_records,
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return vsti_dir


def inspect_vst3(path: str | Path) -> dict[str, Any]:
    binary = resolve_vst3_binary(path)
    plugin = pedalboard.load_plugin(str(binary))
    params = {}
    for k, v in plugin.parameters.items():
        params[k] = {
            "range": v.range,
            "num_valid_values": len(v.valid_values),
            "sample_values": list(v.valid_values[:8]),
        }
    return {"binary": str(binary), "param_count": len(params), "parameters": params}
