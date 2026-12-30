"""Offline deterministic VST3 synth renderer powered by Spotify pedalboard."""

from __future__ import annotations

import json
import os
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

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
    lo, hi, _ = param.range
    valid_values = tuple(getattr(param, "valid_values", ()) or ())
    if isinstance(value, bool):
        setattr(plugin, param_name, value)
        return
    if isinstance(value, str):
        if valid_values and value not in valid_values:
            raise ValueError(f"Invalid choice {value!r} for {param_name!r}; expected one of {valid_values[:8]}")
        setattr(plugin, param_name, value)
        return
    # Guard against passing an int (e.g. 1 instead of '1 CT') or out-of-range float to a string-choice param;
    # normalized floats in [0.0, 1.0] (e.g. tune=0.5) remain valid raw_value assignments.
    if lo is None and hi is None and valid_values and (isinstance(value, int) or value < 0.0 or value > 1.0):
        raise ValueError(f"Parameter {param_name!r} requires a choice string (e.g. {valid_values[0]!r}), got {value!r}")
    if isinstance(value, (int, float)):
        if lo is not None and hi is not None and (
            (np.isfinite(lo) and lo < 0.0) or value < 0.0 or value > 1.0 or (hi > 1.0 and isinstance(value, int))
        ):
            setattr(plugin, param_name, value)
            return
        param.raw_value = float(value)
        return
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

    if mapping.mode == "int_raw":
        lo, hi, _ = param.range
        lo_i = int(lo) if lo is not None else 0
        hi_i = int(hi) if hi is not None else 127
        setattr(plugin, mapping.param, float(max(lo_i, min(hi_i, v))))
        return

    if mapping.mode == "u8_cc2x":
        prm = 255 if v >= 127 else v * 2
        if mapping.invert:
            prm = 255 - prm
        param.raw_value = float(prm / 255.0)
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


# Maps SH-01A .PRM field names to OpenAM-01 VST3 parameter names & choice tables
_SH01A_PRM_MAP: dict[str, tuple[str, tuple[Any, ...] | None]] = {
    "LfoRate":        ("lfo_rate", None),
    "LfoMode":        ("lfo_mode", ("ORIGINAL", "ADVANCED")),
    "LfoWaveform":    ("lfo_wave", ("SAW", "REV SAW", "TRIANGLE", "SQUARE", "RANDOM", "NOISE")),
    "VcoModDepth":    ("vco_mod", None),
    "VcoRange":       ("vco_range", ("64'", "32'", "16'", "8'", "4'", "2'")),
    "VcoPulseWidth":  ("pulse_width", None),
    "VcoPwmSource":   ("pwm_source", ("ENV", "MAN", "LFO")),
    "MixPwmLevel":    ("pulse_level", None),
    "MixSawLevel":    ("saw_level", None),
    "MixSubLevel":    ("sub_osc_level", None),
    "MixSubType":     ("sub_osc_type", ("2 OCT PULSE", "2 OCT DOWN", "1 OCT DOWN")),
    "MixNoiseLevel":  ("noise_level", None),
    "VcfCutoff":      ("vcf_freq", None),
    "VcfResonance":   ("vcf_res", None),
    "VcfEnvDepth":    ("vcf_env", None),
    "VcfModDepth":    ("vcf_mod", None),
    "VcfKeyFollow":   ("vcf_kybd", None),
    "VcaEnvMode":     ("vca_mode", ("GATE", "ENV")),
    "EnvTrgMode":     ("env_trigger", ("LFO", "GATE", "GATE+TRIG")),
    "EnvAttack":      ("env_attack", None),
    "EnvDecay":       ("env_decay", None),
    "EnvSustain":     ("env_sustain", None),
    "EnvRelease":     ("env_release", None),
    "AsgnMode":       ("assign_mode", ("MONO", "UNISON", "POLY", "CHORD")),
    "BendDepthVco":   ("bender_vco", None),
    "BendDepthVcf":   ("bender_vcf", None),
    "ModDepth":       ("mod_depth", None),
    "PortamentoMode": ("portamento_mode", ("OFF", "ON", "AUTO")),
    "PortamentoTime": ("portamento_time", None),
    "NoiseMode":      ("noise_mode", ("ORIGINAL", "VARIATION")),
}


