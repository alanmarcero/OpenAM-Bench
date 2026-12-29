"""Generate Pro-800 analog-physics capture suites and OpenAM-R2 128-patch regression suite."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SUITES_DIR = REPO_ROOT / "suites"


def _note_ev(note: int, dur: float, t: float = 0.05, vel: int = 100) -> list[dict[str, Any]]:
    return [{"type": "note", "t": round(t, 4), "dur": round(dur, 4), "note": note, "vel": vel}]


def _chord_ev(notes: tuple[int, ...], dur: float, t: float = 0.05, vel: int = 100) -> list[dict[str, Any]]:
    evs: list[dict[str, Any]] = []
    for n in notes:
        evs.append({"type": "note_on", "t": round(t, 4), "note": n, "vel": vel})
    for n in notes:
        evs.append({"type": "note_off", "t": round(t + dur, 4), "note": n, "vel": 0})
    return evs


def _staccato_train(note: int, count: int = 32, note_dur: float = 0.16, period: float = 0.26, t0: float = 0.05) -> tuple[list[dict[str, Any]], float]:
    evs: list[dict[str, Any]] = []
    for i in range(count):
        ti = t0 + i * period
        evs.append({"type": "note", "t": round(ti, 4), "dur": round(note_dur, 4), "note": note, "vel": 100})
    return evs, round(t0 + count * period + 0.25, 3)


def _osc_off_ccs() -> list[dict[str, Any]]:
    return [
        {"cc": 9, "val": 0, "name": "Osc A Vol = 0"},
        {"cc": 81, "val": 0, "name": "Osc A Vol LSB = 0"},
        {"cc": 12, "val": 0, "name": "Osc B Vol = 0"},
        {"cc": 84, "val": 0, "name": "Osc B Vol LSB = 0"},
        {"cc": 48, "val": 0, "name": "Osc A Saw = OFF"},
        {"cc": 49, "val": 0, "name": "Osc A Tri = OFF"},
        {"cc": 50, "val": 0, "name": "Osc A Sq = OFF"},
        {"cc": 51, "val": 0, "name": "Osc B Saw = OFF"},
        {"cc": 52, "val": 0, "name": "Osc B Tri = OFF"},
        {"cc": 53, "val": 0, "name": "Osc B Sq = OFF"},
    ]


def build_p800_core() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_init_saw_c4",
            "name": "Calibration Init Saw C4",
            "category": "calibration",
            "description": "1-voice open-VCF Osc A Saw at C4 for baseline gain calibration.",
            "is_calibration": True,
            "duration_s": 0.95,
            "analysis_window": [0.10, 0.70],
            "events": _note_ev(60, 0.72),
        },
        {
            "id": "osc_a_saw_c3",
            "name": "Osc A Saw C3",
            "category": "oscillator",
            "description": "Open-VCF Osc A Saw at C3.",
            "duration_s": 0.95,
            "analysis_window": [0.10, 0.70],
            "events": _note_ev(48, 0.72),
        },
        {
            "id": "osc_a_saw_c5",
            "name": "Osc A Saw C5",
            "category": "oscillator",
            "description": "Open-VCF Osc A Saw at C5.",
            "duration_s": 0.95,
            "analysis_window": [0.10, 0.70],
            "events": _note_ev(72, 0.72),
        },
        {
            "id": "osc_a_sq50_c4",
            "name": "Osc A Square 50% C4",
            "category": "oscillator",
            "description": "Open-VCF Osc A 50% Square at C4.",
            "duration_s": 0.95,
            "analysis_window": [0.10, 0.70],
            "setup_ccs": [{"cc": 48, "val": 0}, {"cc": 49, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64}],
            "vst_setup_params": {"a_osc_1_shape": "Pulse", "a_osc_1_shape_mod": 50},
            "events": _note_ev(60, 0.72),
        },
        {
            "id": "vcf_24db_mid_res0",
            "name": "4-Pole VCF Mid Cutoff Res 0",
            "category": "filter",
            "description": "Osc A Saw C3 through 4-pole Curtis VCF at mid cutoff (~840 Hz), Res 0.",
            "duration_s": 0.95,
            "analysis_window": [0.10, 0.70],
            "setup_ccs": [{"cc": 15, "val": 64}, {"cc": 87, "val": 0}, {"cc": 16, "val": 0}],
            "vst_setup_params": {"a_cutoff": 104, "a_resonance": 0},
            "events": _note_ev(48, 0.72),
        },
        {
            "id": "vcf_24db_mid_res64",
            "name": "4-Pole VCF Mid Cutoff Res 50%",
            "category": "filter",
            "description": "Osc A Saw C3 through 4-pole Curtis VCF at mid cutoff (~840 Hz), Res 64.",
            "duration_s": 0.95,
            "analysis_window": [0.10, 0.70],
            "setup_ccs": [{"cc": 15, "val": 64}, {"cc": 87, "val": 0}, {"cc": 16, "val": 64}],
            "vst_setup_params": {"a_cutoff": 104, "a_resonance": 64},
            "events": _note_ev(48, 0.72),
        },
        {
            "id": "vcf_24db_mid_res96",
            "name": "4-Pole VCF Mid Cutoff Res 75%",
            "category": "filter",
            "description": "Osc A Saw C3 through 4-pole Curtis VCF at mid cutoff (~840 Hz), Res 96.",
            "duration_s": 0.95,
            "analysis_window": [0.10, 0.70],
            "setup_ccs": [{"cc": 15, "val": 64}, {"cc": 87, "val": 0}, {"cc": 16, "val": 96}],
            "vst_setup_params": {"a_cutoff": 104, "a_resonance": 96},
            "events": _note_ev(48, 0.72),
        },
        {
            "id": "vcf_cutoff_sweep",
            "name": "4-Pole VCF Cutoff Ramp Sweep",
            "category": "filter",
            "description": "Continuous CC 15 cutoff ramp from low to open at Res 64.",
            "duration_s": 1.55,
            "setup_ccs": [{"cc": 15, "val": 32}, {"cc": 16, "val": 64}],
            "events": [
                {"type": "note", "t": 0.05, "dur": 1.35, "note": 48, "vel": 100},
                {"type": "cc_ramp", "t": 0.10, "t_end": 1.30, "cc": 15, "start": 32, "end": 120, "steps": 32},
            ],
        },
        {
            "id": "vcf_selfosc_cut64",
            "name": "4-Pole VCF Self-Oscillation ~822 Hz",
            "category": "filter",
            "description": "Zero-input 4-pole self-oscillation at CC 15=64 (~822 Hz), Res=127.",
            "duration_s": 0.95,
            "analysis_window": [0.15, 0.70],
            "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": 64}, {"cc": 87, "val": 0}, {"cc": 16, "val": 127}],
            "vst_setup_params": {"a_osc_1_shape": "Off", "a_cutoff": 104.0, "a_resonance": 127.0},
            "events": _note_ev(60, 0.72),
        },
        {
            "id": "noise_open_vcf",
            "name": "White Noise Open VCF",
            "category": "noise",
            "description": "Pure noise generator through wide-open 4-pole VCF.",
            "duration_s": 1.15,
            "analysis_window": [0.10, 0.90],
            "setup_ccs": [*_osc_off_ccs(), {"cc": 37, "val": 127}],
            "vst_setup_params": {"a_osc_1_shape": "Off", "a_noise": 127.0},
            "events": _note_ev(60, 0.92),
        },
        {
            "id": "dual_saw_unison_beat",
            "name": "Dual Osc Saw Slight Detune C3",
            "category": "oscillator",
            "description": "Osc A + Osc B saws slightly detuned (+3 ct) into open VCF.",
            "duration_s": 1.35,
            "analysis_window": [0.10, 1.10],
            "setup_ccs": [{"cc": 9, "val": 96}, {"cc": 12, "val": 96}, {"cc": 51, "val": 127}, {"cc": 14, "val": 64}],
            "vst_setup_params": {"a_osc_2_shape": "Sawtooth", "a_osc_mix": 64.0, "a_osc_2_fine_tune": 3.0},
            "events": _note_ev(48, 1.12),
        },
        {
            "id": "poly_chord_4v_saw",
            "name": "4-Voice Poly Chord Saw",
            "category": "polyphony",
            "description": "4-voice Cmaj7 chord through open VCF.",
            "duration_s": 1.05,
            "analysis_window": [0.10, 0.80],
            "events": _chord_ev((48, 52, 55, 59), 0.82),
        },
        {
            "id": "poly_chord_8v_saw",
            "name": "8-Voice Full Poly Chord Saw",
            "category": "polyphony",
            "description": "All 8 voices sounding simultaneously into analog summing bus.",
            "duration_s": 1.05,
            "analysis_window": [0.10, 0.80],
            "events": _chord_ev((36, 43, 48, 52, 55, 59, 64, 67), 0.82),
        },
        {
            "id": "unison_8v_det16_c3",
            "name": "8-Voice Unison Detune 16 C3",
            "category": "unison",
            "description": "8-voice analog unison stack with tight detune at C3.",
            "duration_s": 1.35,
            "analysis_window": [0.10, 1.10],
            "setup_ccs": [{"cc": 65, "val": 127}, {"cc": 36, "val": 16}],
            "vst_setup_params": {"a_unison": True, "a_unison_mode": "8", "a_unison_detune": 4.0},
            "events": _note_ev(48, 1.12),
        },
        {
            "id": "unison_8v_det48_c3",
            "name": "8-Voice Unison Detune 48 C3",
            "category": "unison",
            "description": "8-voice analog unison stack with wide detune at C3.",
            "duration_s": 1.35,
            "analysis_window": [0.10, 1.10],
            "setup_ccs": [{"cc": 65, "val": 127}, {"cc": 36, "val": 48}],
            "vst_setup_params": {"a_unison": True, "a_unison_mode": "8", "a_unison_detune": 10.0},
            "events": _note_ev(48, 1.12),
        },
    ]
    return {
        "id": "p800_core",
        "name": "Pro-800 vs OpenAM-R2 Core Physics Suite",
        "profile_id": "p800",
        "description": "Core 8-voice Curtis oscillator, 4-pole ladder, poly summing, and 8-voice unison comparisons.",
        "cases": cases,
    }


def build_p800_vcf_4pole() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_open_saw_c3",
            "name": "Reference 1v Saw C3 Open VCF",
            "category": "calibration",
            "description": "1-voice Osc A Saw (Vol 127) at C3 with wide-open VCF (Cut=127, Res=0).",
            "is_calibration": True,
            "duration_s": 1.10,
            "events": _note_ev(48, 0.90),
        },
        {
            "id": "noise_ref_open_cut127_res0",
            "name": "Open-VCF White Noise PSD Reference",
            "category": "vcf_noise_psd",
            "description": "2.2s pure white noise through open VCF (Cut=127, Res=0) to deconvolve noise source tilt.",
            "duration_s": 2.40,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 37, "val": 127}, {"cc": 15, "val": 127}, {"cc": 87, "val": 127}, {"cc": 16, "val": 0}],
            "events": _note_ev(60, 2.15),
        },
    ]

    # Pass A: Pure White-Noise Transfer Function across 3 Cutoffs x 11 Resonance steps
    cut_anchors = [(44, "275hz"), (67, "1khz"), (93, "3k8hz")]
    res_grid = [0, 24, 48, 64, 80, 92, 100, 108, 114, 120, 127]
    for cut_cc, cut_tag in cut_anchors:
        for res_cc in res_grid:
            cases.append({
                "id": f"noise_cut{cut_cc}_{cut_tag}_res{res_cc:03d}",
                "name": f"White Noise Transfer Cut={cut_cc} ({cut_tag}) Res={res_cc}",
                "category": "vcf_noise_psd",
                "description": f"Long-averaged white-noise PSD at CC 15={cut_cc}, CC 16={res_cc}.",
                "duration_s": 1.85,
                "setup_ccs": [
                    *_osc_off_ccs(),
                    {"cc": 37, "val": 127},
                    {"cc": 15, "val": cut_cc},
                    {"cc": 87, "val": 0},
                    {"cc": 16, "val": res_cc},
                    {"cc": 88, "val": 0},
                ],
                "events": _note_ev(60, 1.60),
            })

    # Pass B: Zero-Input Self-Oscillation Onset & OTA Harmonics (H2, H3 dBc)
    for cut_cc in (48, 64, 80, 96):
        for res_cc in (88, 96, 102, 106, 110, 114, 118, 122, 127):
            cases.append({
                "id": f"selfosc_cut{cut_cc}_res{res_cc:03d}",
                "name": f"Zero-Input Self-Osc Cut={cut_cc} Res={res_cc}",
                "category": "vcf_selfosc",
                "description": f"Oscillators & Noise completely off; measures exact k_osc onset, amplitude, and H2/H3 distortion at Cut={cut_cc}, Res={res_cc}.",
                "duration_s": 1.15,
                "setup_ccs": [
                    *_osc_off_ccs(),
                    {"cc": 37, "val": 0},
                    {"cc": 15, "val": cut_cc},
                    {"cc": 87, "val": 0},
                    {"cc": 16, "val": res_cc},
                    {"cc": 88, "val": 0},
                ],
                "events": _note_ev(60, 0.92),
            })

    # Pass C: Passband Bass Droop & Nonlinear Ladder Input Drive (1 Saw @ Vol 64/96/127 vs 2 Detuned Saws)
    for res_cc in (0, 32, 64, 88, 104, 116, 127):
        cases.append({
            "id": f"droop_1saw_c2_cut72_res{res_cc:03d}",
            "name": f"Passband Bass Droop 1-Saw C2 Cut=72 Res={res_cc}",
            "category": "vcf_bass_droop",
            "description": f"C2 (65.4 Hz) Saw well below ~1.3 kHz cutoff (CC 15=72) across Res={res_cc} to measure fundamental passband loss.",
            "duration_s": 1.05,
            "setup_ccs": [{"cc": 9, "val": 127}, {"cc": 15, "val": 72}, {"cc": 87, "val": 0}, {"cc": 16, "val": res_cc}],
            "events": _note_ev(36, 0.85),
        })
    for drive_tag, setup_drive in [
        ("vol64_1saw",  [{"cc": 9, "val": 64},  {"cc": 12, "val": 0},   {"cc": 51, "val": 0}]),
        ("vol96_1saw",  [{"cc": 9, "val": 96},  {"cc": 12, "val": 0},   {"cc": 51, "val": 0}]),
        ("vol127_1saw", [{"cc": 9, "val": 127}, {"cc": 12, "val": 0},   {"cc": 51, "val": 0}]),
        ("vol127_2saw", [{"cc": 9, "val": 127}, {"cc": 12, "val": 127}, {"cc": 51, "val": 127}, {"cc": 14, "val": 65}]),
        ("vol127_2saw_nz", [{"cc": 9, "val": 127}, {"cc": 12, "val": 127}, {"cc": 51, "val": 127}, {"cc": 14, "val": 65}, {"cc": 37, "val": 127}]),
    ]:
        for res_cc in (0, 88, 120):
            cases.append({
                "id": f"drive_{drive_tag}_cut67_res{res_cc:03d}",
                "name": f"VCF Input Drive {drive_tag} Cut=67 Res={res_cc}",
                "category": "vcf_drive",
                "description": f"Ladder input saturation & resonance compression under {drive_tag} at Cut=67, Res={res_cc}.",
                "duration_s": 1.15,
                "setup_ccs": [*setup_drive, {"cc": 15, "val": 67}, {"cc": 87, "val": 0}, {"cc": 16, "val": res_cc}],
                "events": _note_ev(48, 0.92),
            })

    return {
        "id": "p800_vcf_4pole",
        "name": "Pro-800 V3320 4-Pole Curtis Ladder Physics Suite",
        "profile_id": "p800",
        "description": "White-noise transfer PSDs, self-oscillation threshold & OTA harmonics, passband bass droop, and nonlinear drive.",
        "cases": cases,
    }


def build_p800_voice_tolerances() -> dict[str, Any]:
    evs_32, dur_32 = _staccato_train(note=60, count=32, note_dur=0.17, period=0.27)
    evs_32_c5, dur_32_c5 = _staccato_train(note=72, count=32, note_dur=0.17, period=0.27)
    evs_env, dur_env = _staccato_train(note=60, count=32, note_dur=0.28, period=0.38)
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_1v_ref",
            "name": "Calibration Reference Saw C4",
            "category": "calibration",
            "description": "Reference 1-voice Saw C4.",
            "is_calibration": True,
            "duration_s": 0.90,
            "events": _note_ev(60, 0.70),
        },
        {
            "id": "rr32_selfosc_cut64_res127",
            "name": "32x Round-Robin VCF Self-Osc Cut=64 (~822 Hz)",
            "category": "voice_vcf_tol",
            "description": "4 full 8-voice cycles of pure VCF self-oscillation to extract per-voice calCut (cents) and calRes (dB).",
            "duration_s": dur_32,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": 64}, {"cc": 87, "val": 0}, {"cc": 16, "val": 127}, {"cc": 22, "val": 0}],
            "events": evs_32,
        },
        {
            "id": "rr32_selfosc_cut80_res127",
            "name": "32x Round-Robin VCF Self-Osc Cut=80 (~1.91 kHz)",
            "category": "voice_vcf_tol",
            "description": "4 full 8-voice cycles of VCF self-oscillation at 1.91 kHz to confirm octave-invariant calCut.",
            "duration_s": dur_32,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": 80}, {"cc": 87, "val": 0}, {"cc": 16, "val": 127}, {"cc": 22, "val": 0}],
            "events": evs_32,
        },
        {
            "id": "rr32_osca_saw_c4_open",
            "name": "32x Round-Robin Osc A Saw C4 Open VCF",
            "category": "voice_vco_vca_tol",
            "description": "4 full 8-voice cycles of open-VCF Osc A Saw at C4 for per-voice VCO pitch and VCA gain (calGain dB).",
            "duration_s": dur_32,
            "setup_ccs": [{"cc": 22, "val": 0}],
            "events": evs_32,
        },
        {
            "id": "rr32_osca_saw_c5_open",
            "name": "32x Round-Robin Osc A Saw C5 Open VCF",
            "category": "voice_vco_vca_tol",
            "description": "4 full 8-voice cycles of open-VCF Osc A Saw at C5 for multi-octave VCO tracking and VCA gain.",
            "duration_s": dur_32_c5,
            "setup_ccs": [{"cc": 22, "val": 0}],
            "events": evs_32_c5,
        },
        {
            "id": "rr32_oscb_saw_c4_open",
            "name": "32x Round-Robin Osc B Saw C4 Open VCF",
            "category": "voice_vco_vca_tol",
            "description": "4 full 8-voice cycles of open-VCF Osc B Saw at C4 for independent VCO B card tolerance.",
            "duration_s": dur_32,
            "setup_ccs": [{"cc": 9, "val": 0}, {"cc": 48, "val": 0}, {"cc": 49, "val": 0}, {"cc": 12, "val": 127}, {"cc": 51, "val": 127}, {"cc": 22, "val": 0}],
            "events": evs_32,
        },
        {
            "id": "rr32_vca_perc_decay",
            "name": "32x Round-Robin VCA Percussive Decay",
            "category": "voice_env_tol",
            "description": "4 full 8-voice cycles of percussive VCA decay (A=0, D=42, S=0, R=0) to measure per-voice envelope/OTA timing spread (calEnv).",
            "duration_s": dur_env,
            "setup_ccs": [{"cc": 25, "val": 0}, {"cc": 24, "val": 42}, {"cc": 23, "val": 0}, {"cc": 22, "val": 0}],
            "events": evs_env,
        },
    ]
    return {
        "id": "p800_voice_tolerances",
        "name": "Pro-800 8-Voice Analog Component Tolerance Suite",
        "profile_id": "p800",
        "description": "32-note (4 x 8-voice) round-robin captures isolating static per-voice VCF cutoff, resonance, VCO pitch, VCA gain, and envelope timing tolerances.",
        "cases": cases,
    }


def build_p800_vco_slop_drift() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c4",
            "name": "Calibration Saw C4",
            "category": "calibration",
            "description": "Reference 1-voice Saw C4.",
            "is_calibration": True,
            "duration_s": 1.00,
            "events": _note_ev(60, 0.80),
        },
        {
            "id": "drift_35s_osca_tri_like_c3",
            "name": "35s Held V3340 Osc A Saw C3 Thermal Drift",
            "category": "vco_drift",
            "description": "35-second continuous held V3340 Osc A at C3 for f0(t) wander PSD and correlation time tau.",
            "duration_s": 35.4,
            "events": _note_ev(48, 35.0),
        },
        {
            "id": "drift_35s_osca_saw_c4",
            "name": "35s Held V3340 Osc A Saw C4 Thermal Drift",
            "category": "vco_drift",
            "description": "35-second continuous held V3340 Osc A at C4 for f0(t) wander PSD and correlation time tau.",
            "duration_s": 35.4,
            "events": _note_ev(60, 35.0),
        },
        {
            "id": "drift_35s_osca_saw_c5",
            "name": "35s Held V3340 Osc A Saw C5 Thermal Drift",
            "category": "vco_drift",
            "description": "35-second continuous held V3340 Osc A at C5 for f0(t) wander PSD and correlation time tau.",
            "duration_s": 35.4,
            "events": _note_ev(72, 35.0),
        },
        {
            "id": "drift_35s_oscb_tri_c4",
            "name": "35s Held V3340 Osc B Triangle C4 Thermal Drift",
            "category": "vco_drift",
            "description": "35-second continuous held V3340 Osc B Triangle at C4 for sub-0.1-cent fundamental f0(t) tracking.",
            "duration_s": 35.4,
            "setup_ccs": [{"cc": 9, "val": 0}, {"cc": 48, "val": 0}, {"cc": 49, "val": 0}, {"cc": 12, "val": 127}, {"cc": 52, "val": 127}],
            "events": _note_ev(60, 35.0),
        },
        {
            "id": "drift_25s_dual_vco_beat_c4",
            "name": "25s Held Dual-V3340 Unison Beating C4",
            "category": "vco_drift",
            "description": "25-second Osc A + Osc B unison hold showing differential V3340 thermal drift within one voice card.",
            "duration_s": 25.4,
            "setup_ccs": [{"cc": 9, "val": 96}, {"cc": 12, "val": 96}, {"cc": 51, "val": 127}],
            "events": _note_ev(60, 25.0),
        },
        {
            "id": "wave_saw_c2_open",
            "name": "V3340 Saw Waveshape C2 Open VCF",
            "category": "vco_waveshape",
            "description": "High-SNR V3340 Saw at C2 (65.4 Hz) for integrator capacitor curvature & AC coupling check.",
            "duration_s": 1.30,
            "events": _note_ev(36, 1.10),
        },
        {
            "id": "wave_saw_c4_open",
            "name": "V3340 Saw Waveshape C4 Open VCF",
            "category": "vco_waveshape",
            "description": "High-SNR V3340 Saw at C4 (261.6 Hz) for H1..H32 harmonic envelope.",
            "duration_s": 1.30,
            "events": _note_ev(60, 1.10),
        },
        {
            "id": "wave_sq50_c3_open",
            "name": "V3340 Square 50% Waveshape C3 Open VCF",
            "category": "vco_waveshape",
            "description": "High-SNR V3340 Square (PW=64) at C3 for duty-cycle symmetry (even-harmonic suppression).",
            "duration_s": 1.30,
            "setup_ccs": [{"cc": 48, "val": 0}, {"cc": 49, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64}],
            "events": _note_ev(48, 1.10),
        },
        {
            "id": "wave_pulse25_c3_open",
            "name": "V3340 Pulse 25% Waveshape C3 Open VCF",
            "category": "vco_waveshape",
            "description": "High-SNR V3340 Pulse (PW=32) at C3.",
            "duration_s": 1.30,
            "setup_ccs": [{"cc": 48, "val": 0}, {"cc": 49, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 32}],
            "events": _note_ev(48, 1.10),
        },
    ]
    return {
        "id": "p800_vco_slop_drift",
        "name": "Pro-800 V3340 Analog VCO Thermal Drift & Waveshape Suite",
        "profile_id": "p800",
        "description": "35-second continuous V3340 thermal drift captures (Osc A, Osc B Tri, Dual-VCO) and open-VCF VCO waveshape references.",
        "cases": cases,
    }


def build_p800_unison_bus() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_1v_saw_vol96",
            "name": "1-Voice Poly Saw Vol=96 C3",
            "category": "calibration",
            "description": "1-voice reference Saw at Vol=96, C3.",
            "is_calibration": True,
            "duration_s": 1.25,
            "setup_ccs": [{"cc": 9, "val": 96}],
            "events": _note_ev(48, 1.05),
        },
    ]
    # 1v VCA gain linearity & knee (Osc A Vol = 32, 64, 96, 112, 127, plus Osc A+B = 127)
    for v_osc in (32, 64, 96, 112, 127):
        cases.append({
            "id": f"vca_1v_saw_vol{v_osc:03d}",
            "name": f"1-Voice VCA Gain Curve OscA Vol={v_osc}",
            "category": "vca_linearity",
            "description": f"1-voice Saw C3 at CC 9={v_osc} to measure LM13700 VCA linearity & soft knee.",
            "duration_s": 1.15,
            "setup_ccs": [{"cc": 9, "val": v_osc}],
            "events": _note_ev(48, 0.95),
        })
    cases.append({
        "id": "vca_1v_2saws_vol127",
        "name": "1-Voice Hot VCA 2-Saws Vol=127+127",
        "category": "vca_linearity",
        "description": "1-voice both Osc A + Osc B Saws at max 127 into per-voice VCA.",
        "duration_s": 1.25,
        "setup_ccs": [{"cc": 9, "val": 127}, {"cc": 12, "val": 127}, {"cc": 51, "val": 127}, {"cc": 14, "val": 65}],
        "events": _note_ev(48, 1.05),
    })

    # 1, 2, 4, 6, 8-voice Poly Chords summing bus compression (busSat)
    poly_chords = [
        ("1v", (48,)),
        ("2v", (48, 55)),
        ("4v", (48, 52, 55, 59)),
        ("6v", (36, 43, 48, 52, 55, 59)),
        ("8v", (36, 43, 48, 52, 55, 59, 64, 67)),
    ]
    for tag, notes in poly_chords:
        cases.append({
            "id": f"bus_poly_{tag}_1saw",
            "name": f"Analog Summing Bus {tag} Poly (1-Saw Vol 127)",
            "category": "bus_summing",
            "description": f"{tag} simultaneous voices (1-Saw Vol 127) summing into analog output stage.",
            "duration_s": 1.25,
            "setup_ccs": [{"cc": 9, "val": 127}],
            "events": _chord_ev(notes, 1.05),
        })
    cases.append({
        "id": "bus_poly_8v_2saws_hot",
        "name": "Analog Summing Bus 8v Poly Hot (2-Saws Vol 127+127)",
        "category": "bus_summing",
        "description": "All 8 voices with both Osc A+B Saws at 127 summing into analog output stage (busSat knee).",
        "duration_s": 1.35,
        "setup_ccs": [{"cc": 9, "val": 127}, {"cc": 12, "val": 127}, {"cc": 51, "val": 127}, {"cc": 14, "val": 65}],
        "events": _chord_ev((36, 43, 48, 52, 55, 59, 64, 67), 1.15),
    })

    # 8-Voice Hardware Unison across Unison Detune CC 36 = 0, 8, 16, 28, 48, 72, 96
    for det in (0, 8, 16, 28, 48, 72, 96):
        cases.append({
            "id": f"unison_8v_det{det:03d}_c3",
            "name": f"8-Voice Hardware Unison Detune={det} C3",
            "category": "unison_stack",
            "description": f"8-voice Unison (CC 65=127) at Unison Detune CC 36={det}, C3 (2.4s hold for crest factor, beating & voice cent FFT).",
            "duration_s": 2.60,
            "setup_ccs": [{"cc": 65, "val": 127}, {"cc": 36, "val": det}, {"cc": 9, "val": 127}],
            "events": _note_ev(48, 2.35),
        })

    # Output-stage AC-coupling HPF (low 24.5 Hz Square droop) & HF reconstruction LPF (C6/G6 Saw harmonics up to 20 kHz)
    cases.append({
        "id": "outstage_hpf_sq_24hz",
        "name": "Output-Stage AC-Coupling HPF Step Droop (24.5 Hz Square)",
        "category": "output_stage",
        "description": "Low G0 (24.5 Hz) 50% Square wave through open VCF to measure flat-top RC droop (HPF corner Hz).",
        "duration_s": 1.35,
        "setup_ccs": [{"cc": 48, "val": 0}, {"cc": 49, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64}, {"cc": 8, "val": 48}],
        "events": _note_ev(31, 1.15),
    })
    cases.append({
        "id": "outstage_lpf_saw_c6",
        "name": "Output-Stage HF Rolloff (C6 1046.5 Hz Saw)",
        "category": "output_stage",
        "description": "High C6 (1046.5 Hz) Saw through wide-open VCF (H1..H20 spanning 1..21 kHz) to measure analog HF rolloff.",
        "duration_s": 1.35,
        "events": _note_ev(84, 1.15),
    })
    cases.append({
        "id": "outstage_lpf_saw_g6",
        "name": "Output-Stage HF Rolloff (G6 1568 Hz Saw)",
        "category": "output_stage",
        "description": "High G6 (1568 Hz) Saw through wide-open VCF (H1..H13 spanning 1.5..20.4 kHz).",
        "duration_s": 1.35,
        "events": _note_ev(91, 1.15),
    })

    return {
        "id": "p800_unison_bus",
        "name": "Pro-800 1..8 Voice Analog Summing, Unison & Output Stage Suite",
        "profile_id": "p800",
        "description": "Per-voice VCA knee, 1..8-voice summing compression, 8-voice unison detune/crest curves, AC-coupling HPF, and HF rolloff.",
        "cases": cases,
    }


def build_r2_alanm_128() -> dict[str, Any]:
    cases: list[dict[str, Any]] = []
    for idx in range(128):
        cases.append({
            "id": f"p{idx + 1:03d}_alanm",
            "name": f"Alan M '08 Patch 2-{idx + 1:03d}",
            "category": "preset_regression",
            "description": f"Pre/post calibration regression render for embedded Prophet '08 program 2-{idx + 1:03d}.",
            "is_calibration": idx == 0,
            "use_init_ccs": False,
            "program": idx,
            "vst_setup_params": {"voices": "24 Voice"},
            "duration_s": 1.45,
            "events": [
                {"type": "note", "t": 0.04, "dur": 0.36, "note": 48, "vel": 100},
                {"type": "note", "t": 0.44, "dur": 0.36, "note": 55, "vel": 100},
                *_chord_ev((60, 64, 67), dur=0.45, t=0.84, vel=100),
            ],
        })
    return {
        "id": "r2_alanm_128",
        "name": "OpenAM-R2 All 128 Alan M Prophet '08 Patches Regression Suite",
        "profile_id": "p800",
        "description": "Renders all 128 embedded Prophet '08 patches before and after Curtis analog-physics calibration to enforce zero patch breakage.",
        "cases": cases,
    }


def main() -> None:
    SUITES_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        build_p800_core,
        build_p800_vcf_4pole,
        build_p800_voice_tolerances,
        build_p800_vco_slop_drift,
        build_p800_unison_bus,
        build_r2_alanm_128,
    ]
    for fn in builders:
        suite = fn()
        out_path = SUITES_DIR / f"{suite['id']}.json"
        out_path.write_text(json.dumps(suite, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {out_path} ({len(suite['cases'])} cases)")


if __name__ == "__main__":
    main()
