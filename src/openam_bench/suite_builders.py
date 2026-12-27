"""Reusable multi-synth test suite builders for hardware-to-VSTi cloning.

Generates deterministic, pure-MIDI-CC diagnostic suites (Portamento & Unison) and
multi-variation Preset-Bank suites for Roland SH-01A, Clavia Nord Lead 3, and Roland JP-08.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SUPPORTED_PROFILES = ("sh01a", "nl3", "jp08")


def _cc(num: int, val: int, name: str = "") -> dict[str, Any]:
    d: dict[str, Any] = {"cc": int(num), "val": int(val)}
    if name:
        d["name"] = name
    return d


def legato_jump(
    n1: int,
    n2: int,
    t_anchor: float = 0.28,
    t_hold2: float = 1.4,
    return_to_n1: bool = True,
    t_hold3: float = 1.0,
) -> tuple[list[dict[str, Any]], float]:
    """Anchor on n1, overlap legato into n2 (30 ms overlap), optionally return legato to n1."""
    t = 0.02
    evs: list[dict[str, Any]] = [{"type": "note_on", "t": round(t, 4), "note": n1, "vel": 100}]
    t2 = t + t_anchor
    evs.append({"type": "note_on", "t": round(t2, 4), "note": n2, "vel": 100})
    evs.append({"type": "note_off", "t": round(t2 + 0.03, 4), "note": n1, "vel": 0})
    t3 = t2 + t_hold2
    if return_to_n1:
        evs.append({"type": "note_on", "t": round(t3, 4), "note": n1, "vel": 100})
        evs.append({"type": "note_off", "t": round(t3 + 0.03, 4), "note": n2, "vel": 0})
        t_end = t3 + t_hold3
        evs.append({"type": "note_off", "t": round(t_end, 4), "note": n1, "vel": 0})
    else:
        t_end = t3
        evs.append({"type": "note_off", "t": round(t_end, 4), "note": n2, "vel": 0})
    return evs, round(t_end + 0.20, 2)


def staccato_jump(
    n1: int,
    n2: int,
    t_anchor: float = 0.25,
    gap: float = 0.14,
    t_hold2: float = 1.1,
    t_hold3: float = 0.9,
) -> tuple[list[dict[str, Any]], float]:
    """Detached (non-overlapping) n1 -> gap -> n2 -> gap -> n1."""
    t = 0.02
    evs: list[dict[str, Any]] = [
        {"type": "note_on", "t": round(t, 4), "note": n1, "vel": 100},
        {"type": "note_off", "t": round(t + t_anchor, 4), "note": n1, "vel": 0},
    ]
    t2 = t + t_anchor + gap
    evs.extend([
        {"type": "note_on", "t": round(t2, 4), "note": n2, "vel": 100},
        {"type": "note_off", "t": round(t2 + t_hold2, 4), "note": n2, "vel": 0},
    ])
    t3 = t2 + t_hold2 + gap
    evs.extend([
        {"type": "note_on", "t": round(t3, 4), "note": n1, "vel": 100},
        {"type": "note_off", "t": round(t3 + t_hold3, 4), "note": n1, "vel": 0},
    ])
    return evs, round(t3 + t_hold3 + 0.20, 2)


def two_note_phrase(
    n1: int,
    n2: int,
    hold: float = 0.55,
    gap: float = 0.12,
    tail: float = 0.30,
) -> tuple[list[dict[str, Any]], float]:
    t0 = 0.02
    t1 = t0 + hold
    t2 = t1 + gap
    t3 = t2 + hold
    evs: list[dict[str, Any]] = [
        {"type": "note_on", "t": round(t0, 4), "note": n1, "vel": 100},
        {"type": "note_off", "t": round(t1, 4), "note": n1, "vel": 0},
        {"type": "note_on", "t": round(t2, 4), "note": n2, "vel": 100},
        {"type": "note_off", "t": round(t3, 4), "note": n2, "vel": 0},
    ]
    return evs, round(t3 + tail, 2)


def _interval_events() -> list[dict[str, Any]]:
    """5th (+7 st: C3->G3) followed by 2-octave (+24 st: G3->G5) to test constant-time vs constant-rate."""
    return [
        {"type": "note_on", "t": 0.02, "note": 48, "vel": 100},
        {"type": "note_on", "t": 0.28, "note": 55, "vel": 100},
        {"type": "note_off", "t": 0.31, "note": 48, "vel": 0},
        {"type": "note_on", "t": 1.48, "note": 79, "vel": 100},
        {"type": "note_off", "t": 1.51, "note": 55, "vel": 0},
        {"type": "note_off", "t": 2.90, "note": 79, "vel": 0},
    ]


def _poly_porta_events() -> list[dict[str, Any]]:
    return [
        {"type": "note_on", "t": 0.02, "note": 48, "vel": 100},
        {"type": "note_off", "t": 0.26, "note": 48, "vel": 0},
        {"type": "note_on", "t": 0.36, "note": 72, "vel": 100},
        {"type": "note_off", "t": 1.50, "note": 72, "vel": 0},
        {"type": "note_on", "t": 1.60, "note": 55, "vel": 100},
        {"type": "note_off", "t": 2.70, "note": 55, "vel": 0},
    ]


def _pluck_events() -> list[dict[str, Any]]:
    evs: list[dict[str, Any]] = []
    for k, note in enumerate([36, 36, 43, 36]):
        t0 = 0.02 + k * 0.34
        evs.append({"type": "note_on", "t": round(t0, 4), "note": note, "vel": 100})
        evs.append({"type": "note_off", "t": round(t0 + 0.16, 4), "note": note, "vel": 0})
    return evs


# =============================================================================
# PORTAMENTO & CUSTOM-CC UNISON SUITES
# =============================================================================

def build_sh01a_porta_unison_suite() -> dict[str, Any]:
    """27 pure-MIDI-CC Portamento & Unison diagnostic cases for Roland SH-01A vs OpenAM-01."""
    porta_clean_ccs = [
        _cc(74, 62, "VCF Cutoff = 62 (clean fundamental)"),
        _cc(26, 127, "VCF Kybd = 127"),
        _cc(29, 1, "Env Trigger = GATE"),
        _cc(72, 6, "Env Release = 6 (fast)"),
    ]
    cases: list[dict[str, Any]] = [{
        "id": "cal_init_saw_c4",
        "name": "Calibration: MONO Init Saw C4",
        "category": "calibration",
        "description": "MONO Init Sawtooth C4 for level calibration and MONO vs UNISON baseline.",
        "is_calibration": True,
        "use_init_ccs": True,
        "duration_s": 1.2,
        "expected_midi_note": 60,
        "analysis_window": [0.10, 0.85],
        "events": [{"type": "note", "t": 0.02, "note": 60, "vel": 100, "dur": 0.90}],
    }]

    # Part A: Portamento (12 cases — every case anchors its starting pitch before Porta ON)
    evs, dur = legato_jump(48, 72, t_anchor=0.25, t_hold2=0.55, return_to_n1=True, t_hold3=0.45)
    cases.append({
        "id": "porta_off_ref",
        "name": "Porta: OFF reference (legato C3->C5->C3)",
        "category": "portamento",
        "description": "Sanity check with Portamento OFF and Time=64 (must step instantaneously).",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(31, 0, "Porta OFF"), _cc(5, 64, "Porta Time 64")],
        "duration_s": dur,
        "events": evs,
    })

    for pt, h2, h3 in [(16, 0.55, 0.50), (32, 0.80, 0.70), (64, 1.35, 1.15), (96, 2.20, 1.80)]:
        evs, dur = legato_jump(48, 72, t_anchor=0.28, t_hold2=h2, return_to_n1=True, t_hold3=h3)
        cases.append({
            "id": f"porta_on_t{pt}_legato",
            "name": f"Porta: ON Time={pt} Legato (C3->C5->C3)",
            "category": "portamento",
            "description": f"MONO Portamento ON at CC 5={pt}, legato 2-octave jump up and back down.",
            "use_init_ccs": True,
            "anchor_note": 48,
            "setup_ccs": porta_clean_ccs + [_cc(31, 1, "Porta ON"), _cc(5, pt, f"Porta Time {pt}")],
            "duration_s": dur,
            "events": evs,
        })

    evs, dur = legato_jump(48, 72, t_anchor=0.28, t_hold2=3.60, return_to_n1=False)
    cases.append({
        "id": "porta_on_t120_legato",
        "name": "Porta: ON Time=120 Legato (C3->C5 long)",
        "category": "portamento",
        "description": "Near-maximum portamento time (CC 5=120) over 3.6 s to capture full slow glide curve.",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(31, 1, "Porta ON"), _cc(5, 120, "Porta Time 120")],
        "duration_s": dur,
        "events": evs,
    })

    evs, dur = staccato_jump(48, 72, t_anchor=0.25, gap=0.14, t_hold2=1.20, t_hold3=1.00)
    cases.append({
        "id": "porta_on_t64_staccato",
        "name": "Porta: ON Time=64 Staccato (C3..C5..C3)",
        "category": "portamento",
        "description": "Portamento ON across detached notes with 140 ms gaps (must still glide).",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(31, 1, "Porta ON"), _cc(5, 64, "Porta Time 64")],
        "duration_s": dur,
        "events": evs,
    })

    evs, dur = legato_jump(48, 72, t_anchor=0.28, t_hold2=1.25, return_to_n1=True, t_hold3=1.05)
    cases.append({
        "id": "porta_auto_t64_legato",
        "name": "Porta: AUTO Time=64 Legato (C3->C5->C3)",
        "category": "portamento",
        "description": "Portamento AUTO on overlapping legato notes (must glide identically to ON).",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(31, 2, "Porta AUTO"), _cc(5, 64, "Porta Time 64")],
        "duration_s": dur,
        "events": evs,
    })

    evs, dur = staccato_jump(48, 72, t_anchor=0.25, gap=0.14, t_hold2=0.70, t_hold3=0.60)
    cases.append({
        "id": "porta_auto_t64_staccato",
        "name": "Porta: AUTO Time=64 Staccato (C3..C5..C3)",
        "category": "portamento",
        "description": "Portamento AUTO on detached notes (must NOT glide).",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(31, 2, "Porta AUTO"), _cc(5, 64, "Porta Time 64")],
        "duration_s": dur,
        "events": evs,
    })

    cases.append({
        "id": "porta_interval_5th_vs_2oct",
        "name": "Porta: Interval Scaling (5th vs 2-Oct, Time=64)",
        "category": "portamento",
        "description": "Tests constant-time vs constant-rate glide: +7 st (C3->G3) then +24 st (G3->G5).",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(31, 1, "Porta ON"), _cc(5, 64, "Porta Time 64")],
        "duration_s": 3.15,
        "events": _interval_events(),
    })

    evs, dur = legato_jump(72, 48, t_anchor=0.28, t_hold2=1.35, return_to_n1=True, t_hold3=1.15)
    cases.append({
        "id": "porta_down_first_t64",
        "name": "Porta: Downward-First Symmetry (C5->C3->C5, Time=64)",
        "category": "portamento",
        "description": "Downward 2-octave glide followed by upward 2-octave glide to test up/down symmetry.",
        "use_init_ccs": True,
        "anchor_note": 72,
        "setup_ccs": porta_clean_ccs + [_cc(31, 1, "Porta ON"), _cc(5, 64, "Porta Time 64")],
        "duration_s": dur,
        "events": evs,
    })

    cases.append({
        "id": "porta_poly_t64",
        "name": "Porta: POLY Mode Time=64 (C3..C5..G3)",
        "category": "portamento",
        "description": "Portamento ON in POLY assign mode on consecutive single notes.",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(80, 2, "Assign POLY"), _cc(31, 1, "Porta ON"), _cc(5, 64, "Porta Time 64")],
        "duration_s": 2.95,
        "events": _poly_porta_events(),
    })

    # Part B: Custom MIDI-CC Unison Patches (14 cases)
    uni = [_cc(80, 1, "Assign UNISON")]
    for cid, note, nname, hold in [
        ("uni_saw_c4_long", 60, "C4", 2.40),
        ("uni_saw_c2_bass", 36, "C2", 1.80),
        ("uni_saw_c5_high", 72, "C5", 1.80),
    ]:
        cases.append({
            "id": cid,
            "name": f"Unison: Pure Saw {nname} (sustained)",
            "category": "unison",
            "description": f"Custom CC UNISON Saw at {nname} for high-res voice detune & gain analysis.",
            "use_init_ccs": True,
            "setup_ccs": uni,
            "duration_s": round(hold + 0.35, 2),
            "expected_midi_note": note,
            "analysis_window": [0.10, round(hold - 0.05, 2)],
            "events": [{"type": "note", "t": 0.02, "note": note, "vel": 100, "dur": hold}],
        })

    evs, dur = two_note_phrase(48, 60)
    cases.append({
        "id": "uni_square_50pct",
        "name": "Unison: 50% Square (C3, C4)",
        "category": "unison",
        "description": "Custom CC UNISON 50% Square wave across C3 and C4.",
        "use_init_ccs": True,
        "setup_ccs": uni + [_cc(20, 0, "Saw 0"), _cc(19, 127, "Pulse 127"), _cc(15, 0, "PW 50%")],
        "duration_s": dur,
        "events": evs,
    })
    cases.append({
        "id": "uni_pulse_narrow_pwm",
        "name": "Unison: Narrow Pulse PW=90 (C3, C4)",
        "category": "unison",
        "description": "Custom CC UNISON narrow pulse (PW=90 MAN).",
        "use_init_ccs": True,
        "setup_ccs": uni + [_cc(20, 0), _cc(19, 127), _cc(15, 90), _cc(16, 1, "PWM MAN")],
        "duration_s": dur,
        "events": evs,
    })
    cases.append({
        "id": "uni_pulse_lfo_pwm",
        "name": "Unison: LFO PWM (C3, C4)",
        "category": "unison",
        "description": "Custom CC UNISON LFO-modulated pulse width (PW=100, Tri LFO Rate=55).",
        "use_init_ccs": True,
        "setup_ccs": uni + [_cc(20, 0), _cc(19, 127), _cc(15, 100), _cc(16, 2, "PWM LFO"), _cc(12, 2, "LFO Tri"), _cc(3, 55)],
        "duration_s": dur,
        "events": evs,
    })
    cases.append({
        "id": "uni_saw_plus_pulse",
        "name": "Unison: Saw + Pulse Mix (C3, C4)",
        "category": "unison",
        "description": "Custom CC UNISON Saw=100 + Pulse=100 (PW=40) full-stack mix.",
        "use_init_ccs": True,
        "setup_ccs": uni + [_cc(20, 100), _cc(19, 100), _cc(15, 40)],
        "duration_s": dur,
        "events": evs,
    })

    evs_low, dur_low = two_note_phrase(36, 48)
    cases.append({
        "id": "uni_saw_plus_sub1",
        "name": "Unison: Saw + Sub -1 Oct Bass (C2, C3)",
        "category": "unison",
        "description": "Custom CC UNISON Saw=110 + Sub 1 Oct=100 bass stack.",
        "use_init_ccs": True,
        "setup_ccs": uni + [_cc(20, 110), _cc(21, 100), _cc(22, 2, "Sub 1 OCT")],
        "duration_s": dur_low,
        "events": evs_low,
    })

    for cid, label, cut, res, env_d in [
        ("uni_vcf_mid_res0", "Warm VCF Res=0", 68, 0, 40),
        ("uni_vcf_res75_drive", "Drive VCF Res=75", 72, 75, 60),
        ("uni_vcf_res115_scream", "Scream VCF Res=115", 75, 115, 30),
    ]:
        cases.append({
            "id": cid,
            "name": f"Unison: {label} (C3, C4)",
            "category": "unison",
            "description": f"Custom CC UNISON Saw through VCF Cutoff={cut}, Res={res}, Env={env_d}.",
            "use_init_ccs": True,
            "setup_ccs": uni + [_cc(74, cut), _cc(71, res), _cc(24, env_d), _cc(26, 64), _cc(75, 45), _cc(30, 80)],
            "duration_s": dur,
            "events": evs,
        })

    cases.append({
        "id": "uni_pluck_fast",
        "name": "Unison: Percussive Bass Pluck (4 hits)",
        "category": "unison",
        "description": "Custom CC UNISON snappy bass pluck (Saw+Sub, Cutoff=45, Res=45, Env=115, D=32, S=0).",
        "use_init_ccs": True,
        "setup_ccs": uni + [
            _cc(20, 127), _cc(21, 80), _cc(22, 2),
            _cc(74, 45), _cc(71, 45), _cc(24, 115),
            _cc(73, 0), _cc(75, 32), _cc(30, 0), _cc(72, 20),
        ],
        "duration_s": 1.85,
        "events": _pluck_events(),
    })

    cases.append({
        "id": "uni_pad_slow_mod",
        "name": "Unison: Lush Modulated Pad (C3, long release)",
        "category": "unison",
        "description": "Custom CC UNISON pad with Saw+Pulse LFO PWM, VcoMod=20, A=45, D=70, S=95, R=70.",
        "use_init_ccs": True,
        "setup_ccs": uni + [
            _cc(20, 95), _cc(19, 95), _cc(15, 70), _cc(16, 2),
            _cc(12, 2), _cc(3, 50), _cc(13, 20),
            _cc(74, 62), _cc(71, 25), _cc(24, 80), _cc(26, 64),
            _cc(73, 45), _cc(75, 70), _cc(30, 95), _cc(72, 70),
        ],
        "duration_s": 4.20,
        "events": [{"type": "note", "t": 0.02, "note": 48, "vel": 100, "dur": 1.50}],
    })

    evs, dur = legato_jump(48, 72, t_anchor=0.28, t_hold2=1.20, return_to_n1=True, t_hold3=1.00)
    cases.append({
        "id": "uni_porta_on_t56",
        "name": "Unison + Porta: ON Time=56 Legato (C3->C5->C3)",
        "category": "portamento",
        "description": "Custom CC UNISON + Portamento ON (CC 5=56) testing 4-voice stacked glide.",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": uni + porta_clean_ccs + [_cc(31, 1, "Porta ON"), _cc(5, 56, "Porta Time 56")],
        "duration_s": dur,
        "events": evs,
    })

    return {
        "id": "sh01a_porta_unison",
        "name": "Roland SH-01A Portamento & Custom-CC Unison Suite",
        "profile_id": "sh01a",
        "description": (
            "27 pure-MIDI-CC diagnostic cases isolating SH-01A Portamento (OFF/ON/AUTO, legato vs staccato, "
            "time curve 16..120, interval scaling, up/down symmetry, POLY, UNISON) and 14 custom CC-built "
            "UNISON patches (detune resolution across octaves, waveforms, PWM, filter drive/resonance, plucks, pads)."
        ),
        "cases": cases,
    }


def build_nl3_porta_unison_suite() -> dict[str, Any]:
    """25 pure-MIDI-CC Portamento & Unison diagnostic cases for Clavia Nord Lead 3 vs OpenAM-NL3."""
    # NL3 native CCs (Manual pp. 143-146 / dsp/Nl3Midi.cpp):
    # CC 15=Mono(0=Poly,127=Mono), CC 111=Legato(0/127), CC 65=GlideMode(0=OFF,64=ON,127=AUTO), CC 5=GlideRate
    # CC 16=Unison(0/127), CC 53=UnisonDetune(0..127), CC 30/31=Osc1/2 Wave(10=Saw,32=Pulse,74=Sine), CC 79=Osc1Shape
    porta_clean_ccs = [
        _cc(15, 127, "Mono Mode = Mono"),
        _cc(111, 127, "Legato = On"),
        _cc(74, 72, "Filter Freq1 = 72 (clean fundamental)"),
        _cc(46, 127, "Filter KBT = On"),
        _cc(72, 6, "Amp Rel = 6 (fast)"),
    ]
    cases: list[dict[str, Any]] = [{
        "id": "cal_init_saw_c4",
        "name": "Calibration: Init Saw C4 (Unison OFF)",
        "category": "calibration",
        "description": "Init Osc1 Sawtooth C4 for level calibration and Dry-vs-Unison baseline.",
        "is_calibration": True,
        "use_init_ccs": True,
        "duration_s": 1.2,
        "expected_midi_note": 60,
        "analysis_window": [0.10, 0.85],
        "events": [{"type": "note", "t": 0.02, "note": 60, "vel": 100, "dur": 0.90}],
    }]

    # Part A: Portamento / Glide (11 cases)
    evs, dur = legato_jump(48, 72, t_anchor=0.25, t_hold2=0.55, return_to_n1=True, t_hold3=0.45)
    cases.append({
        "id": "porta_off_ref",
        "name": "Glide: OFF reference (legato C3->C5->C3)",
        "category": "portamento",
        "description": "Sanity check with Glide Mode OFF and Rate=64.",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(65, 0, "Glide OFF"), _cc(5, 64, "Glide Rate 64")],
        "duration_s": dur,
        "events": evs,
    })

    for pt, h2, h3 in [(16, 0.55, 0.50), (32, 0.80, 0.70), (64, 1.35, 1.15), (96, 2.20, 1.80)]:
        evs, dur = legato_jump(48, 72, t_anchor=0.28, t_hold2=h2, return_to_n1=True, t_hold3=h3)
        cases.append({
            "id": f"porta_on_t{pt}_legato",
            "name": f"Glide: ON Rate={pt} Legato (C3->C5->C3)",
            "category": "portamento",
            "description": f"NL3 Mono Glide ON at CC 5={pt}, legato 2-octave jump up and down.",
            "use_init_ccs": True,
            "anchor_note": 48,
            "setup_ccs": porta_clean_ccs + [_cc(65, 64, "Glide ON"), _cc(5, pt, f"Glide Rate {pt}")],
            "duration_s": dur,
            "events": evs,
        })

    evs, dur = legato_jump(48, 72, t_anchor=0.28, t_hold2=3.60, return_to_n1=False)
    cases.append({
        "id": "porta_on_t120_legato",
        "name": "Glide: ON Rate=120 Legato (C3->C5 long)",
        "category": "portamento",
        "description": "Slow NL3 glide curve (CC 5=120) over 3.6 s.",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(65, 64, "Glide ON"), _cc(5, 120, "Glide Rate 120")],
        "duration_s": dur,
        "events": evs,
    })

    evs, dur = staccato_jump(48, 72, t_anchor=0.25, gap=0.14, t_hold2=1.20, t_hold3=1.00)
    cases.append({
        "id": "porta_on_t64_staccato",
        "name": "Glide: ON Rate=64 Staccato (C3..C5..C3)",
        "category": "portamento",
        "description": "Glide ON across detached notes (must still glide).",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(65, 64, "Glide ON"), _cc(5, 64, "Glide Rate 64")],
        "duration_s": dur,
        "events": evs,
    })

    evs, dur = legato_jump(48, 72, t_anchor=0.28, t_hold2=1.25, return_to_n1=True, t_hold3=1.05)
    cases.append({
        "id": "porta_auto_t64_legato",
        "name": "Glide: AUTO Rate=64 Legato (C3->C5->C3)",
        "category": "portamento",
        "description": "NL3 Glide AUTO (CC 65=127) on overlapping legato notes.",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(65, 127, "Glide AUTO"), _cc(5, 64, "Glide Rate 64")],
        "duration_s": dur,
        "events": evs,
    })

    evs, dur = staccato_jump(48, 72, t_anchor=0.25, gap=0.14, t_hold2=0.70, t_hold3=0.60)
    cases.append({
        "id": "porta_auto_t64_staccato",
        "name": "Glide: AUTO Rate=64 Staccato (C3..C5..C3)",
        "category": "portamento",
        "description": "NL3 Glide AUTO on detached notes (must NOT glide).",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(65, 127, "Glide AUTO"), _cc(5, 64, "Glide Rate 64")],
        "duration_s": dur,
        "events": evs,
    })

    cases.append({
        "id": "porta_interval_5th_vs_2oct",
        "name": "Glide: Interval Scaling (5th vs 2-Oct, Rate=64)",
        "category": "portamento",
        "description": "Tests constant-time vs constant-rate NL3 glide: +7 st then +24 st.",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(65, 64, "Glide ON"), _cc(5, 64, "Glide Rate 64")],
        "duration_s": 3.15,
        "events": _interval_events(),
    })

    cases.append({
        "id": "porta_poly_t64",
        "name": "Glide: POLY Mode Rate=64 (C3..C5..G3)",
        "category": "portamento",
        "description": "Glide ON in POLY mode (CC 15=0).",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": [_cc(15, 0, "Poly"), _cc(74, 72), _cc(46, 127), _cc(72, 6), _cc(65, 64, "Glide ON"), _cc(5, 64)],
        "duration_s": 2.95,
        "events": _poly_porta_events(),
    })

    # Part B: Custom MIDI-CC NL3 Stereo Unison Patches (13 cases — includes continuous Detune CC 53 ladder!)
    for det in (20, 50, 85, 120):
        cases.append({
            "id": f"uni_saw_c4_det{det}",
            "name": f"Unison: Saw C4 Detune={det} (sustained)",
            "category": "unison",
            "description": f"NL3 Stereo Unison ON (CC 16=127) with Detune CC 53={det} for voice spread, stereo width & gain.",
            "use_init_ccs": True,
            "setup_ccs": [_cc(16, 127, "NL3 Unison ON"), _cc(53, det, f"Unison Detune {det}")],
            "duration_s": 2.75,
            "expected_midi_note": 60,
            "analysis_window": [0.10, 2.35],
            "events": [{"type": "note", "t": 0.02, "note": 60, "vel": 100, "dur": 2.40}],
        })

    for cid, note, nname in [("uni_saw_c2_bass", 36, "C2"), ("uni_saw_c5_high", 72, "C5")]:
        cases.append({
            "id": cid,
            "name": f"Unison: Saw {nname} Detune=50 (sustained)",
            "category": "unison",
            "description": f"NL3 Unison Saw at {nname} (Detune=50) to verify constant-cents vs Hz scaling across octaves.",
            "use_init_ccs": True,
            "setup_ccs": [_cc(16, 127, "NL3 Unison ON"), _cc(53, 50, "Unison Detune 50")],
            "duration_s": 2.15,
            "expected_midi_note": note,
            "analysis_window": [0.10, 1.75],
            "events": [{"type": "note", "t": 0.02, "note": note, "vel": 100, "dur": 1.80}],
        })

    evs, dur = two_note_phrase(48, 60)
    uni50 = [_cc(16, 127, "NL3 Unison ON"), _cc(53, 50, "Unison Detune 50")]

    cases.append({
        "id": "uni_pulse_shape64",
        "name": "Unison: Osc1 Pulse Shape=64 (C3, C4)",
        "category": "unison",
        "description": "Custom CC NL3 Unison Pulse wave (CC 30=32, Shape=64).",
        "use_init_ccs": True,
        "setup_ccs": uni50 + [_cc(30, 32, "Osc1 Pulse"), _cc(79, 64, "Osc1 Shape 64")],
        "duration_s": dur,
        "events": evs,
    })
    cases.append({
        "id": "uni_dual_osc_saw",
        "name": "Unison: Dual Osc1+Osc2 Saw Mix (C3, C4)",
        "category": "unison",
        "description": "Custom CC NL3 Unison 50/50 Osc1+Osc2 Saw with slight Osc2 fine detune.",
        "use_init_ccs": True,
        "setup_ccs": uni50 + [_cc(8, 64, "Osc Mix 50/50"), _cc(31, 10, "Osc2 Saw"), _cc(33, 72, "Osc2 Fine +8")],
        "duration_s": dur,
        "events": evs,
    })
    cases.append({
        "id": "uni_flt_lp24_res75",
        "name": "Unison: LP 24 dB Drive/Res=75 (C3, C4)",
        "category": "unison",
        "description": "Custom CC NL3 Unison through 24 dB LP filter (Freq=68, Res=75, FEnv=55).",
        "use_init_ccs": True,
        "setup_ccs": uni50 + [_cc(44, 5, "LP"), _cc(58, 115, "24dB"), _cc(74, 68), _cc(42, 75), _cc(43, 55), _cc(39, 45)],
        "duration_s": dur,
        "events": evs,
    })
    cases.append({
        "id": "uni_flt_dist_lp",
        "name": "Unison: Dist LP Drive=80 (C3, C4)",
        "category": "unison",
        "description": "Custom CC NL3 Unison through Dist LP filter (Freq=75, Dist=80) to test unison drive saturation.",
        "use_init_ccs": True,
        "setup_ccs": uni50 + [_cc(44, 58, "Dist LP"), _cc(74, 75), _cc(42, 30), _cc(114, 80, "Dist 80")],
        "duration_s": dur,
        "events": evs,
    })
    cases.append({
        "id": "uni_pluck_fast",
        "name": "Unison: Percussive Bass Pluck (4 hits)",
        "category": "unison",
        "description": "Custom CC NL3 Unison bass pluck (Osc1+Osc2 -12st, Freq=36, Res=45, FEnv=95, Dec=36).",
        "use_init_ccs": True,
        "setup_ccs": uni50 + [
            _cc(8, 56), _cc(78, 52, "Osc2 -12 st"),
            _cc(74, 36), _cc(42, 45), _cc(43, 95), _cc(38, 0), _cc(39, 36), _cc(40, 0),
            _cc(73, 0), _cc(36, 40), _cc(37, 0), _cc(72, 20),
        ],
        "duration_s": 1.85,
        "events": _pluck_events(),
    })
    cases.append({
        "id": "uni_pad_slow_mod",
        "name": "Unison: Lush Stereo Pad (C3, long release)",
        "category": "unison",
        "description": "Custom CC NL3 Unison wide pad (Detune=75, Osc1+Osc2, A=50, R=70).",
        "use_init_ccs": True,
        "setup_ccs": [
            _cc(16, 127), _cc(53, 75), _cc(8, 64), _cc(30, 10), _cc(31, 32), _cc(102, 70),
            _cc(74, 62), _cc(42, 25), _cc(43, 60), _cc(38, 45), _cc(39, 70), _cc(40, 75),
            _cc(73, 50), _cc(36, 70), _cc(37, 100), _cc(72, 70),
        ],
        "duration_s": 4.20,
        "events": [{"type": "note", "t": 0.02, "note": 48, "vel": 100, "dur": 1.50}],
    })

    evs, dur = legato_jump(48, 72, t_anchor=0.28, t_hold2=1.20, return_to_n1=True, t_hold3=1.00)
    cases.append({
        "id": "uni_porta_on_t56",
        "name": "Unison + Glide: ON Rate=56 Legato (C3->C5->C3)",
        "category": "portamento",
        "description": "Custom CC NL3 Unison (Detune=50) + Mono Glide ON (CC 5=56).",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": uni50 + porta_clean_ccs + [_cc(65, 64, "Glide ON"), _cc(5, 56, "Glide Rate 56")],
        "duration_s": dur,
        "events": evs,
    })

    return {
        "id": "nl3_porta_unison",
        "name": "Clavia Nord Lead 3 Portamento & Custom-CC Unison Suite",
        "profile_id": "nl3",
        "description": (
            "25 pure-MIDI-CC diagnostic cases isolating NL3 Glide (OFF/ON/AUTO, legato vs staccato, rate 16..120, "
            "interval scaling, POLY) and NL3 Stereo Unison (detune ladder CC 53=20/50/85/120, octaves, "
            "dual osc, LP24/Dist LP drive, plucks, pads)."
        ),
        "cases": cases,
    }


def build_jp08_porta_unison_suite() -> dict[str, Any]:
    """24 pure-MIDI-CC Portamento & Unison diagnostic cases for JP-08 vs OpenAM-08."""
    # Hardware-verified JP-08 raw discrete switch CCs:
    # CC 86=Assign(0=POLY1, 1=POLY2, 2=SOLO, 3=UNISON), CC 65=PortaSw(0=OFF, 127=ON), CC 5=PortaTime
    # CC 20=VCO1Wave(2=SAW, 3=PULSE, 4=SQUARE), CC 24=VCO2Wave(1=SAW), CC 25=Mix, CC 16=PWM, CC 17=PWMSrc(1=MAN, 2=LFO)
    # CC 12=LFOWave(1=TRI), CC 27=Slope(0=-24dB), CC 29=VcfEnvSrc(1=ENV-1)
    porta_clean_ccs = [
        _cc(86, 2, "Assign = SOLO (2)"),
        _cc(74, 62, "VCF Cutoff = 62 (clean fundamental)"),
        _cc(31, 127, "VCF Key Follow = 127"),
        _cc(72, 6, "ENV-2 Release = 6 (fast)"),
    ]
    cases: list[dict[str, Any]] = [{
        "id": "cal_init_saw_c4",
        "name": "Calibration: POLY1 Init Saw C4",
        "category": "calibration",
        "description": "POLY1 Init VCO-1 Sawtooth C4 for level calibration and Single-vs-Unison baseline.",
        "is_calibration": True,
        "use_init_ccs": True,
        "duration_s": 1.2,
        "expected_midi_note": 60,
        "analysis_window": [0.10, 0.85],
        "events": [{"type": "note", "t": 0.02, "note": 60, "vel": 100, "dur": 0.90}],
    }]

    # Part A: Portamento (10 cases)
    evs, dur = legato_jump(48, 72, t_anchor=0.25, t_hold2=0.55, return_to_n1=True, t_hold3=0.45)
    cases.append({
        "id": "porta_off_ref",
        "name": "Porta: OFF reference (legato C3->C5->C3)",
        "category": "portamento",
        "description": "Sanity check with Portamento OFF (CC 65=0) and Time=64.",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(65, 0, "Porta OFF"), _cc(5, 64, "Porta Time 64")],
        "duration_s": dur,
        "events": evs,
    })

    for pt, h2, h3 in [(16, 0.55, 0.50), (32, 0.80, 0.70), (64, 1.35, 1.15), (96, 2.20, 1.80)]:
        evs, dur = legato_jump(48, 72, t_anchor=0.28, t_hold2=h2, return_to_n1=True, t_hold3=h3)
        cases.append({
            "id": f"porta_on_t{pt}_legato",
            "name": f"Porta: SOLO ON Time={pt} Legato (C3->C5->C3)",
            "category": "portamento",
            "description": f"JP-08 SOLO Portamento ON at CC 5={pt}, legato 2-octave jump up and down.",
            "use_init_ccs": True,
            "anchor_note": 48,
            "setup_ccs": porta_clean_ccs + [_cc(65, 127, "Porta ON"), _cc(5, pt, f"Porta Time {pt}")],
            "duration_s": dur,
            "events": evs,
        })

    evs, dur = legato_jump(48, 72, t_anchor=0.28, t_hold2=3.60, return_to_n1=False)
    cases.append({
        "id": "porta_on_t120_legato",
        "name": "Porta: SOLO ON Time=120 Legato (C3->C5 long)",
        "category": "portamento",
        "description": "Slow JP-08 portamento time (CC 5=120) over 3.6 s.",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(65, 127, "Porta ON"), _cc(5, 120, "Porta Time 120")],
        "duration_s": dur,
        "events": evs,
    })

    evs, dur = staccato_jump(48, 72, t_anchor=0.25, gap=0.14, t_hold2=1.20, t_hold3=1.00)
    cases.append({
        "id": "porta_on_t64_staccato",
        "name": "Porta: SOLO ON Time=64 Staccato (C3..C5..C3)",
        "category": "portamento",
        "description": "JP-08 Portamento ON across detached notes.",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(65, 127, "Porta ON"), _cc(5, 64, "Porta Time 64")],
        "duration_s": dur,
        "events": evs,
    })

    cases.append({
        "id": "porta_interval_5th_vs_2oct",
        "name": "Porta: Interval Scaling (5th vs 2-Oct, Time=64)",
        "category": "portamento",
        "description": "Tests JP-08 constant-time vs constant-rate glide: +7 st then +24 st.",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": porta_clean_ccs + [_cc(65, 127, "Porta ON"), _cc(5, 64, "Porta Time 64")],
        "duration_s": 3.15,
        "events": _interval_events(),
    })

    evs, dur = legato_jump(72, 48, t_anchor=0.28, t_hold2=1.35, return_to_n1=True, t_hold3=1.15)
    cases.append({
        "id": "porta_down_first_t64",
        "name": "Porta: Downward-First Symmetry (C5->C3->C5, Time=64)",
        "category": "portamento",
        "description": "Downward 2-octave glide followed by upward 2-octave glide.",
        "use_init_ccs": True,
        "anchor_note": 72,
        "setup_ccs": porta_clean_ccs + [_cc(65, 127, "Porta ON"), _cc(5, 64, "Porta Time 64")],
        "duration_s": dur,
        "events": evs,
    })

    cases.append({
        "id": "porta_poly_t64",
        "name": "Porta: POLY1 Mode Time=64 (C3..C5..G3)",
        "category": "portamento",
        "description": "Portamento ON in POLY1 assign mode (CC 86=0).",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": [_cc(86, 0, "Assign POLY1"), _cc(74, 62), _cc(31, 127), _cc(72, 6), _cc(65, 127, "Porta ON"), _cc(5, 64)],
        "duration_s": 2.95,
        "events": _poly_porta_events(),
    })

    # Part B: Custom MIDI-CC JP-08 Unison Patches (13 cases)
    uni = [_cc(86, 3, "Assign = UNISON (3)")]
    for cid, note, nname, hold in [
        ("uni_saw_c4_long", 60, "C4", 2.40),
        ("uni_saw_c2_bass", 36, "C2", 1.80),
        ("uni_saw_c5_high", 72, "C5", 1.80),
    ]:
        cases.append({
            "id": cid,
            "name": f"Unison: Pure VCO1 Saw {nname} (sustained)",
            "category": "unison",
            "description": f"Custom CC JP-08 UNISON Saw at {nname} for 4-voice detune & gain analysis.",
            "use_init_ccs": True,
            "setup_ccs": uni,
            "duration_s": round(hold + 0.35, 2),
            "expected_midi_note": note,
            "analysis_window": [0.10, round(hold - 0.05, 2)],
            "events": [{"type": "note", "t": 0.02, "note": note, "vel": 100, "dur": hold}],
        })

    evs, dur = two_note_phrase(48, 60)
    cases.append({
        "id": "uni_square_50pct",
        "name": "Unison: VCO1 Square (C3, C4)",
        "category": "unison",
        "description": "Custom CC JP-08 UNISON VCO-1 Square wave.",
        "use_init_ccs": True,
        "setup_ccs": uni + [_cc(20, 4, "VCO1 SQUARE (4)")],
        "duration_s": dur,
        "events": evs,
    })
    cases.append({
        "id": "uni_pulse_narrow_pwm",
        "name": "Unison: VCO1 Narrow Pulse PWM=90 (C3, C4)",
        "category": "unison",
        "description": "Custom CC JP-08 UNISON VCO-1 narrow pulse (PWM=90 MANUAL).",
        "use_init_ccs": True,
        "setup_ccs": uni + [_cc(20, 3, "VCO1 PULSE (3)"), _cc(17, 1, "PWM MAN (1)"), _cc(16, 90)],
        "duration_s": dur,
        "events": evs,
    })
    cases.append({
        "id": "uni_pulse_lfo_pwm",
        "name": "Unison: VCO1 LFO PWM (C3, C4)",
        "category": "unison",
        "description": "Custom CC JP-08 UNISON VCO-1 LFO-modulated PWM.",
        "use_init_ccs": True,
        "setup_ccs": uni + [_cc(20, 3, "VCO1 PULSE (3)"), _cc(17, 2, "PWM LFO (2)"), _cc(16, 95), _cc(12, 1, "LFO Tri (1)"), _cc(3, 55)],
        "duration_s": dur,
        "events": evs,
    })
    cases.append({
        "id": "uni_dual_vco_saw",
        "name": "Unison: VCO1 + VCO2 Detuned Saw (C3, C4)",
        "category": "unison",
        "description": "Custom CC JP-08 UNISON 50/50 VCO-1 + slightly detuned VCO-2 Saw.",
        "use_init_ccs": True,
        "setup_ccs": uni + [_cc(25, 64, "Mix 50/50"), _cc(24, 1, "VCO2 SAW (1)"), _cc(23, 70, "VCO2 Tune +")],
        "duration_s": dur,
        "events": evs,
    })

    evs_low, dur_low = two_note_phrase(36, 48)
    cases.append({
        "id": "uni_dual_vco_sub_oct",
        "name": "Unison: VCO1 + VCO2 -1 Oct Bass (C2, C3)",
        "category": "unison",
        "description": "Custom CC JP-08 UNISON VCO-1 Saw + VCO-2 -1 octave Saw bass stack.",
        "use_init_ccs": True,
        "setup_ccs": uni + [_cc(25, 64, "Mix 50/50"), _cc(24, 1, "VCO2 SAW (1)"), _cc(22, 46, "VCO2 Range -12st (46)")],
        "duration_s": dur_low,
        "events": evs_low,
    })

    for cid, label, cut, res, env_d in [
        ("uni_vcf_mid_res0", "Warm -24dB VCF Res=0", 68, 0, 40),
        ("uni_vcf_res75_drive", "Drive -24dB VCF Res=75", 72, 75, 60),
    ]:
        cases.append({
            "id": cid,
            "name": f"Unison: {label} (C3, C4)",
            "category": "unison",
            "description": f"Custom CC JP-08 UNISON Saw through -24 dB VCF (Cutoff={cut}, Res={res}, Env={env_d}).",
            "use_init_ccs": True,
            "setup_ccs": uni + [_cc(27, 0), _cc(74, cut), _cc(71, res), _cc(28, env_d), _cc(29, 1), _cc(52, 45), _cc(53, 80)],
            "duration_s": dur,
            "events": evs,
        })

    cases.append({
        "id": "uni_pluck_fast",
        "name": "Unison: Percussive Bass Pluck (4 hits)",
        "category": "unison",
        "description": "Custom CC JP-08 UNISON bass pluck.",
        "use_init_ccs": True,
        "setup_ccs": uni + [
            _cc(25, 64), _cc(24, 1), _cc(22, 46),
            _cc(74, 38), _cc(71, 45), _cc(28, 105), _cc(29, 1),
            _cc(47, 0), _cc(52, 36), _cc(53, 0), _cc(54, 20),
            _cc(73, 0), _cc(75, 36), _cc(56, 0), _cc(72, 20),
        ],
        "duration_s": 1.85,
        "events": _pluck_events(),
    })

    cases.append({
        "id": "uni_pad_slow_mod",
        "name": "Unison: Lush Pad (C3, long release)",
        "category": "unison",
        "description": "Custom CC JP-08 UNISON dual-VCO pad with slow ENV-2 attack/release and LFO PWM.",
        "use_init_ccs": True,
        "setup_ccs": uni + [
            _cc(20, 3), _cc(17, 2), _cc(16, 75), _cc(25, 60), _cc(24, 1), _cc(23, 68),
            _cc(12, 1), _cc(3, 50), _cc(74, 60), _cc(71, 25), _cc(28, 70), _cc(29, 1),
            _cc(47, 45), _cc(52, 70), _cc(53, 85), _cc(54, 70),
            _cc(73, 45), _cc(75, 70), _cc(56, 95), _cc(72, 70),
        ],
        "duration_s": 4.20,
        "events": [{"type": "note", "t": 0.02, "note": 48, "vel": 100, "dur": 1.50}],
    })

    cases.append({
        "id": "uni_split_chord",
        "name": "Unison: Dynamic Voice-Split Chord (C3 -> G3 -> Triad)",
        "category": "unison",
        "description": "Custom CC JP-08 UNISON dynamic voice-splitting across 1, 2, and 3 simultaneous keys (4 -> 2+2 -> 2+1+1).",
        "use_init_ccs": True,
        "setup_ccs": uni + [_cc(74, 90, "Cutoff 90"), _cc(72, 24, "ENV2 Release 24")],
        "duration_s": 2.15,
        "events": _standard_preset_phrase(),
    })

    evs, dur = legato_jump(48, 72, t_anchor=0.28, t_hold2=1.20, return_to_n1=True, t_hold3=1.00)
    cases.append({
        "id": "uni_porta_on_t56",
        "name": "Unison + Porta: ON Time=56 Legato (C3->C5->C3)",
        "category": "portamento",
        "description": "Custom CC JP-08 UNISON + Portamento ON (CC 5=56).",
        "use_init_ccs": True,
        "anchor_note": 48,
        "setup_ccs": uni + [_cc(74, 62), _cc(31, 127), _cc(72, 6), _cc(65, 127, "Porta ON"), _cc(5, 56, "Porta Time 56")],
        "duration_s": dur,
        "events": evs,
    })

    return {
        "id": "jp08_porta_unison",
        "name": "JP-08 Portamento & Custom-CC Unison Suite",
        "profile_id": "jp08",
        "description": (
            "24 pure-MIDI-CC diagnostic cases isolating JP-08 Portamento (OFF/ON, SOLO vs POLY1, time 16..120, "
            "interval scaling, up/down symmetry) and 13 custom CC-built UNISON patches (detune across octaves, "
            "Square/Pulse/LFO PWM, dual VCO, VCF drive, plucks, pads)."
        ),
        "cases": cases,
    }


def build_porta_unison_suite(profile_id: str) -> dict[str, Any]:
    builders = {
        "sh01a": build_sh01a_porta_unison_suite,
        "nl3": build_nl3_porta_unison_suite,
        "jp08": build_jp08_porta_unison_suite,
    }
    if profile_id not in builders:
        raise ValueError(f"Unsupported profile {profile_id!r}; expected one of {SUPPORTED_PROFILES}")
    return builders[profile_id]()


# =============================================================================
# PRESET-BANK SUITE BUILDERS (SH-01A .PRM-aware + generic PC banks for NL3/JP-08)
# =============================================================================

_SH01A_ASSIGN = {0: "MONO", 1: "UNISON", 2: "POLY", 3: "CHORD"}
_SH01A_VCA = {0: "GATE", 1: "ENV"}
_SH01A_PWM = {0: "ENV", 1: "MAN", 2: "LFO"}
_SH01A_PORTA = {0: "OFF", 1: "ON", 2: "AUTO"}
_JP08_ASSIGN = {0: "POLY1", 1: "POLY2", 2: "SOLO", 3: "UNISON"}
_JP08_PWM = {0: "ENV1", 1: "MAN", 2: "LFO"}


def _parse_jp08_prm(path: Path) -> dict[str, int]:
    kv: dict[str, int] = {}
    if not path.exists():
        return kv
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if "(" not in s or not s.endswith(");"):
            continue
        k, rest = s.split("(", 1)
        k, v = k.strip(), rest[:-2].strip()
        if v.lstrip("-").isdigit():
            kv[k] = int(v)
    return kv


def _jp08_release_room_s(kv: dict[str, int], max_room: float = 4.0) -> float:
    x = kv.get("ENV2 RELEASE", 0) / 255.0
    tau = 0.0023 + 0.9 * (x ** 2.3) * 4.5
    return round(max(0.55, min(max_room, 3.0 * tau)), 2)


def _jp08_feature_tags(kv: dict[str, int]) -> list[str]:
    tags = [
        f"assign:{_JP08_ASSIGN.get(kv.get('ASSIGN MODE', 0), '?')}",
        f"slope:{'-12dB' if kv.get('FLT LPF SLOPE', 0) else '-24dB'}",
        f"pwm:{_JP08_PWM.get(kv.get('PWM SOURCE', 1), '?')}",
        f"porta:{'ON' if kv.get('PORTA SW', 0) else 'OFF'}",
    ]
    for k, tag in [
        ("OSC1 CROSS MOD", "has_xmod"),
        ("OSC2 SYNC", "has_sync"),
        ("OSC LFO MOD", "has_vco_lfo"),
        ("OSC ENV MOD", "has_vco_env"),
        ("FLT LFO MOD", "has_vcf_lfo"),
        ("FLT KEY FOLLOW", "has_vcf_kybd"),
        ("HPF", "has_hpf"),
        ("RESONANCE", "has_res"),
    ]:
        if kv.get(k, 0) > 0:
            tags.append(tag)
    if kv.get("MIX BALANCE", 0) > 0:
        tags.append("has_vco2")
    if kv.get("ENV2 RELEASE", 0) >= 110:
        tags.append("long_release")
    return tags


def _parse_sh01a_prm(path: Path) -> dict[str, int]:
    kv: dict[str, int] = {}
    if not path.exists():
        return kv
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip()
        if v.lstrip("-").isdigit():
            kv[k] = int(v)
    return kv


def _sh01a_release_room_s(kv: dict[str, int], max_room: float = 4.0) -> float:
    if kv.get("VcaEnvMode", 1) == 0:
        return 0.55
    x = kv.get("EnvRelease", 0) / 255.0
    tau = 0.0025 + 0.28 * x + 1.42 * x * x
    return round(max(0.55, min(max_room, 3.5 * tau)), 2)


def _sh01a_feature_tags(kv: dict[str, int]) -> list[str]:
    tags = [
        f"assign:{_SH01A_ASSIGN.get(kv.get('AsgnMode', 0), '?')}",
        f"vca:{_SH01A_VCA.get(kv.get('VcaEnvMode', 1), '?')}",
        f"pwm:{_SH01A_PWM.get(kv.get('VcoPwmSource', 1), '?')}",
        f"porta:{_SH01A_PORTA.get(kv.get('PortamentoMode', 0), '?')}",
        f"lfo_mode:{'ADV' if kv.get('LfoMode', 0) else 'ORIG'}",
        f"noise_mode:{'VAR' if kv.get('NoiseMode', 0) else 'ORIG'}",
    ]
    for k, tag in [
        ("VcoModDepth", "has_vco_mod"),
        ("VcfModDepth", "has_vcf_mod"),
        ("VcfKeyFollow", "has_vcf_kybd"),
        ("MixSubLevel", "has_sub"),
        ("MixNoiseLevel", "has_noise"),
    ]:
        if kv.get(k, 0) > 0:
            tags.append(tag)
    if kv.get("BendDepthVco", 0) > 0 or kv.get("BendDepthVcf", 0) > 0:
        tags.append("has_bender")
    if kv.get("EnvRelease", 0) >= 110:
        tags.append("long_release")
    return tags


def _standard_preset_phrase() -> list[dict[str, Any]]:
    return [
        {"type": "note_on",  "t": 0.02, "note": 48, "vel": 100},
        {"type": "note_on",  "t": 0.38, "note": 55, "vel": 100},
        {"type": "note_off", "t": 0.44, "note": 48, "vel": 0},
        {"type": "note_off", "t": 0.84, "note": 55, "vel": 0},
        {"type": "note_on",  "t": 0.98, "note": 48, "vel": 100},
        {"type": "note_on",  "t": 0.98, "note": 52, "vel": 100},
        {"type": "note_on",  "t": 0.98, "note": 55, "vel": 100},
        {"type": "note_off", "t": 1.48, "note": 48, "vel": 0},
        {"type": "note_off", "t": 1.48, "note": 52, "vel": 0},
        {"type": "note_off", "t": 1.48, "note": 55, "vel": 0},
    ]


def build_preset_bank_suite(
    profile_id: str,
    patch_dir: str | Path | None = None,
    num_presets: int | None = None,
    bank_lsb: int | None = None,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Build a multi-variation preset comparison suite + metadata map for any supported synth profile."""
    if profile_id not in SUPPORTED_PROFILES:
        raise ValueError(f"Unsupported profile {profile_id!r}")

    count = int(num_presets or (64 if profile_id in ("sh01a", "jp08") else 32))
    default_patch_dirs = {
        "sh01a": Path(r"C:\Users\Alan\Development\OpenAM01\patches"),
        "jp08": Path(r"C:\Users\Alan\Development\OpenAM08\patches"),
    }
    pdir = Path(patch_dir) if patch_dir else default_patch_dirs.get(profile_id)

    # Synth-specific CCs for filter_sweep & env_tweak variations
    if profile_id == "sh01a":
        res_cc, env_d_cc, env_s_cc = 71, 75, 30
        vst_extra: dict[str, Any] = {"voices": "4 VOICES"}
    elif profile_id == "nl3":
        res_cc, env_d_cc, env_s_cc = 42, 36, 37
        vst_extra = {}
    else:  # jp08
        res_cc, env_d_cc, env_s_cc = 71, 75, 56
        vst_extra = {"voices": "4 VOICES"}

    cases: list[dict[str, Any]] = [{
        "id": "cal_init_saw_c4",
        "name": "Calibration: Open Saw C4",
        "category": "calibration",
        "description": "Open-filter sawtooth at C4 for single-scalar hardware gain calibration.",
        "is_calibration": True,
        "use_init_ccs": True,
        "duration_s": 1.0,
        "analysis_window": [0.05, 0.65],
        "events": [{"type": "note", "t": 0.02, "dur": 0.70, "note": 60, "vel": 100}],
    }]
    meta_by_case: dict[str, dict[str, Any]] = {}

    for pc in range(count):
        if profile_id in ("sh01a", "jp08"):
            bank = pc // 8 + 1
            slot = pc % 8 + 1
            pname = f"{bank}-{slot}"
            pid = f"p{bank}_{slot}"
        else:
            pname = f"P{pc + 1:03d}"
            pid = f"p{pc + 1:03d}"

        tags: list[str] = []
        r_full = 1.60
        r_var = 1.10
        label_extra = ""
        if profile_id == "sh01a" and pdir is not None:
            kv = _parse_sh01a_prm(pdir / f"SH01A_PATCH{pc // 8 + 1}_{pc % 8 + 1:02d}.PRM")
            if kv:
                tags = _sh01a_feature_tags(kv)
                r_full = _sh01a_release_room_s(kv, max_room=4.0)
                r_var = _sh01a_release_room_s(kv, max_room=2.0)
                label_extra = f" ({_SH01A_ASSIGN.get(kv.get('AsgnMode', 0), 'MONO')})"
        elif profile_id == "jp08" and pdir is not None:
            kv = _parse_jp08_prm(pdir / f"JP08_PATCH{pc + 1}.PRM")
            if kv:
                tags = _jp08_feature_tags(kv)
                r_full = _jp08_release_room_s(kv, max_room=3.2)
                r_var = _jp08_release_room_s(kv, max_room=1.8)
                label_extra = f" ({_JP08_ASSIGN.get(kv.get('ASSIGN MODE', 0), 'POLY1')})"
        if not tags:
            tags = [f"bank:{bank_lsb if bank_lsb is not None else 0}"]

        common: dict[str, Any] = {"use_init_ccs": False, "program": pc}
        if bank_lsb is not None:
            common["bank_lsb"] = int(bank_lsb)
        if vst_extra:
            common["vst_setup_params"] = dict(vst_extra)

        c_base = {
            **common,
            "id": f"{pid}_base",
            "name": f"Preset {pname}{label_extra} — Base",
            "category": "base",
            "description": f"Patch {pname} untouched | rel_room={r_full:.2f}s | {', '.join(tags)}",
            "duration_s": round(1.48 + r_full, 2),
            "events": _standard_preset_phrase(),
        }
        c_bend = {
            **common,
            "id": f"{pid}_bend_mod",
            "name": f"Preset {pname} — Bend & Mod",
            "category": "bend_mod",
            "description": f"Patch {pname} with Pitch Bend (+100%/-100%) and Mod Wheel (CC1=127).",
            "duration_s": round(1.32 + r_var, 2),
            "events": [
                {"type": "note_on", "t": 0.02, "note": 55, "vel": 100},
                {"type": "pitch_bend", "t": 0.22, "value": 16383},
                {"type": "pitch_bend", "t": 0.50, "value": 0},
                {"type": "pitch_bend", "t": 0.78, "value": 8192},
                {"type": "cc", "t": 0.82, "cc": 1, "val": 127},
                {"type": "cc", "t": 1.28, "cc": 1, "val": 0},
                {"type": "note_off", "t": 1.32, "note": 55, "vel": 0},
            ],
        }
        c_filt = {
            **common,
            "id": f"{pid}_filter_sweep",
            "name": f"Preset {pname} — Cutoff Sweep",
            "category": "filter_sweep",
            "description": f"Patch {pname} with live CC74 cutoff sweep (35->120) and Res CC{res_cc}=75.",
            "duration_s": round(1.22 + min(r_var, 1.5), 2),
            "setup_ccs": [_cc(74, 35, "Cutoff = 35"), _cc(res_cc, 75, "Res = 75")],
            "events": [
                {"type": "note", "t": 0.02, "dur": 1.20, "note": 48, "vel": 100},
                {"type": "cc_ramp", "t": 0.12, "t_end": 1.12, "cc": 74, "start": 35, "end": 120, "steps": 22},
            ],
        }
        c_oct = {
            **common,
            "id": f"{pid}_octaves",
            "name": f"Preset {pname} — C2 & C5",
            "category": "octaves",
            "description": f"Patch {pname} across low C2 (36) and high C5 (72).",
            "duration_s": round(1.20 + min(r_var, 1.8), 2),
            "events": [
                {"type": "note", "t": 0.02, "dur": 0.50, "note": 36, "vel": 100},
                {"type": "note", "t": 0.68, "dur": 0.52, "note": 72, "vel": 100},
            ],
        }
        c_env = {
            **common,
            "id": f"{pid}_env_tweak",
            "name": f"Preset {pname} — ADSR/VCF Tweak",
            "category": "env_tweak",
            "description": f"Patch {pname} with live ADSR (A=0, D=45, S=30, R=40) and Cutoff=72.",
            "duration_s": 1.85,
            "setup_ccs": [
                _cc(73, 0, "Attack = 0"),
                _cc(env_d_cc, 45, "Decay = 45"),
                _cc(env_s_cc, 30, "Sustain = 30"),
                _cc(72, 40, "Release = 40"),
                _cc(74, 72, "Cutoff = 72"),
            ],
            "events": [
                {"type": "note", "t": 0.02, "dur": 0.42, "note": 48, "vel": 100},
                {"type": "note", "t": 0.60, "dur": 0.40, "note": 55, "vel": 100},
            ],
        }

        for var, c in [
            ("base", c_base),
            ("bend_mod", c_bend),
            ("filter_sweep", c_filt),
            ("octaves", c_oct),
            ("env_tweak", c_env),
        ]:
            cases.append(c)
            meta_by_case[c["id"]] = {"preset": pname, "variation": var, "tags": tags}

    suite_id = f"{profile_id}_all{count}_full"
    suite = {
        "id": suite_id,
        "name": f"{profile_id.upper()} {count}-Preset x 5-Variation Suite ({len(cases)} Cases)",
        "profile_id": profile_id,
        "description": f"Automated {count}-preset bank comparison across 5 live variations per patch.",
        "cases": cases,
    }
    return suite, meta_by_case