def _apply_sh01a_prm_patch(plugin: Any, patch_dir: Path, program_idx: int) -> bool:
    bank = program_idx // 8 + 1
    slot = program_idx % 8 + 1
    prm = patch_dir / f"SH01A_PATCH{bank}_{slot:02d}.PRM"
    if not prm.exists():
        return False
    # Reset chord voices first
    for idx in (2, 3, 4):
        setattr(plugin, f"chord_voice_{idx}", False)
        setattr(plugin, f"chord_shift_{idx}", 0)
    for line in prm.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip()
        if k.startswith("AsgnChord "):
            voice_num = int(k.split()[1])
            sw = 0
            shift = 0
            for part in v.split(","):
                if "=" in part:
                    pk, pv = part.split("=", 1)
                    if pk.strip() == "SW":
                        sw = int(pv.strip())
                    elif pk.strip() == "SHIFT":
                        shift = int(pv.strip())
            setattr(plugin, f"chord_voice_{voice_num}", bool(sw))
            setattr(plugin, f"chord_shift_{voice_num}", shift)
            continue
        if k in _SH01A_PRM_MAP:
            pname, choices = _SH01A_PRM_MAP[k]
            iv = int(v)
            if choices is not None:
                setattr(plugin, pname, choices[max(0, min(len(choices) - 1, iv))])
            else:
                plugin.parameters[pname].raw_value = max(0.0, min(1.0, iv / 255.0))
    return True


# Maps JP-08 .PRM field names to OpenAM-08 UPPER VST3 parameter names & choice/int tables
_JP08_PRM_MAP: dict[str, tuple[str, str, tuple[Any, ...] | None]] = {
    "LFO RATE":         ("upper_lfo_rate", "cont", None),
    "LFO DELAY TIME":   ("upper_lfo_delay_time", "cont", None),
    "LFO WAVE":         ("upper_lfo_wave", "choice", ("SINE", "TRIANGLE", "SAW", "SQUARE", "RANDOM", "NOISE")),
    "OSC LFO MOD":      ("upper_vco_lfo_mod", "cont", None),
    "OSC ENV MOD":      ("upper_vco_env_mod", "cont", None),
    "OSC FREQ MOD DST": ("upper_freq_mod", "choice", ("VCO-2", "VCO-1+2", "VCO-1")),
    "PWM":              ("upper_pulse_width_mod", "cont", None),
    "PWM SOURCE":       ("upper_pwm_source", "choice", ("ENV-1", "MANUAL", "LFO")),
    "OSC1 CROSS MOD":   ("upper_cross_mod", "cont", None),
    "OSC1 RANGE":       ("upper_vco_1_range", "choice", ("64'", "32'", "16'", "8'", "4'", "2'")),
    "OSC1 WAVE":        ("upper_vco_1_wave", "choice", ("SINE", "TRIANGLE", "SAW", "PULSE", "SQUARE", "NOISE")),
    "OSC2 SYNC":        ("upper_sync", "choice", (False, True)),
    "OSC2 RANGE":       ("upper_vco_2_range", "cont", None),
    "OSC2 TUNE":        ("upper_vco_2_tune", "cont", None),
    "OSC2 WAVE":        ("upper_vco_2_wave", "choice", ("SINE", "SAW", "PULSE", "LO SINE", "LO SAW", "LO PULSE")),
    "MIX BALANCE":      ("upper_source_mix", "cont", None),
    "HPF":              ("upper_hpf_cutoff", "cont", None),
    "CUTOFF":           ("upper_vcf_cutoff", "cont", None),
    "RESONANCE":        ("upper_vcf_resonance", "cont", None),
    "FLT LPF SLOPE":    ("upper_vcf_slope", "choice", (-24.0, -12.0)),
    "FLT ENV MOD":      ("upper_vcf_env_mod", "cont", None),
    "FLT ENV MOD SRC":  ("upper_vcf_env_source", "choice", ("ENV-2", "ENV-1")),
    "FLT LFO MOD":      ("upper_vcf_lfo_mod", "cont", None),
    "FLT KEY FOLLOW":   ("upper_vcf_key_follow", "cont", None),
    "AMP LEVEL":        ("upper_vca_level", "cont", None),
    "AMP LFO MOD":      ("upper_vca_lfo_mod", "int", None),
    "ENV1 ATTACK":      ("upper_env_1_attack", "cont", None),
    "ENV1 DECAY":       ("upper_env_1_decay", "cont", None),
    "ENV1 SUSTAIN":     ("upper_env_1_sustain", "cont", None),
    "ENV1 RELEASE":     ("upper_env_1_release", "cont", None),
    "ENV1 POLARITY":    ("upper_env_1_polarity", "choice", ("INVERT", "NORMAL")),
    "ENV2 ATTACK":      ("upper_env_2_attack", "cont", None),
    "ENV2 DECAY":       ("upper_env_2_decay", "cont", None),
    "ENV2 SUSTAIN":     ("upper_env_2_sustain", "cont", None),
    "ENV2 RELEASE":     ("upper_env_2_release", "cont", None),
    "ENV2 KEY FOLLOW":  ("upper_env_key_follow", "choice", ("OFF", "ENV-1", "ENV-2", "ENV-1+2")),
    "DELAY LEVEL":      ("upper_delay_level", "int", None),
    "DELAY TIME":       ("upper_delay_time", "int", None),
    "DELAY FEEDBACK":   ("upper_delay_feedback", "int", None),
    "PORTA SW":         ("upper_portamento", "choice", (False, True)),
    "PORTA TIME":       ("upper_portamento_time", "cont", None),
    "ASSIGN MODE":      ("upper_assign_mode", "choice", ("POLY1", "POLY2", "SOLO", "UNISON")),
    "BEND RANGE":       ("upper_bend_range", "int", None),
}


def _apply_jp08_prm_patch(plugin: Any, patch_dir: Path, program_idx: int) -> bool:
    prm = patch_dir / f"JP08_PATCH{program_idx + 1}.PRM"
    if not prm.exists():
        return False
    for line in prm.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if "(" not in s or not s.endswith(");"):
            continue
        k, rest = s.split("(", 1)
        k = k.strip()
        v = rest[:-2].strip()
        if k not in _JP08_PRM_MAP or not v.lstrip("-").isdigit():
            continue
        pname, kind, choices = _JP08_PRM_MAP[k]
        iv = int(v)
        if kind == "choice" and choices is not None:
            setattr(plugin, pname, choices[max(0, min(len(choices) - 1, iv))])
        elif kind == "int":
            lo, hi, _ = plugin.parameters[pname].range
            lo_i = int(lo) if lo is not None else 0
            hi_i = int(hi) if hi is not None else 255
            setattr(plugin, pname, float(max(lo_i, min(hi_i, iv))))
        else:
            plugin.parameters[pname].raw_value = max(0.0, min(1.0, iv / 255.0))
    return True


_PRM_LOADERS = {
    "sh01a": _apply_sh01a_prm_patch,
    "jp08": _apply_jp08_prm_patch,
}


_JUCE_B64 = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"


def _wrap_juce_vst3_raw_state(payload: bytes) -> bytes:
    """Wrap raw setStateInformation bytes in JUCE VST3PluginInstance's VC2!/<VST3PluginState> envelope."""
    n_chars = ((len(payload) << 3) + 5) // 6
    bits = int.from_bytes(payload, "little")
    b64 = f"{len(payload)}." + "".join(_JUCE_B64[(bits >> (i * 6)) & 0x3F] for i in range(n_chars))
    xml = (
        f'<?xml version="1.0" encoding="UTF-8"?> '
        f"<VST3PluginState><IComponent>{b64}</IComponent></VST3PluginState>"
    ).encode("utf-8")
    return b"VC2!" + len(xml).to_bytes(4, "little") + xml + b"\x00"