def write_suites(
    profile_selector: str = "all",
    kind: str = "porta_unison",
    suites_dir: str | Path | None = None,
    num_presets: int | None = None,
    bank_lsb: int | None = None,
    patch_dir: str | Path | None = None,
) -> list[Path]:
    """Generate and write one or more diagnostic/preset suites into suites_dir."""
    out_root = Path(suites_dir) if suites_dir else (Path(__file__).resolve().parents[2] / "suites")
    out_root.mkdir(parents=True, exist_ok=True)
    profiles = list(SUPPORTED_PROFILES) if profile_selector == "all" else [profile_selector]
    written: list[Path] = []

    for pid in profiles:
        if kind in ("porta_unison", "all"):
            suite = build_porta_unison_suite(pid)
            p = out_root / f"{suite['id']}.json"
            p.write_text(json.dumps(suite, indent=2), encoding="utf-8")
            written.append(p)
        if kind in ("preset_bank", "all"):
            suite, meta = build_preset_bank_suite(
                pid,
                patch_dir=patch_dir,
                num_presets=num_presets,
                bank_lsb=bank_lsb,
            )
            p = out_root / f"{suite['id']}.json"
            m = out_root / f"{suite['id'].replace('_full', '')}_meta.json"
            p.write_text(json.dumps(suite, indent=2), encoding="utf-8")
            m.write_text(json.dumps(meta, indent=2), encoding="utf-8")
            written.extend([p, m])
    return written