@contextmanager
def _isolated_plugin_session_state(appdata_state_dir: str) -> Iterator[None]:
    """Temporarily hide %APPDATA%/<dir> session & extended-preferences files so local DAW state never pollutes renders."""
    if not appdata_state_dir:
        yield
        return
    appdata = os.environ.get("APPDATA")
    if not appdata:
        yield
        return
    base_dir = Path(appdata) / appdata_state_dir
    targets = [base_dir / "last-state-plugin.bin", base_dir / "extended-preferences.xml"]
    saved: list[tuple[Path, bytes | None]] = []
    for p in targets:
        try:
            raw = p.read_bytes()
        except FileNotFoundError:
            raw = None
        saved.append((p, raw))
        if raw is not None:
            p.unlink(missing_ok=True)
    try:
        yield
    finally:
        for p, raw in saved:
            p.unlink(missing_ok=True)
            if raw is not None:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(raw)


def _render_chunked_vst(
    plugin: Any,
    profile: SynthProfile,
    case: TestCase,
    sample_rate: int,
) -> np.ndarray:
    """Render one test case deterministically, matching hardware setup + timed MIDI/CC events."""
    # 1. Fresh audio engine reset + short warmup to flush any constructor pendingSet
    _ = plugin([], duration=0.02, sample_rate=sample_rate, num_channels=2, reset=True)

    # 2. Apply baseline VST init parameters (e.g., volume, quality) and flush APVTS latch
    for k, v in profile.vst_init_params.items():
        _apply_vst_param_value(plugin, k, v)
    for k, v in case.vst_setup_params.items():
        _apply_vst_param_value(plugin, k, v)
    if case.setup_sysex:
        _ = plugin([], duration=0.02, sample_rate=sample_rate, num_channels=2, reset=False)

    # 3. Build setup MIDI messages & VST parameter updates
    ch = profile.midi_channel
    ch0 = (ch - 1) & 0xF
    settle_s = max(0.06, min(1.0, profile.settle_ms / 1000.0))
    setup_midi: list[tuple[bytes, float]] = [
        (bytes([0xB0 | ch0, 72, 0]), 0.0),
        (bytes([0xB0 | ch0, 64, 0]), 0.0),
        (bytes([0xB0 | ch0, 123, 0]), 0.0),
        (bytes([0xE0 | ch0, 0x00, 0x40]), 0.0),
        (bytes([0xB0 | ch0, 1, 0]), 0.0),
        (bytes([0xD0 | ch0, 0]), 0.0),
        (bytes([0xB0 | ch0, 10, 64]), 0.0),
    ]

    def _apply_cc_list(cc_items: tuple[Any, ...] | list[Any], msgs_out: list[tuple[bytes, float]]) -> None:
        for idx, setting in enumerate(cc_items):
            if profile.cc_mode == "vst_param" and setting.cc in profile.cc_to_vst_param:
                _apply_cc_as_vst_param(plugin, profile.cc_to_vst_param[setting.cc], setting.val)
            elif profile.cc_mode != "vst_param" or profile.forward_unmapped_ccs:
                t_cc = min(0.04, idx * 0.0005)
                msgs_out.append((bytes([0xB0 | ch0, setting.cc & 0x7F, setting.val & 0x7F]), t_cc))

    if case.setup_sysex:
        _ = plugin(setup_midi, duration=0.02, sample_rate=sample_rate, num_channels=2, reset=False)
        setup_midi = []
        plugin.raw_state = _wrap_juce_vst3_raw_state(case.setup_sysex)
        if profile.post_pc_ccs:
            _apply_cc_list(profile.post_pc_ccs, setup_midi)

    if case.bank_msb is not None:
        setup_midi.append((bytes([0xB0 | ch0, 0, case.bank_msb & 0x7F]), 0.0))
    if case.bank_lsb is not None:
        setup_midi.append((bytes([0xB0 | ch0, 32, case.bank_lsb & 0x7F]), 0.0))

    loaded_via_prm = False
    if case.program is not None:
        if profile.cc_mode == "vst_param" and profile.patch_dir:
            loader = _PRM_LOADERS.get(profile.id, _apply_sh01a_prm_patch)
            loaded_via_prm = loader(plugin, Path(profile.patch_dir), case.program)
        if not loaded_via_prm:
            setup_midi.append((bytes([0xC0 | ch0, case.program & 0x7F]), 0.002))
            _ = plugin(setup_midi, duration=0.03, sample_rate=sample_rate, num_channels=2, reset=False)
            setup_midi = []
        if profile.post_pc_ccs:
            _apply_cc_list(profile.post_pc_ccs, setup_midi)

    if case.anchor_note is not None:
        # Mirror hardware capture ordering: init_ccs (Porta OFF) -> anchor tap -> setup_ccs (Porta ON)
        if case.use_init_ccs:
            _apply_cc_list(profile.init_ccs, setup_midi)
        _ = plugin(setup_midi, duration=0.05, sample_rate=sample_rate, num_channels=2, buffer_size=64, reset=False)
        note = max(0, min(127, int(case.anchor_note)))
        anchor_msgs = [
            (bytes([0x90 | ch0, note, 64]), 0.0),
            (bytes([0x80 | ch0, note, 0]), 0.02),
            (bytes([0xB0 | ch0, 123, 0]), 0.025),
        ]
        _ = plugin(anchor_msgs, duration=0.08, sample_rate=sample_rate, num_channels=2, buffer_size=64, reset=False)
        setup_midi = []
        _apply_cc_list(case.setup_ccs, setup_midi)
    else:
        cc_list = list(profile.init_ccs if case.use_init_ccs else ()) + list(case.setup_ccs)
        _apply_cc_list(cc_list, setup_midi)

    for k, v in case.vst_setup_params.items():
        _apply_vst_param_value(plugin, k, v)

    # Hardware UART emulators (settle_ms >= 300) need full settle_s to clock 261-byte SysEx at 31,250 baud.
    post_cc_settle_s = settle_s
    if case.setup_sysex and profile.settle_ms < 300:
        post_cc_settle_s = 0.08
    _ = plugin(setup_midi, duration=post_cc_settle_s, sample_rate=sample_rate, num_channels=2, reset=False)

    # 4. Separate timeline into real MIDI events vs parameter-mapped CCs (for vst_param mode)
    total_s = case.duration_s + profile.post_roll_s
    param_events: list[tuple[float, CcParamMap, int]] = []
    midi_events: list[tuple[float, bytes]] = []

    for ev in case.events:
        if ev.kind == "cc" and profile.cc_mode == "vst_param":
            if ev.cc in profile.cc_to_vst_param:
                param_events.append((ev.t, profile.cc_to_vst_param[ev.cc], ev.val))
            elif profile.forward_unmapped_ccs or ev.cc in (1, 2, 4, 11, 64, 120, 121, 123):
                midi_events.append((ev.t, ev.to_bytes()))
        else:
            midi_events.append((ev.t, ev.to_bytes()))

    case_notes = sorted({ev.note for ev in case.events if ev.kind == "note_on"})
    cleanup_msgs = [(bytes([0xB0 | ch0, 64, 0]), 0.0)] + [
        (bytes([0x80 | ch0, n & 0x7F, 0]), 0.0) for n in case_notes
    ] + [(bytes([0xB0 | ch0, 123, 0]), 0.0)]

    # Fast path: no mid-case VST param updates -> single process call!
    # Use buffer_size=64 (1.45 ms @ 44.1 kHz) so VST3 pitch-bend/CC events aren't quantized to 8192-sample (186 ms) blocks.
    if not param_events:
        msgs = [(b, t) for (t, b) in midi_events]
        audio = plugin(msgs, duration=total_s, sample_rate=sample_rate, num_channels=2, buffer_size=64, reset=False)
        _ = plugin(cleanup_msgs, duration=0.01, sample_rate=sample_rate, num_channels=2, reset=False)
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
        chunk_audio = plugin(chunk_msgs, duration=chunk_dur, sample_rate=sample_rate, num_channels=2, buffer_size=64, reset=False)
        rendered_chunks.append(chunk_audio.T.astype(np.float32))

    # Release all notes at end of case so state doesn't bleed
    _ = plugin(cleanup_msgs, duration=0.01, sample_rate=sample_rate, num_channels=2, reset=False)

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

    with _isolated_plugin_session_state(profile.appdata_state_dir):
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
