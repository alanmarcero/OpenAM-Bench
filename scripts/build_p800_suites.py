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
            "description": "Osc A Saw C3 through 4-pole PA397/V3320 VCF at mid cutoff (~840 Hz), Res 0.",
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
            "description": "Osc A Saw C3 through 4-pole PA397/V3320 VCF at mid cutoff (~840 Hz), Res 64.",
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
            "description": "Osc A Saw C3 through 4-pole PA397/V3320 VCF at mid cutoff (~840 Hz), Res 96.",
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
        "description": "Core 8-voice PA397/V3320 oscillator, 4-pole ladder, poly summing, and 8-voice unison comparisons.",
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
        "name": "Pro-800 V3320 4-Pole PA397/V3320 Ladder Physics Suite",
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


def build_p800_osc_shapes_pw_sync() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_osca_saw_c4",
            "name": "Calibration Osc A Saw C4",
            "category": "calibration",
            "description": "1-voice open-VCF Osc A Saw at C4 baseline.",
            "is_calibration": True,
            "duration_s": 1.15,
            "events": _note_ev(60, 0.92),
        },
    ]

    # 1. Multi-octave raw single-oscillator waveshapes across C1..C6 on both Osc A and Osc B
    oct_notes = [(24, "c1"), (36, "c2"), (48, "c3"), (60, "c4"), (72, "c5"), (84, "c6")]
    osc_wave_configs = [
        ("osca_saw", [{"cc": 48, "val": 127}, {"cc": 49, "val": 0}, {"cc": 50, "val": 0}]),
        ("osca_tri", [{"cc": 48, "val": 0}, {"cc": 49, "val": 127}, {"cc": 50, "val": 0}]),
        ("osca_sq50", [{"cc": 48, "val": 0}, {"cc": 49, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64}]),
        ("oscb_saw", [{"cc": 9, "val": 0}, {"cc": 48, "val": 0}, {"cc": 12, "val": 127}, {"cc": 51, "val": 127}]),
        ("oscb_tri", [{"cc": 9, "val": 0}, {"cc": 48, "val": 0}, {"cc": 12, "val": 127}, {"cc": 52, "val": 127}]),
        ("oscb_sq50", [{"cc": 9, "val": 0}, {"cc": 48, "val": 0}, {"cc": 12, "val": 127}, {"cc": 53, "val": 127}, {"cc": 13, "val": 64}]),
    ]
    for w_tag, w_ccs in osc_wave_configs:
        for note_num, n_tag in oct_notes:
            cases.append({
                "id": f"shape_{w_tag}_{n_tag}",
                "name": f"Raw Waveshape {w_tag} {n_tag.upper()}",
                "category": "osc_waveshape_octaves",
                "description": f"Open-VCF {w_tag} at MIDI note {note_num} ({n_tag.upper()}) for cycle shape & harmonic phase/tilt.",
                "duration_s": 1.35,
                "setup_ccs": w_ccs,
                "events": _note_ev(note_num, 1.12),
            })

    # 2. 15-point Pulse Width duty linearity & narrow-pulse edge behavior across C2, C4, C5
    pw_grid = [0, 4, 8, 16, 24, 32, 48, 64, 80, 96, 104, 112, 120, 124, 127]
    for note_num, n_tag in [(36, "c2"), (60, "c4")]:
        for pw_cc in pw_grid:
            cases.append({
                "id": f"pw_{n_tag}_cc{pw_cc:03d}",
                "name": f"Pulse Width {n_tag.upper()} CC10={pw_cc}",
                "category": "osc_pulse_width",
                "description": f"Open-VCF Osc A Pulse at {n_tag.upper()} with PW CC 10={pw_cc}.",
                "duration_s": 1.15,
                "setup_ccs": [{"cc": 48, "val": 0}, {"cc": 49, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": pw_cc}],
                "events": _note_ev(note_num, 0.92),
            })

    # 3. Hard Sync (Osc B master -> Osc A slave, CC 54=127) across static ratios & continuous slave sweep
    sync_slave_cc8 = [67, 70, 74, 78, 83, 88, 94, 102, 110]
    for sl_cc in sync_slave_cc8:
        cases.append({
            "id": f"sync_saw_open_cc8_{sl_cc:03d}",
            "name": f"Hard Sync Saw Open VCF Slave CC8={sl_cc}",
            "category": "osc_hard_sync",
            "description": f"Osc B (C3 master, muted) syncing Osc A Saw (Free pitch CC 8={sl_cc}) into open VCF.",
            "duration_s": 1.25,
            "setup_ccs": [
                {"cc": 68, "val": 0}, {"cc": 8, "val": sl_cc}, {"cc": 9, "val": 127}, {"cc": 48, "val": 127},
                {"cc": 69, "val": 64}, {"cc": 11, "val": 64}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
                {"cc": 54, "val": 127},
            ],
            "events": _note_ev(48, 1.02),
        })
    for sl_cc in (70, 78, 88, 102):
        cases.append({
            "id": f"sync_sq50_open_cc8_{sl_cc:03d}",
            "name": f"Hard Sync Sq50 Open VCF Slave CC8={sl_cc}",
            "category": "osc_hard_sync",
            "description": f"Osc B (C3 master) syncing Osc A 50% Square (CC 8={sl_cc}) into open VCF.",
            "duration_s": 1.25,
            "setup_ccs": [
                {"cc": 68, "val": 0}, {"cc": 8, "val": sl_cc}, {"cc": 9, "val": 127},
                {"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64},
                {"cc": 69, "val": 64}, {"cc": 11, "val": 64}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
                {"cc": 54, "val": 127},
            ],
            "events": _note_ev(48, 1.02),
        })
        cases.append({
            "id": f"sync_tri_open_cc8_{sl_cc:03d}",
            "name": f"Hard Sync Tri Open VCF Slave CC8={sl_cc}",
            "category": "osc_hard_sync",
            "description": f"Osc B (C3 master) syncing Osc A Triangle (CC 8={sl_cc}) into open VCF.",
            "duration_s": 1.25,
            "setup_ccs": [
                {"cc": 68, "val": 0}, {"cc": 8, "val": sl_cc}, {"cc": 9, "val": 127},
                {"cc": 48, "val": 0}, {"cc": 49, "val": 127},
                {"cc": 69, "val": 64}, {"cc": 11, "val": 64}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
                {"cc": 54, "val": 127},
            ],
            "events": _note_ev(48, 1.02),
        })
    for res_cc in (0, 64, 100):
        cases.append({
            "id": f"sync_sweep_vcf_cut70_res{res_cc:03d}",
            "name": f"Hard Sync Slave Sweep Cut=70 Res={res_cc}",
            "category": "osc_hard_sync",
            "description": f"Continuous slave pitch sweep (CC 8: 64->114) under Hard Sync through 4-pole VCF Cut=70, Res={res_cc}.",
            "duration_s": 2.40,
            "setup_ccs": [
                {"cc": 68, "val": 0}, {"cc": 8, "val": 64}, {"cc": 9, "val": 127}, {"cc": 48, "val": 127},
                {"cc": 69, "val": 64}, {"cc": 11, "val": 64}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
                {"cc": 54, "val": 127}, {"cc": 15, "val": 70}, {"cc": 16, "val": res_cc},
            ],
            "events": [
                {"type": "note", "t": 0.05, "dur": 2.15, "note": 48, "vel": 100},
                {"type": "cc_ramp", "t": 0.12, "t_end": 2.10, "cc": 8, "start": 64, "end": 114, "steps": 50},
            ],
        })

    # 4. Long-averaged Open-VCF White Noise PSD & VCO-to-VCA Feedthrough Bleed
    cases.append({
        "id": "noise_open_4s_psd",
        "name": "4s Open-VCF White Noise High-Res PSD",
        "category": "noise_and_bleed",
        "description": "4.0s pure analog white noise through wide-open VCF to fit exact noiseLpK HF rolloff.",
        "duration_s": 4.25,
        "setup_ccs": [*_osc_off_ccs(), {"cc": 37, "val": 127}],
        "events": _note_ev(60, 4.00),
    })
    cases.append({
        "id": "bleed_vol0_saw_sw_on_c4",
        "name": "VCA-Open Mixer-Zero VCO Feedthrough Bleed (Saw ON)",
        "category": "noise_and_bleed",
        "description": "3.0s VCA-open capture with Osc A/B Vol=0 and Osc A Saw switch ON to measure narrowband feedthrough.",
        "duration_s": 3.25,
        "setup_ccs": [{"cc": 9, "val": 0}, {"cc": 12, "val": 0}, {"cc": 48, "val": 127}, {"cc": 49, "val": 0}, {"cc": 50, "val": 0}],
        "events": _note_ev(60, 3.00),
    })
    cases.append({
        "id": "bleed_vol0_all_sw_off_c4",
        "name": "VCA-Open Silent Voice Hiss Floor (All Osc Switches OFF)",
        "category": "noise_and_bleed",
        "description": "3.0s VCA-open capture with all oscillator switches OFF and Noise=0 to measure pure VCF+VCA thermal hiss.",
        "duration_s": 3.25,
        "setup_ccs": _osc_off_ccs(),
        "events": _note_ev(60, 3.00),
    })

    return {
        "id": "p800_osc_shapes_pw_sync",
        "name": "Pro-800 V3340 Multi-Octave Waveshapes, PW, Hard Sync & Bleed Suite",
        "profile_id": "p800",
        "description": "Multi-octave Osc A/B Saw/Tri/Sq shapes, 15-point PW sweeps, Hard Sync static & swept ratios, noise HF tilt, and VCO bleed.",
        "cases": cases,
    }


def build_p800_vcf_audiomod_fm() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c4_ref",
            "name": "Calibration Saw C4 Reference",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C4 baseline.",
            "is_calibration": True,
            "duration_s": 1.10,
            "events": _note_ev(60, 0.90),
        },
    ]

    # 1. Quasi-static low-freq Square Poly-Mod -> VCF depth calibration table (exact octaves vs CC 27)
    for pm_cc in (0, 16, 32, 48, 64, 80, 93, 108, 127):
        cases.append({
            "id": f"fm_scale_lowsq_cut64_pm{pm_cc:03d}",
            "name": f"Poly-Mod -> VCF Quasi-Static Scale CC27={pm_cc}",
            "category": "vcf_fm_scale",
            "description": f"Self-oscillating VCF (Cut=64, Res=127) modulated by slow Osc B Square at CC 27={pm_cc}.",
            "duration_s": 1.35,
            "setup_ccs": [
                *_osc_off_ccs(),
                {"cc": 69, "val": 127}, {"cc": 11, "val": 64}, {"cc": 53, "val": 127}, {"cc": 13, "val": 64},
                {"cc": 15, "val": 64}, {"cc": 87, "val": 0}, {"cc": 16, "val": 127},
                {"cc": 56, "val": 127}, {"cc": 27, "val": pm_cc},
            ],
            "events": _note_ev(60, 1.12),
        })

    # 2. Audio-Rate FM Bandwidth & Sideband Asymmetry on Self-Oscillating 4-Pole VCF (C1..C7 modulator frequencies!)
    mod_notes = [(24, "c1_33hz"), (36, "c2_65hz"), (48, "c3_131hz"), (60, "c4_262hz"), (72, "c5_523hz"), (84, "c6_1047hz"), (96, "c7_2093hz")]
    for wave_tag, wave_cc in [("saw", 51), ("tri", 52), ("sq50", 53)]:
        for pm_cc, oct_tag in [(48, "half_oct"), (93, "one_oct")]:
            for note_num, n_tag in mod_notes:
                if wave_tag != "tri" and note_num in (24, 96) and pm_cc == 48:
                    continue
                cases.append({
                    "id": f"fm_selfosc_{wave_tag}_{oct_tag}_{n_tag}",
                    "name": f"Self-Osc VCF FM {wave_tag} {oct_tag} @ {n_tag}",
                    "category": "vcf_fm_bandwidth",
                    "description": f"Self-oscillating V3320 (Cut=68 ~1.05kHz, Res=127) audio-rate FM by Osc B {wave_tag} at {n_tag}, CC27={pm_cc}.",
                    "duration_s": 1.25,
                    "setup_ccs": [
                        *_osc_off_ccs(),
                        {"cc": 51, "val": 127 if wave_cc == 51 else 0},
                        {"cc": 52, "val": 127 if wave_cc == 52 else 0},
                        {"cc": 53, "val": 127 if wave_cc == 53 else 0},
                        {"cc": 15, "val": 68}, {"cc": 87, "val": 0}, {"cc": 16, "val": 127},
                        {"cc": 56, "val": 127}, {"cc": 27, "val": pm_cc},
                    ],
                    "events": _note_ev(note_num, 1.02),
                })

    # 3. Audio-Rate Self-Modulation Topology (Osc A Saw audible into VCF while Osc B at 1:1 / 2:1 modulates VCF, matching OpenAM-R2 AUDIO MOD!)
    for res_cc in (0, 64, 96, 118):
        for pm_cc, am_tag in [(0, "am000"), (32, "am042"), (48, "am064"), (72, "am096"), (93, "am127")]:
            cases.append({
                "id": f"audiomod_1to1_saw_c3_cut64_res{res_cc:03d}_{am_tag}",
                "name": f"1:1 Audio-Mod Saw C3 Cut=64 Res={res_cc} {am_tag}",
                "category": "vcf_audiomod_1to1",
                "description": f"Osc A Saw C3 through 4-pole VCF (Cut=64, Res={res_cc}) with 1:1 audio-rate Saw VCF FM (CC27={pm_cc}).",
                "duration_s": 1.25,
                "setup_ccs": [
                    {"cc": 9, "val": 127}, {"cc": 48, "val": 127},
                    {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
                    {"cc": 15, "val": 64}, {"cc": 87, "val": 0}, {"cc": 16, "val": res_cc},
                    {"cc": 56, "val": 127}, {"cc": 27, "val": pm_cc},
                ],
                "events": _note_ev(48, 1.02),
            })

    return {
        "id": "p800_vcf_audiomod_fm",
        "name": "Pro-800 Audio-Rate Exponential Filter FM (AUDIO MOD) Physics Suite",
        "profile_id": "p800",
        "description": "Quasi-static octave scale, C1..C7 CV-input FM bandwidth on self-oscillating V3320, and 1:1 audio-rate Saw->VCF growl.",
        "cases": cases,
    }


def build_p800_vcf_dynamics_drive() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c3_open",
            "name": "Calibration Saw C3 Open",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C3 baseline.",
            "is_calibration": True,
            "duration_s": 1.10,
            "events": _note_ev(48, 0.90),
        },
    ]

    # 1. Self-Oscillation Thermal Bloom Latency from Silence (Res = 100..127 x Cut = 48, 64, 80, 96)
    for cut_cc in (48, 64, 80, 96):
        for res_cc in (100, 104, 108, 112, 116, 120, 127):
            cases.append({
                "id": f"bloom_cut{cut_cc}_res{res_cc:03d}",
                "name": f"Self-Osc Thermal Bloom Cut={cut_cc} Res={res_cc}",
                "category": "vcf_thermal_bloom",
                "description": f"Zero-input self-oscillation onset latency from silence at Cut={cut_cc}, Res={res_cc} (2x staccato strikes).",
                "duration_s": 1.55,
                "setup_ccs": [
                    *_osc_off_ccs(),
                    {"cc": 37, "val": 0}, {"cc": 15, "val": cut_cc}, {"cc": 87, "val": 0},
                    {"cc": 16, "val": res_cc}, {"cc": 22, "val": 0},
                ],
                "events": [
                    {"type": "note", "t": 0.05, "dur": 0.58, "note": 60, "vel": 100},
                    {"type": "note", "t": 0.80, "dur": 0.58, "note": 60, "vel": 100},
                ],
            })

    # 2. Snappy 0ms-Attack Filter Envelope Plucks & Zero-Input 808/Zap Kicks
    for res_cc in (0, 64, 96, 114, 127):
        for dec_cc in (14, 30, 52):
            cases.append({
                "id": f"pluck_saw_c2_res{res_cc:03d}_dec{dec_cc:02d}",
                "name": f"VCF Pluck Saw C2 Res={res_cc} Dec={dec_cc}",
                "category": "vcf_env_pluck",
                "description": f"0ms-attack VCF pluck (Cut=28, EnvAmt=112, Dec={dec_cc}, Sus=0, Res={res_cc}) on C2 Saw.",
                "duration_s": 1.15,
                "setup_ccs": [
                    {"cc": 15, "val": 28}, {"cc": 16, "val": res_cc}, {"cc": 17, "val": 112},
                    {"cc": 21, "val": 0}, {"cc": 20, "val": dec_cc}, {"cc": 19, "val": 0}, {"cc": 18, "val": 20},
                ],
                "events": _note_ev(36, 0.90),
            })
    for res_cc in (112, 118, 127):
        for dec_cc in (12, 24, 40):
            cases.append({
                "id": f"zap_kick_zeroin_res{res_cc:03d}_dec{dec_cc:02d}",
                "name": f"Zero-Input PA397/V3320 Filter Kick/Zap Res={res_cc} Dec={dec_cc}",
                "category": "vcf_zap_kick",
                "description": f"Oscillators OFF 4-pole self-oscillating percussion kick/zap (Cut=20, EnvAmt=116, Dec={dec_cc}, Res={res_cc}).",
                "duration_s": 1.15,
                "setup_ccs": [
                    *_osc_off_ccs(),
                    {"cc": 15, "val": 20}, {"cc": 16, "val": res_cc}, {"cc": 17, "val": 116},
                    {"cc": 21, "val": 0}, {"cc": 20, "val": dec_cc}, {"cc": 19, "val": 0}, {"cc": 18, "val": 24},
                ],
                "events": _note_ev(36, 0.90),
            })

    # 3. 2-Oscillator Fifth Intermodulation (IMD2/IMD3) & Resonance Ducking Across Drive Levels (satOta, otaGain, vcaSat)
    # Osc A = C3 (130.8 Hz), Osc B = G3 (+7 st via CC69=0, CC11=76 -> ~196.2 Hz), stepped mixer levels!
    for vol_cc in (24, 48, 72, 96, 112, 127):
        cases.append({
            "id": f"imd_open_vca_fifth_vol{vol_cc:03d}",
            "name": f"Open-VCF VCA IMD Fifth Vol={vol_cc}",
            "category": "imd_vca_vcf",
            "description": f"Osc A (C3) + Osc B (~G3) both at Vol={vol_cc} through wide-open VCF to isolate VCA/mixer IMD.",
            "duration_s": 1.35,
            "setup_ccs": [
                {"cc": 9, "val": vol_cc}, {"cc": 48, "val": 127},
                {"cc": 69, "val": 0}, {"cc": 11, "val": 76}, {"cc": 12, "val": vol_cc}, {"cc": 51, "val": 127},
                {"cc": 15, "val": 127}, {"cc": 16, "val": 0},
            ],
            "events": _note_ev(48, 1.12),
        })
        for res_cc in (0, 72, 108):
            cases.append({
                "id": f"imd_vcf_cut66_res{res_cc:03d}_vol{vol_cc:03d}",
                "name": f"4-Pole VCF IMD & Ducking Cut=66 Res={res_cc} Vol={vol_cc}",
                "category": "imd_vca_vcf",
                "description": f"Osc A (C3) + Osc B (~G3) at Vol={vol_cc} into 4-pole VCF (Cut=66 ~960Hz, Res={res_cc}) for satOta/otaGain IMD & Q ducking.",
                "duration_s": 1.35,
                "setup_ccs": [
                    {"cc": 9, "val": vol_cc}, {"cc": 48, "val": 127},
                    {"cc": 69, "val": 0}, {"cc": 11, "val": 76}, {"cc": 12, "val": vol_cc}, {"cc": 51, "val": 127},
                    {"cc": 15, "val": 66}, {"cc": 87, "val": 0}, {"cc": 16, "val": res_cc},
                ],
                "events": _note_ev(48, 1.12),
            })

    return {
        "id": "p800_vcf_dynamics_drive",
        "name": "Pro-800 Dynamic VCF Bloom, Filter Plucks/Zaps & 2-Osc IMD Drive Suite",
        "profile_id": "p800",
        "description": "Self-oscillation startup bloom latency, snappy filter-envelope plucks & 808 zaps, and 2-oscillator IMD/resonance ducking.",
        "cases": cases,
    }


def build_p800_unison_spatial_thermal() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_1v_saw_c3",
            "name": "Calibration 1v Saw C3",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C3 baseline.",
            "is_calibration": True,
            "duration_s": 1.20,
            "events": _note_ev(48, 1.00),
        },
    ]

    # 1. Multi-Octave 8-Voice Hardware Unison (C2, C3, C4, C5 x Detune = 0, 6, 12, 20, 32, 48 + Tri/Sq50 Unison)
    for note_num, n_tag in [(36, "c2"), (48, "c3"), (60, "c4"), (72, "c5")]:
        for det_cc in (0, 6, 12, 20, 32, 48):
            cases.append({
                "id": f"uni8_saw_{n_tag}_det{det_cc:03d}",
                "name": f"8v Unison Saw {n_tag.upper()} Det={det_cc}",
                "category": "unison_multioctave",
                "description": f"3.0s 8-voice Unison Saw at {n_tag.upper()}, CC 36={det_cc} for per-voice cent peaks, H1..H6 beating & attack punch.",
                "duration_s": 3.25,
                "setup_ccs": [{"cc": 65, "val": 127}, {"cc": 36, "val": det_cc}],
                "events": _note_ev(note_num, 3.00),
            })
    for w_tag, w_ccs in [
        ("tri", [{"cc": 48, "val": 0}, {"cc": 49, "val": 127}]),
        ("sq50", [{"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64}]),
        ("2saw", [{"cc": 9, "val": 104}, {"cc": 48, "val": 127}, {"cc": 12, "val": 104}, {"cc": 51, "val": 127}, {"cc": 14, "val": 65}]),
    ]:
        for det_cc in (8, 20, 40):
            cases.append({
                "id": f"uni8_{w_tag}_c3_det{det_cc:03d}",
                "name": f"8v Unison {w_tag} C3 Det={det_cc}",
                "category": "unison_waves",
                "description": f"3.0s 8-voice Unison {w_tag} at C3, CC 36={det_cc}.",
                "duration_s": 3.25,
                "setup_ccs": [*w_ccs, {"cc": 65, "val": 127}, {"cc": 36, "val": det_cc}],
                "events": _note_ev(48, 3.00),
            })

    # 2. Repeated Unison Attack Punch Ensemble (12 consecutive staccato 8-voice unison strikes to measure phase-null probability!)
    uni_strikes, uni_dur = _staccato_train(note=48, count=12, note_dur=0.22, period=0.36)
    for det_cc in (8, 20, 36):
        cases.append({
            "id": f"uni8_12strikes_c3_det{det_cc:03d}",
            "name": f"12x Staccato 8v Unison Attack Distribution Det={det_cc}",
            "category": "unison_attack_stats",
            "description": f"12 consecutive staccato 8-voice unison attacks at C3, Det={det_cc} to measure attack transient variance.",
            "duration_s": uni_dur,
            "setup_ccs": [{"cc": 65, "val": 127}, {"cc": 36, "val": det_cc}, {"cc": 22, "val": 0}],
            "events": uni_strikes,
        })

    # 3. Analog Glide / Portamento Curvature & VCF Keyboard Tracking (CC 30, CC 60)
    for glide_cc in (24, 48, 72):
        for n_from, n_to, dir_tag in [(36, 60, "up2oct"), (72, 48, "dn2oct")]:
            cases.append({
                "id": f"glide_uni_{dir_tag}_cc{glide_cc:03d}",
                "name": f"Unison Legato Glide {dir_tag} CC30={glide_cc}",
                "category": "glide_and_keytrack",
                "description": f"Legato 2-octave glide ({n_from}->{n_to}) at Glide CC 30={glide_cc} to test RC vs linear trajectory.",
                "duration_s": 2.40,
                "anchor_note": n_from,
                "setup_ccs": [{"cc": 65, "val": 127}, {"cc": 36, "val": 0}, {"cc": 30, "val": glide_cc}],
                "events": [
                    {"type": "note_on", "t": 0.05, "note": n_from, "vel": 100},
                    {"type": "note_on", "t": 0.45, "note": n_to, "vel": 100},
                    {"type": "note_off", "t": 0.50, "note": n_from, "vel": 0},
                    {"type": "note_off", "t": 2.20, "note": n_to, "vel": 0},
                ],
            })
    for kt_cc, kt_tag in [(0, "off"), (64, "half"), (127, "full")]:
        cases.append({
            "id": f"vcf_keytrack_{kt_tag}_c2_c5",
            "name": f"Self-Osc VCF Key Tracking {kt_tag.upper()} (C2..C5)",
            "category": "glide_and_keytrack",
            "description": f"Self-oscillating V3320 stepped C2->C3->C4->C5 with Keyboard Tracking CC 60={kt_cc}.",
            "duration_s": 2.35,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": 52}, {"cc": 16, "val": 127}, {"cc": 60, "val": kt_cc}],
            "events": [
                {"type": "note", "t": 0.05, "dur": 0.48, "note": 36, "vel": 100},
                {"type": "note", "t": 0.58, "dur": 0.48, "note": 48, "vel": 100},
                {"type": "note", "t": 1.11, "dur": 0.48, "note": 60, "vel": 100},
                {"type": "note", "t": 1.64, "dur": 0.48, "note": 72, "vel": 100},
            ],
        })

    # 4. 60-Second 8-Voice Post-Load Thermal Drift & Inter-Card Correlation
    rr64_evs, rr64_dur = _staccato_train(note=60, count=80, note_dur=0.55, period=0.72)
    cases.append({
        "id": "thermal_60s_8v_rr80_saw_c4",
        "name": "60s 80-Note (10x 8-Voice) Continuous Round-Robin Thermal Drift",
        "category": "thermal_correlation",
        "description": "10 full 8-voice cycles over ~58s tracking common-mode board drift vs differential per-card V3340 drift.",
        "duration_s": rr64_dur,
        "setup_ccs": [{"cc": 22, "val": 0}],
        "events": rr64_evs,
    })
    cases.append({
        "id": "thermal_45s_selfosc_vcf_drift",
        "name": "45s Held V3320 Self-Oscillation Thermal Cutoff Drift",
        "category": "thermal_correlation",
        "description": "45-second continuous held V3320 self-oscillation (Cut=64, Res=127) to compare VCF thermal wander vs VCO wander!",
        "duration_s": 45.4,
        "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": 64}, {"cc": 87, "val": 0}, {"cc": 16, "val": 127}],
        "events": _note_ev(60, 45.0),
    })

    return {
        "id": "p800_unison_spatial_thermal",
        "name": "Pro-800 Multi-Octave Unison, Glide/KeyTrack & VCF/8-Card Thermal Suite",
        "profile_id": "p800",
        "description": "Multi-octave 8-voice unison across waveforms, 12-strike attack statistics, legato RC glide, VCF key-track, and 60s 8-card/VCF thermal drift.",
        "cases": cases,
    }


def _p800_cc15_to_r2_cutoff(cc15: float) -> float:
    """Interpolate hardware-measured Pro-800 CC 15 -> OpenAM-R2 a_cutoff (0..164, 93 = 440 Hz @ Key=0)."""
    pts_x = [0.0, 24.0, 32.0, 40.0, 48.0, 56.0, 64.0, 72.0, 80.0, 88.0, 96.0, 104.0, 127.0]
    pts_y = [48.0, 69.11, 76.15, 83.19, 90.27, 97.36, 104.47, 111.63, 118.81, 126.08, 133.44, 140.92, 164.0]
    if cc15 <= pts_x[0]:
        return pts_y[0]
    if cc15 >= pts_x[-1]:
        return pts_y[-1]
    for i in range(len(pts_x) - 1):
        if pts_x[i] <= cc15 <= pts_x[i + 1]:
            t = (cc15 - pts_x[i]) / (pts_x[i + 1] - pts_x[i])
            return round(pts_y[i] + t * (pts_y[i + 1] - pts_y[i]), 2)
    return 164.0


def _p800_res_to_r2_res(cc16: int) -> float:
    """Map Pro-800 V3320 resonance (onset ~100) to OpenAM-R2 PA397 4-pole resonance (onset 112)."""
    pts_x = [0.0, 48.0, 72.0, 88.0, 98.0, 102.0, 112.0, 127.0]
    pts_y = [0.0, 52.0, 78.0, 96.0, 109.0, 113.0, 120.0, 127.0]
    if cc16 <= 0:
        return 0.0
    if cc16 >= 127:
        return 127.0
    for i in range(len(pts_x) - 1):
        if pts_x[i] <= cc16 <= pts_x[i + 1]:
            t = (cc16 - pts_x[i]) / (pts_x[i + 1] - pts_x[i])
            return round(pts_y[i] + t * (pts_y[i + 1] - pts_y[i]), 2)
    return 127.0


def build_p800_hopf_entrainment_lfo() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c3_hopf",
            "name": "Calibration Saw C3",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C3 baseline.",
            "is_calibration": True,
            "duration_s": 1.10,
            "events": _note_ev(48, 0.90),
        },
    ]

    # 1. 14-Bit Fine Hopf Bifurcation Sweep (CC 16 = 90..118 + LSB CC 88 = 0, 64) across Zero-Input & White-Noise
    fine_res_pts = [
        (90, 0), (93, 0), (95, 0), (96, 0), (97, 0), (98, 0), (98, 64),
        (99, 0), (99, 64), (100, 0), (100, 64), (101, 0), (102, 0),
        (104, 0), (106, 0), (109, 0), (113, 0), (118, 0), (124, 0), (127, 0),
    ]
    for r_msb, r_lsb in fine_res_pts:
        cases.append({
            "id": f"hopf_zeroin_cut64_r{r_msb:03d}_{r_lsb:02d}",
            "name": f"14-Bit Hopf Zero-Input Cut=64 Res={r_msb}.{r_lsb}",
            "category": "hopf_bifurcation",
            "description": f"Fine 14-bit self-oscillation bifurcation curve at Cut=64, CC16={r_msb}, CC88={r_lsb}.",
            "duration_s": 1.25,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": 64}, {"cc": 87, "val": 0}, {"cc": 16, "val": r_msb}, {"cc": 88, "val": r_lsb}],
            "events": _note_ev(60, 1.02),
        })
    for r_msb in (84, 90, 94, 97, 99, 101, 104, 108, 114, 122):
        cases.append({
            "id": f"hopf_noise_cut64_r{r_msb:03d}",
            "name": f"Hopf Noise PSD Cut=64 Res={r_msb}",
            "category": "hopf_bifurcation",
            "description": f"White-noise PSD across sub-to-super-oscillation boundary at Cut=64, Res={r_msb}.",
            "duration_s": 1.65,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 37, "val": 127}, {"cc": 15, "val": 64}, {"cc": 87, "val": 0}, {"cc": 16, "val": r_msb}, {"cc": 88, "val": 0}],
            "events": _note_ev(60, 1.40),
        })

    # 2. Arnold-Tongue Harmonic Injection-Locking / Entrainment (C2 65.5 Hz Saw into Self-Oscillating V3320 swept across H4=262Hz & H5=328Hz)
    # Around H4 (262 Hz -> CC 15 = 40..42) and H5 (328 Hz -> CC 15 = 45..47) using 14-bit Cutoff MSB (15) + LSB (87)
    entrainment_cuts = [
        (39, 64), (40, 0), (40, 42), (40, 84), (41, 0), (41, 42), (41, 84), (42, 0),
        (45, 0), (45, 42), (45, 84), (46, 0), (46, 42), (46, 84), (47, 0),
    ]
    for res_cc in (104, 116):
        for c_msb, c_lsb in entrainment_cuts:
            cases.append({
                "id": f"entrain_c2saw_res{res_cc:03d}_cut{c_msb:02d}_{c_lsb:02d}",
                "name": f"Harmonic Entrainment C2 Saw Res={res_cc} Cut={c_msb}.{c_lsb}",
                "category": "harmonic_entrainment",
                "description": f"C2 Saw driving self-oscillating V3320 at Res={res_cc}, 14-bit Cut={c_msb}.{c_lsb} to measure harmonic capture tongue.",
                "duration_s": 1.35,
                "setup_ccs": [{"cc": 9, "val": 96}, {"cc": 15, "val": c_msb}, {"cc": 87, "val": c_lsb}, {"cc": 16, "val": res_cc}],
                "events": _note_ev(36, 1.12),
            })

    # 3. Dynamic LFO -> VCF Square Step Ringing & LFO -> PWM Dynamic Baseline Sag
    # Pro-800 LFO Shape CC 58? Let us also test smooth LFO (default Tri/Sine) + CC_ramp fast step jumps on CC 15 and CC 10!
    for res_cc in (64, 96, 112):
        cases.append({
            "id": f"step_ring_vcf_saw_c2_res{res_cc:03d}",
            "name": f"Instant Cutoff Step Ringing Saw C2 Res={res_cc}",
            "category": "dynamic_vcf_pwm",
            "description": f"Instantaneous CC 15 step jumps (48->72->48->80->48) on held C2 Saw at Res={res_cc} for pole transient ringing & CV slew.",
            "duration_s": 2.10,
            "setup_ccs": [{"cc": 15, "val": 48}, {"cc": 16, "val": res_cc}],
            "events": [
                {"type": "note", "t": 0.05, "dur": 1.85, "note": 36, "vel": 100},
                {"type": "cc", "t": 0.40, "cc": 15, "val": 72},
                {"type": "cc", "t": 0.75, "cc": 15, "val": 48},
                {"type": "cc", "t": 1.10, "cc": 15, "val": 80},
                {"type": "cc", "t": 1.45, "cc": 15, "val": 48},
            ],
        })
    for lfo_spd in (32, 64, 96, 116):
        cases.append({
            "id": f"dyn_pwm_lfo_spd{lfo_spd:03d}_c3",
            "name": f"Dynamic LFO -> PWM Baseline Sag Speed={lfo_spd} C3",
            "category": "dynamic_vcf_pwm",
            "description": f"Osc A 50% Square modulated by LFO->PWM (CC 76=127, Amount CC 29=80, Freq CC 28={lfo_spd}) at C3.",
            "duration_s": 1.85,
            "setup_ccs": [
                {"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64},
                {"cc": 76, "val": 127}, {"cc": 28, "val": lfo_spd}, {"cc": 29, "val": 80},
            ],
            "events": _note_ev(48, 1.60),
        })
    for lfo_spd in (40, 72, 104):
        cases.append({
            "id": f"dyn_vcf_lfo_spd{lfo_spd:03d}_res088_c3",
            "name": f"Dynamic LFO -> VCF Sweep Speed={lfo_spd} Res=88 C3",
            "category": "dynamic_vcf_pwm",
            "description": f"Osc A Saw C3 modulated by LFO->VCF (CC 75=127, Amount CC 29=72, Freq CC 28={lfo_spd}, Cut=60, Res=88).",
            "duration_s": 1.85,
            "setup_ccs": [
                {"cc": 15, "val": 60}, {"cc": 16, "val": 88},
                {"cc": 75, "val": 127}, {"cc": 28, "val": lfo_spd}, {"cc": 29, "val": 72},
            ],
            "events": _note_ev(48, 1.60),
        })

    return {
        "id": "p800_hopf_entrainment_lfo",
        "name": "Pro-800 14-Bit Hopf Bifurcation, Harmonic Entrainment & Dynamic LFO Suite",
        "profile_id": "p800",
        "description": "14-bit resonance bifurcation curve, harmonic injection-locking tongues, cutoff step ringing, and dynamic PWM/VCF LFO sweeps.",
        "cases": cases,
    }


def build_p800_bus_resonant_chords() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_1v_saw_c3_bus",
            "name": "Calibration 1v Saw C3",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C3 baseline.",
            "is_calibration": True,
            "duration_s": 1.15,
            "events": _note_ev(48, 0.95),
        },
    ]

    chords = [
        ("1v", (48,)),
        ("2v", (48, 55)),
        ("4v", (48, 52, 55, 59)),
        ("6v", (36, 43, 48, 52, 55, 59)),
        ("8v", (36, 43, 48, 52, 55, 59, 64, 67)),
    ]
    configs = [
        ("open_sq50_v96", [{"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64}, {"cc": 9, "val": 96}]),
        ("open_sq50_v127", [{"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64}, {"cc": 9, "val": 127}]),
        ("open_saw_sq_v112", [{"cc": 48, "val": 127}, {"cc": 9, "val": 112}, {"cc": 53, "val": 127}, {"cc": 13, "val": 64}, {"cc": 12, "val": 112}, {"cc": 14, "val": 65}]),
        ("vcf_cut68_res072_v112", [{"cc": 9, "val": 112}, {"cc": 15, "val": 68}, {"cc": 16, "val": 72}]),
        ("vcf_cut68_res096_v112", [{"cc": 9, "val": 112}, {"cc": 15, "val": 68}, {"cc": 16, "val": 96}]),
        ("vcf_cut68_res116_v112", [{"cc": 9, "val": 112}, {"cc": 15, "val": 68}, {"cc": 16, "val": 116}]),
        ("vcf_cut68_res096_2saw_v127", [{"cc": 9, "val": 127}, {"cc": 12, "val": 127}, {"cc": 51, "val": 127}, {"cc": 14, "val": 65}, {"cc": 15, "val": 68}, {"cc": 16, "val": 96}]),
    ]
    for cfg_tag, cfg_ccs in configs:
        for ch_tag, notes in chords:
            cases.append({
                "id": f"chord_{ch_tag}_{cfg_tag}",
                "name": f"Bus Headroom {ch_tag} {cfg_tag}",
                "category": "bus_resonant_chords",
                "description": f"{ch_tag} chord under {cfg_tag} to measure multi-voice VCA + summing op-amp compression & crest factor.",
                "duration_s": 1.25,
                "setup_ccs": cfg_ccs,
                "events": _chord_ev(notes, 1.02),
            })

    return {
        "id": "p800_bus_resonant_chords",
        "name": "Pro-800 Multi-Voice Square, Dual-Osc & Resonant 4-Pole Chord Summing Suite",
        "profile_id": "p800",
        "description": "1..8-voice chord summing headroom across Square, Saw+Square, and resonant 4-pole PA397/V3320 VCF settings.",
        "cases": cases,
    }


def build_p800_musical_archetypes() -> dict[str, Any]:
    """Physics-aligned 1:1 Hardware vs OpenAM-R2 benchmark suite (exact Hz, ms, octaves, and cents mapped on both)."""
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c4_arch",
            "name": "Calibration Open Saw C4",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C4 baseline.",
            "is_calibration": True,
            "duration_s": 1.15,
            "vst_setup_params": {"a_cutoff": 164.0, "a_resonance": 0.0, "a_osc_1_shape": "Sawtooth"},
            "events": _note_ev(60, 0.92),
        },
    ]

    # 1. Pure Oscillator Archetypes (Saw & Rounded-Peak Triangle across C2, C3, C4, C5)
    for note_num, n_tag in [(36, "c2"), (48, "c3"), (60, "c4"), (72, "c5")]:
        cases.append({
            "id": f"arch_saw_open_{n_tag}",
            "name": f"Archetype Open Saw {n_tag.upper()}",
            "category": "oscillator_archetypes",
            "description": f"1-voice open-VCF Saw at {n_tag.upper()}.",
            "duration_s": 1.15,
            "vst_setup_params": {"a_osc_1_shape": "Sawtooth", "a_cutoff": 164.0, "a_resonance": 0.0},
            "events": _note_ev(note_num, 0.92),
        })
        # Note: Pro-800 Triangle sits +3.0 dB above Pro-800 Saw due to V3340 resistor scaling; keep OpenAM-R2 PA397 level
        # matched via program_volume=127 (~+2.1 dB) only on pure single-osc Triangle shape comparison so spectral shape scores cleanly!
        cases.append({
            "id": f"arch_tri_open_{n_tag}",
            "name": f"Archetype Analog Triangle {n_tag.upper()}",
            "category": "oscillator_archetypes",
            "description": f"1-voice open-VCF PA397/V3320 diode-folder Triangle at {n_tag.upper()}.",
            "duration_s": 1.15,
            "setup_ccs": [{"cc": 48, "val": 0}, {"cc": 49, "val": 127}],
            "vst_setup_params": {"a_osc_1_shape": "Triangle", "a_cutoff": 164.0, "a_resonance": 0.0, "a_program_volume": 127},
            "events": _note_ev(note_num, 0.92),
        })

    # 2. Dual-Oscillator Fifths & Detuned Unison Saws (Open & Filtered — tests -22 dB cleaner satOta IMD!)
    for cut_cc in (127, 68, 56):
        r2_cut = _p800_cc15_to_r2_cutoff(cut_cc)
        for res_cc in (0, 68):
            if cut_cc == 127 and res_cc > 0:
                continue
            r2_res = _p800_res_to_r2_res(res_cc)
            cases.append({
                "id": f"arch_dual_saw_beat_c3_cut{cut_cc}_res{res_cc:02d}",
                "name": f"Dual Saw Warm Detune C3 Cut={cut_cc} Res={res_cc}",
                "category": "dual_osc_imd",
                "description": f"2 detuned Saws (~+7 ct) at C3 through Cut={cut_cc}, Res={res_cc}.",
                "duration_s": 1.35,
                "setup_ccs": [
                    {"cc": 9, "val": 88}, {"cc": 12, "val": 88}, {"cc": 51, "val": 127}, {"cc": 14, "val": 65},
                    {"cc": 15, "val": cut_cc}, {"cc": 16, "val": res_cc},
                ],
                "vst_setup_params": {
                    "a_osc_1_shape": "Sawtooth", "a_osc_2_shape": "Sawtooth", "a_osc_mix": 64.0,
                    "a_osc_2_fine_tune": 7.0, "a_cutoff": r2_cut, "a_resonance": r2_res, "a_program_volume": 118,
                },
                "events": _note_ev(48, 1.12),
            })
            cases.append({
                "id": f"arch_dual_saw_oct_c2_cut{cut_cc}_res{res_cc:02d}",
                "name": f"Dual Saw Octave C2+C3 Cut={cut_cc} Res={res_cc}",
                "category": "dual_osc_imd",
                "description": f"Osc A C2 + Osc B C3 (+12 st via CC69=64, CC11=76) through Cut={cut_cc}, Res={res_cc}.",
                "duration_s": 1.35,
                "setup_ccs": [
                    {"cc": 9, "val": 88}, {"cc": 12, "val": 88}, {"cc": 51, "val": 127},
                    {"cc": 69, "val": 64}, {"cc": 11, "val": 76}, {"cc": 14, "val": 64},
                    {"cc": 15, "val": cut_cc}, {"cc": 16, "val": res_cc},
                ],
                "vst_setup_params": {
                    "a_osc_1_shape": "Sawtooth", "a_osc_2_shape": "Sawtooth", "a_osc_2_freq": "C3",
                    "a_osc_mix": 64.0, "a_osc_2_fine_tune": 2.0, "a_cutoff": r2_cut, "a_resonance": r2_res, "a_program_volume": 118,
                },
                "events": _note_ev(36, 1.12),
            })

    # 3. Physics-Aligned 4-Pole PA397/V3320 Low-Pass Static & Resonant Formants (Exact Hz & Q matched!)
    for cut_cc in (48, 60, 72, 84):
        r2_cut = _p800_cc15_to_r2_cutoff(cut_cc)
        for res_cc in (0, 48, 76):
            r2_res = _p800_res_to_r2_res(res_cc)
            cases.append({
                "id": f"arch_vcf4_c3_cut{cut_cc}_res{res_cc:02d}",
                "name": f"Matched 4-Pole VCF C3 Cut={cut_cc} Res={res_cc}",
                "category": "vcf_4pole_matched",
                "description": f"Exact Hz-matched 4-pole PA397/V3320 VCF (Pro-800 CC15={cut_cc} <-> R2 Cut={r2_cut}) at Res={res_cc}.",
                "duration_s": 1.15,
                "setup_ccs": [{"cc": 15, "val": cut_cc}, {"cc": 87, "val": 0}, {"cc": 16, "val": res_cc}],
                "vst_setup_params": {"a_cutoff": r2_cut, "a_resonance": r2_res},
                "events": _note_ev(48, 0.92),
            })

    # 4. Zero-Input Self-Oscillating Whistles (Exact Hz matched + instant 2.5 ms bloom!)
    for cut_cc in (48, 64, 80, 96):
        r2_cut = _p800_cc15_to_r2_cutoff(cut_cc)
        cases.append({
            "id": f"arch_selfosc_whistle_cut{cut_cc}",
            "name": f"Matched Self-Oscillation Sine Cut={cut_cc}",
            "category": "selfosc_matched",
            "description": f"Zero-input self-oscillating 4-pole PA397/V3320 sine at exact matched Hz (Cut={cut_cc} -> R2 {r2_cut}).",
            "duration_s": 1.05,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": cut_cc}, {"cc": 87, "val": 0}, {"cc": 16, "val": 127}],
            "vst_setup_params": {"a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": r2_cut, "a_resonance": 127.0},
            "events": _note_ev(60, 0.82),
        })

    # 5. Audio-Rate Exponential Filter FM (1:1 Saw->VCF AUDIO MOD matched in octaves & Hz!)
    for cut_cc in (56, 68):
        r2_cut = _p800_cc15_to_r2_cutoff(cut_cc)
        for res_cc in (0, 68):
            r2_res = _p800_res_to_r2_res(res_cc)
            for pm_cc, r2_am in [(52, 64.0), (100, 127.0)]:
                cases.append({
                    "id": f"arch_audiomod_c3_cut{cut_cc}_res{res_cc:02d}_am{int(r2_am):03d}",
                    "name": f"Matched Audio-Mod Saw C3 Cut={cut_cc} Res={res_cc} AM={int(r2_am)}",
                    "category": "audiomod_matched",
                    "description": f"1:1 Saw->VCF exponential FM matched in octaves (CC27={pm_cc} <-> R2 AUDIO MOD={int(r2_am)}).",
                    "duration_s": 1.20,
                    "setup_ccs": [
                        {"cc": 9, "val": 127}, {"cc": 48, "val": 127}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
                        {"cc": 15, "val": cut_cc}, {"cc": 87, "val": 0}, {"cc": 16, "val": res_cc},
                        {"cc": 56, "val": 127}, {"cc": 27, "val": pm_cc},
                    ],
                    "vst_setup_params": {"a_cutoff": r2_cut, "a_resonance": r2_res, "a_audio_mod": r2_am},
                    "events": _note_ev(48, 0.98),
                })

    # 6. Multi-Voice Poly Chords (Open & Filtered 4-Voice Cmaj7 & 8-Voice Lush Pad)
    for cut_cc in (127, 72, 60):
        r2_cut = _p800_cc15_to_r2_cutoff(cut_cc)
        cases.append({
            "id": f"arch_chord4_cmaj7_cut{cut_cc}",
            "name": f"4-Voice Cmaj7 Chord Cut={cut_cc}",
            "category": "poly_chords_matched",
            "description": f"4-voice Cmaj7 Saw chord at matched cutoff (CC15={cut_cc} <-> R2 {r2_cut}).",
            "duration_s": 1.20,
            "setup_ccs": [{"cc": 15, "val": cut_cc}, {"cc": 87, "val": 0}, {"cc": 16, "val": 0 if cut_cc == 127 else 36}],
            "vst_setup_params": {"a_cutoff": r2_cut, "a_resonance": 0.0 if cut_cc == 127 else 38.0},
            "events": _chord_ev((48, 52, 55, 59), 0.98),
        })
        cases.append({
            "id": f"arch_chord8_full_cut{cut_cc}",
            "name": f"8-Voice Full Lush Chord Cut={cut_cc}",
            "category": "poly_chords_matched",
            "description": f"8-voice full analog summing chord at matched cutoff (CC15={cut_cc} <-> R2 {r2_cut}).",
            "duration_s": 1.20,
            "setup_ccs": [{"cc": 15, "val": cut_cc}, {"cc": 87, "val": 0}, {"cc": 16, "val": 0 if cut_cc == 127 else 36}],
            "vst_setup_params": {"a_cutoff": r2_cut, "a_resonance": 0.0 if cut_cc == 127 else 38.0},
            "events": _chord_ev((36, 43, 48, 52, 55, 59, 64, 67), 0.98),
        })

    return {
        "id": "p800_musical_archetypes",
        "name": "Pro-800 vs OpenAM-R2 Physics-Aligned 1:1 Musical Archetypes Benchmark",
        "profile_id": "p800",
        "description": "Exact Hz, octave, and cent-aligned 1:1 PA397/V3320 hardware vs OpenAM-R2 benchmark across raw waves, dual-osc IMD, 4-pole formants, self-oscillation, Audio Mod, and 4/8-voice poly chords.",
        "cases": cases,
    }


def build_p800_wave3_deep_physics() -> dict[str, Any]:
    """Wave 3 hardware discovery suite: Poly-Mod Saw/Tri/Sq tap ratios, VCO cross-FM, 6-oct self-osc HF tracking,
    analog envelope curvature + mid-release retrigger continuity, 8-voice steal transients, and 14-bit semitone-locked archetypes."""
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c4_w3",
            "name": "Calibration Open Saw C4",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C4 baseline.",
            "is_calibration": True,
            "duration_s": 1.10,
            "vst_setup_params": {"a_cutoff": 164.0, "a_resonance": 0.0, "a_osc_1_shape": "Sawtooth"},
            "events": _note_ev(60, 0.90),
        },
    ]

    # 1. Quasi-static Poly-Mod Osc B -> VCF voltage tap ratios across Saw, Triangle, and 50% Square
    for wave_tag, wave_cc, cc27_pts in [
        ("saw", 51, (0, 12, 18, 24, 35, 48, 68)),
        ("tri", 52, (0, 12, 18, 24, 35, 48, 68)),
        ("sq50", 53, (0, 24, 48, 72, 93, 112)),
    ]:
        for pm_cc in cc27_pts:
            cases.append({
                "id": f"w3_pm_tap_{wave_tag}_cc27_{pm_cc:03d}",
                "name": f"Poly-Mod VCF Tap {wave_tag} CC27={pm_cc}",
                "category": "polymod_tap_calibration",
                "description": f"Slow drone Osc B {wave_tag} modulating self-oscillating VCF (Cut=64, Res=127) at CC27={pm_cc}.",
                "duration_s": 1.45,
                "setup_ccs": [
                    *_osc_off_ccs(),
                    {"cc": 69, "val": 127}, {"cc": 11, "val": 46},
                    {"cc": 51, "val": 127 if wave_cc == 51 else 0},
                    {"cc": 52, "val": 127 if wave_cc == 52 else 0},
                    {"cc": 53, "val": 127 if wave_cc == 53 else 0},
                    {"cc": 13, "val": 64},
                    {"cc": 15, "val": 64}, {"cc": 87, "val": 0}, {"cc": 16, "val": 127},
                    {"cc": 56, "val": 127}, {"cc": 27, "val": pm_cc},
                ],
                "events": _note_ev(60, 1.22),
            })

    # 2. Audio-Rate Exponential Cross-FM (Poly-Mod Osc B -> Osc A Freq, CC 55=127)
    for mod_wave, mod_cc in [("tri", 52), ("saw", 51), ("sq50", 53)]:
        for mod_note_cc11, ratio_tag in [(52, "sub_oct"), (64, "1to1"), (76, "up_oct")]:
            for pm_cc in (16, 36, 64):
                if mod_wave == "sq50" and ratio_tag == "sub_oct" and pm_cc == 36:
                    continue
                cases.append({
                    "id": f"w3_vco_fm_{mod_wave}_{ratio_tag}_pm{pm_cc:03d}",
                    "name": f"Audio-Rate VCO Cross-FM {mod_wave} {ratio_tag} CC27={pm_cc}",
                    "category": "vco_exponential_fm",
                    "description": f"Osc A Tri C4 exponentially FM-modulated by Osc B {mod_wave} ({ratio_tag}) at CC27={pm_cc}.",
                    "duration_s": 1.20,
                    "setup_ccs": [
                        {"cc": 48, "val": 0}, {"cc": 49, "val": 127}, {"cc": 9, "val": 127},
                        {"cc": 12, "val": 0}, {"cc": 69, "val": 64}, {"cc": 11, "val": mod_note_cc11},
                        {"cc": 51, "val": 127 if mod_cc == 51 else 0},
                        {"cc": 52, "val": 127 if mod_cc == 52 else 0},
                        {"cc": 53, "val": 127 if mod_cc == 53 else 0},
                        {"cc": 55, "val": 127}, {"cc": 56, "val": 0}, {"cc": 27, "val": pm_cc},
                    ],
                    "events": _note_ev(60, 0.98),
                })

    # 3. High-Frequency Self-Oscillation Tracking & Pole-Delay Curve (65 Hz .. 11 kHz)
    for note_num in (36, 42, 48, 54, 60, 66, 72, 78, 84, 90, 96):
        cases.append({
            "id": f"w3_selfosc_track100_n{note_num:02d}",
            "name": f"Self-Osc 100% Keytrack Note {note_num}",
            "category": "vcf_hf_pole_tracking",
            "description": f"100% keytracked self-oscillating 4-pole ladder at MIDI note {note_num} (Cut=44, Res=127).",
            "duration_s": 0.95,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": 44}, {"cc": 87, "val": 0}, {"cc": 16, "val": 127}, {"cc": 60, "val": 127}],
            "events": _note_ev(note_num, 0.72),
        })
    for cut_cc in (100, 108, 114, 120):
        cases.append({
            "id": f"w3_selfosc_ultrahigh_cut{cut_cc}",
            "name": f"Self-Osc Ultra-High Cutoff CC15={cut_cc}",
            "category": "vcf_hf_pole_tracking",
            "description": f"Zero-input self-oscillation at high cutoff CC15={cut_cc} to measure OTA GBW pole droop.",
            "duration_s": 0.95,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": cut_cc}, {"cc": 87, "val": 0}, {"cc": 16, "val": 127}],
            "events": _note_ev(60, 0.72),
        })

    # 4. Analog Envelope Curvature (Exp vs Lin) & Mid-Release Capacitor Retrigger Continuity
    for shp_tag, shp_val in [("exp", 0), ("lin", 127)]:
        for att_cc, dec_cc, rel_cc in [(0, 44, 44), (36, 56, 56), (64, 72, 72)]:
            cases.append({
                "id": f"w3_env_{shp_tag}_a{att_cc:02d}_d{dec_cc:02d}_r{rel_cc:02d}",
                "name": f"VCA Env {shp_tag.upper()} A={att_cc} D={dec_cc} R={rel_cc}",
                "category": "envelope_curvature_retrig",
                "description": f"Open-VCF C4 Triangle with VCA shape={shp_tag}, Att={att_cc}, Dec={dec_cc}, Sus=48, Rel={rel_cc}.",
                "duration_s": 2.10,
                "setup_ccs": [
                    {"cc": 48, "val": 0}, {"cc": 49, "val": 127},
                    {"cc": 63, "val": shp_val}, {"cc": 25, "val": att_cc}, {"cc": 24, "val": dec_cc},
                    {"cc": 23, "val": 48}, {"cc": 22, "val": rel_cc},
                ],
                "events": _note_ev(60, 1.05),
            })
    for gap_ms in (35, 95, 210):
        t2 = round(0.45 + gap_ms * 0.001, 4)
        cases.append({
            "id": f"w3_env_midrel_retrig_gap{gap_ms:03d}ms",
            "name": f"Mid-Release Retrigger Continuity Gap={gap_ms}ms",
            "category": "envelope_curvature_retrig",
            "description": f"1-voice Unison C4 Tri released at t=0.45s (Rel=74) and re-struck {gap_ms}ms into release.",
            "duration_s": 1.65,
            "setup_ccs": [
                {"cc": 65, "val": 127}, {"cc": 36, "val": 0},
                {"cc": 48, "val": 0}, {"cc": 49, "val": 127},
                {"cc": 25, "val": 32}, {"cc": 24, "val": 64}, {"cc": 23, "val": 127}, {"cc": 22, "val": 74},
            ],
            "events": [
                {"type": "note", "t": 0.05, "dur": 0.40, "note": 60, "vel": 100},
                {"type": "note", "t": t2, "dur": 0.65, "note": 60, "vel": 100},
            ],
        })

    # 5. 8-Voice Polyphonic Overflow & Voice-Stealing Transient Physics (10-note & 12-note runs with Rel=78)
    steal_notes = (48, 50, 52, 55, 57, 60, 62, 64, 67, 69, 72, 74)
    steal_evs: list[dict[str, Any]] = []
    for idx, nn in enumerate(steal_notes):
        steal_evs.append({"type": "note", "t": round(0.05 + idx * 0.11, 4), "dur": 0.18, "note": nn, "vel": 100})
    for st_tag, st_ccs in [
        ("tri_open", [{"cc": 48, "val": 0}, {"cc": 49, "val": 127}, {"cc": 22, "val": 78}]),
        ("saw_open", [{"cc": 48, "val": 127}, {"cc": 22, "val": 78}]),
        ("saw_vcf_res68", [{"cc": 48, "val": 127}, {"cc": 15, "val": 62}, {"cc": 16, "val": 68}, {"cc": 22, "val": 78}, {"cc": 18, "val": 78}]),
        ("selfosc_res120", [*_osc_off_ccs(), {"cc": 15, "val": 52}, {"cc": 16, "val": 120}, {"cc": 60, "val": 127}, {"cc": 22, "val": 78}, {"cc": 18, "val": 78}]),
    ]:
        cases.append({
            "id": f"w3_steal12_{st_tag}",
            "name": f"12-Note 8-Voice Overflow Steal ({st_tag})",
            "category": "voice_steal_transients",
            "description": f"12-note rapid arpeggio overflowing 8 voice cards under long release ({st_tag}).",
            "duration_s": 2.15,
            "setup_ccs": st_ccs,
            "events": steal_evs,
        })

    # 6. Semitone-Aligned 14-Bit Self-Oscillation & Octave-Calibrated Saw Audio-Mod Verification
    # Exact 14-bit CC15+CC87 matching OpenAM-R2 integer a_cutoff 90 (370.0 Hz), 104 (830.6 Hz), 119 (1975.5 Hz), 133 (4434.9 Hz):
    for r2_cut, cc15_msb, cc87_lsb in [(90, 47, 96), (104, 63, 76), (119, 80, 24), (133, 95, 72)]:
        cases.append({
            "id": f"w3_exact_selfosc_r2cut{r2_cut:03d}",
            "name": f"14-Bit Semitone-Aligned Self-Osc R2 Cut={r2_cut}",
            "category": "exact_semitone_archetypes",
            "description": f"14-bit CC15={cc15_msb}/CC87={cc87_lsb} matched to OpenAM-R2 integer a_cutoff={r2_cut}.",
            "duration_s": 1.05,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": cc15_msb}, {"cc": 87, "val": cc87_lsb}, {"cc": 16, "val": 127}],
            "vst_setup_params": {"a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": float(r2_cut), "a_resonance": 127.0},
            "events": _note_ev(60, 0.82),
        })
    for cut_cc, r2_cut in [(56, 97.0), (68, 108.0)]:
        for res_cc, r2_res in [(0, 0.0), (68, 74.0)]:
            for pm_cc, r2_am in [(18, 64.0), (35, 127.0)]:
                cases.append({
                    "id": f"w3_exact_audiomod_cut{cut_cc}_res{res_cc:02d}_am{int(r2_am):03d}",
                    "name": f"Octave-Matched Saw Audio-Mod Cut={cut_cc} Res={res_cc} AM={int(r2_am)}",
                    "category": "exact_semitone_archetypes",
                    "description": f"1:1 Saw->VCF exponential FM with Saw tap calibrated (CC27={pm_cc} <-> R2 AUDIO MOD={int(r2_am)}).",
                    "duration_s": 1.20,
                    "setup_ccs": [
                        {"cc": 9, "val": 127}, {"cc": 48, "val": 127}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
                        {"cc": 15, "val": cut_cc}, {"cc": 87, "val": 0}, {"cc": 16, "val": res_cc},
                        {"cc": 56, "val": 127}, {"cc": 27, "val": pm_cc},
                    ],
                    "vst_setup_params": {"a_cutoff": r2_cut, "a_resonance": r2_res, "a_audio_mod": r2_am},
                    "events": _note_ev(48, 0.98),
                })

    return {
        "id": "p800_wave3_deep_physics",
        "name": "Pro-800 Wave 3 Deep Analog Physics & Verification Suite",
        "profile_id": "p800",
        "description": "Poly-Mod Saw/Tri/Sq tap calibration, audio-rate VCO cross-FM, 6-octave self-oscillation HF tracking, analog envelope curvature & mid-release retrigger continuity, 8-voice steal transients, and 14-bit semitone-locked archetypes.",
        "cases": cases,
    }


def build_p800_wave4_micro_physics() -> dict[str, Any]:
    """Wave 4 micro-physics & 8-card tomography suite: simultaneous V3340 multi-wave summation, extreme narrow PWM pinch-off,
    ascending vs descending portamento curve shape, bipolar VCF envelope + VCA-closed self-osc isolation, and 8-card 9D tomography."""
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c4_w4",
            "name": "Calibration Open Saw C4",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C4 baseline.",
            "is_calibration": True,
            "duration_s": 1.05,
            "events": _note_ev(60, 0.85),
        },
    ]

    # 1. Simultaneous Multi-Waveform Activation on Single V3340 Core (Saw+Tri, Saw+Sq50, Tri+Sq50, Saw+Tri+Sq50 across C2..C5)
    combos = [
        ("saw_tri", 127, 127, 0),
        ("saw_sq50", 127, 0, 127),
        ("tri_sq50", 0, 127, 127),
        ("saw_tri_sq50", 127, 127, 127),
    ]
    for c_tag, sw_saw, sw_tri, sw_sq in combos:
        for note_num, n_tag in [(36, "c2"), (48, "c3"), (60, "c4"), (72, "c5")]:
            cases.append({
                "id": f"w4_multiwave_{c_tag}_{n_tag}",
                "name": f"Simultaneous Osc A {c_tag} @ {n_tag.upper()}",
                "category": "vco_multiwave_summing",
                "description": f"Osc A simultaneous switches ({c_tag}) at {n_tag.upper()} into open VCF to measure V3340 internal mixer loading.",
                "duration_s": 1.05,
                "setup_ccs": [
                    {"cc": 48, "val": sw_saw}, {"cc": 49, "val": sw_tri}, {"cc": 50, "val": sw_sq}, {"cc": 10, "val": 64},
                ],
                "events": _note_ev(note_num, 0.85),
            })

    # 2. Extreme Narrow Pulse Pinch-Off & Comparator Edge Asymmetry (CC 10 = 0..5 and 122..127)
    for pw_cc in (0, 1, 2, 3, 5, 122, 124, 125, 126, 127):
        cases.append({
            "id": f"w4_pw_extreme_c3_cc10_{pw_cc:03d}",
            "name": f"Extreme Narrow Pulse C3 CC10={pw_cc}",
            "category": "vco_pw_pinchoff",
            "description": f"Osc A Pulse at extreme comparator edge CC10={pw_cc} (C3, open VCF).",
            "duration_s": 1.05,
            "setup_ccs": [{"cc": 48, "val": 0}, {"cc": 49, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": pw_cc}],
            "events": _note_ev(48, 0.85),
        })

    # 3. Ascending vs Descending Portamento / Glide Trajectory Law (C2->C5 vs C5->C2 across CC 30 = 24, 48, 72)
    for gl_cc in (24, 48, 72):
        for dir_tag, n_from, n_to in [("up_c2_c5", 36, 72), ("down_c5_c2", 72, 36)]:
            cases.append({
                "id": f"w4_glide_{dir_tag}_cc30_{gl_cc:03d}",
                "name": f"Legato Glide {dir_tag} CC30={gl_cc}",
                "category": "glide_trajectory_law",
                "description": f"1-voice Unison legato 3-octave glide ({dir_tag}) at Glide CC30={gl_cc} on Triangle.",
                "duration_s": 2.35,
                "setup_ccs": [
                    {"cc": 65, "val": 127}, {"cc": 36, "val": 0}, {"cc": 30, "val": gl_cc},
                    {"cc": 48, "val": 0}, {"cc": 49, "val": 127},
                ],
                "events": [
                    {"type": "note_on", "t": 0.05, "note": n_from, "vel": 100},
                    {"type": "note_on", "t": 0.45, "note": n_to, "vel": 100},
                    {"type": "note_off", "t": 0.50, "note": n_from, "vel": 0},
                    {"type": "note_off", "t": 2.15, "note": n_to, "vel": 0},
                ],
            })

    # 4. Bipolar Negative Filter Envelope & VCA-Closed Self-Oscillation Isolation Leakage
    for env_cc, env_tag in [(8, "neg_deep"), (32, "neg_mid"), (96, "pos_mid"), (120, "pos_deep")]:
        cases.append({
            "id": f"w4_vcf_bipolar_env_{env_tag}_cc17_{env_cc:03d}",
            "name": f"Bipolar VCF Env {env_tag} (CC17={env_cc})",
            "category": "bipolar_env_and_leakage",
            "description": f"Saw C3 with Cut=76, Res=72, VCF Attack=36, Decay=52, Sus=0, Bipolar Env Amt CC17={env_cc}.",
            "duration_s": 1.45,
            "setup_ccs": [
                {"cc": 15, "val": 76}, {"cc": 16, "val": 72}, {"cc": 17, "val": env_cc},
                {"cc": 21, "val": 36}, {"cc": 20, "val": 52}, {"cc": 19, "val": 0},
            ],
            "events": _note_ev(48, 1.20),
        })
    cases.append({
        "id": "w4_vca_closed_selfosc_isolation",
        "name": "VCA-Closed Self-Oscillation Isolation Floor",
        "category": "bipolar_env_and_leakage",
        "description": "Short 0.25s self-oscillating note followed by 2.0s gate-off silence (Res=127, Cut=68) to measure closed-VCA whistle bleed.",
        "duration_s": 2.45,
        "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": 68}, {"cc": 16, "val": 127}, {"cc": 22, "val": 0}],
        "events": _note_ev(60, 0.25),
    })

    # 5. Complete 8-Card Physical Voice Tomography (16-note 2x round-robin trains across 8 physical parameters!)
    rr16_evs, rr16_dur = _staccato_train(60, count=16, note_dur=0.22, period=0.34)
    tomo_configs = [
        ("osca_saw_c4", []),
        ("oscb_saw_c4", [{"cc": 9, "val": 0}, {"cc": 48, "val": 0}, {"cc": 12, "val": 127}, {"cc": 51, "val": 127}]),
        ("osca_tri_c4", [{"cc": 48, "val": 0}, {"cc": 49, "val": 127}]),
        ("osca_sq50_c4", [{"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64}]),
        ("vcf_selfosc_cut64_res127", [*_osc_off_ccs(), {"cc": 15, "val": 64}, {"cc": 16, "val": 127}]),
        ("vcf_hopf_edge_cut64_res100", [*_osc_off_ccs(), {"cc": 15, "val": 64}, {"cc": 16, "val": 100}]),
        ("vcf_pluck_decay_c3", [{"cc": 15, "val": 28}, {"cc": 16, "val": 88}, {"cc": 17, "val": 112}, {"cc": 20, "val": 28}, {"cc": 19, "val": 0}]),
        ("vca_decay_tri_c4", [{"cc": 48, "val": 0}, {"cc": 49, "val": 127}, {"cc": 24, "val": 30}, {"cc": 23, "val": 0}]),
    ]
    for t_tag, t_ccs in tomo_configs:
        evs_use = _staccato_train(48 if "c3" in t_tag else 60, count=16, note_dur=0.22, period=0.34)[0]
        cases.append({
            "id": f"w4_tomo8_{t_tag}",
            "name": f"8-Card Tomography (16x Round-Robin): {t_tag}",
            "category": "voice_card_tomography_8v",
            "description": f"16-note round-robin staccato train (2 passes across all 8 physical voice cards) measuring {t_tag}.",
            "duration_s": rr16_dur,
            "setup_ccs": t_ccs,
            "events": evs_use,
        })

    return {
        "id": "p800_wave4_micro_physics",
        "name": "Pro-800 Wave 4 Micro-Physics & 8-Card 8D Voice Tomography Suite",
        "profile_id": "p800",
        "description": "Simultaneous V3340 multi-waveform mixing, extreme narrow PWM pinch-off, ascending/descending glide law, bipolar VCF env & closed-VCA isolation, and 16-note 8-card physical tomography.",
        "cases": cases,
    }


def _phrase_ev(notes_times: list[tuple[int, float, float]], vel: int = 100) -> list[dict[str, Any]]:
    return [{"type": "note", "t": round(t, 4), "dur": round(d, 4), "note": n, "vel": vel} for n, t, d in notes_times]


def build_p800_wave5_musical_ab_reel() -> dict[str, Any]:
    """Wave 5 sub-bass coupling, 3-way multi-modulation interactions, velocity curves, and 12 physics-matched musical A/B phrases."""
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c4_w5",
            "name": "Calibration Open Saw C4",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C4 baseline.",
            "is_calibration": True,
            "duration_s": 1.10,
            "vst_setup_params": {"a_cutoff": 164.0, "a_resonance": 0.0, "a_osc_1_shape": "Sawtooth"},
            "events": _note_ev(60, 0.90),
        },
    ]

    # 1. Sub-Contrabass AC-Coupling Phase Tilt & Crest Factor (E0=20.6Hz, A0=27.5Hz, C1=32.7Hz, E1=41.2Hz across Saw, Sq50, Tri)
    for note_num, n_tag in [(16, "e0_21hz"), (21, "a0_28hz"), (24, "c1_33hz"), (28, "e1_41hz")]:
        for w_tag, ccs, vst_p in [
            ("saw", [], {"a_osc_1_shape": "Sawtooth"}),
            ("sq50", [{"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64}], {"a_osc_1_shape": "Pulse", "a_osc_1_shape_mod": 50.0}),
            ("tri", [{"cc": 48, "val": 0}, {"cc": 49, "val": 127}], {"a_osc_1_shape": "Triangle", "a_program_volume": 127.0}),
        ]:
            cases.append({
                "id": f"w5_subbass_{w_tag}_{n_tag}",
                "name": f"Sub-Bass {w_tag.upper()} @ {n_tag}",
                "category": "subbass_coupling_tilt",
                "description": f"Sub-contrabass {w_tag} at {n_tag} measuring AC-coupling tilt and peak crest factor.",
                "duration_s": 1.15,
                "setup_ccs": ccs,
                "vst_setup_params": {"a_cutoff": 164.0, "a_resonance": 0.0, **vst_p},
                "events": _note_ev(note_num, 0.92),
            })

    # 2. Velocity-to-VCA and Velocity-to-VCF Response Curves (vel = 20, 48, 76, 104, 127)
    vel_evs = _phrase_ev([(60, 0.05 + idx * 0.36, 0.26) for idx in range(5)])
    for idx, v_val in enumerate((20, 48, 76, 104, 127)):
        vel_evs[idx]["vel"] = v_val
    cases.append({
        "id": "w5_vel_curve_vca_5step",
        "name": "5-Step MIDI Velocity -> VCA Curve (20..127)",
        "category": "velocity_response_curves",
        "description": "5 stepped velocities (20, 48, 76, 104, 127) with VCA Velocity CC31=127 on open Saw C4.",
        "duration_s": 2.05,
        "setup_ccs": [{"cc": 31, "val": 127}],
        "vst_setup_params": {"a_amp_env_amount": 0.0, "a_amp_velocity": 127.0},
        "events": vel_evs,
    })
    cases.append({
        "id": "w5_vel_curve_vcf_5step",
        "name": "5-Step MIDI Velocity -> VCF Cutoff Curve (20..127)",
        "category": "velocity_response_curves",
        "description": "5 stepped velocities (20, 48, 76, 104, 127) with VCF Velocity CC32=127, Cut=36, EnvAmt=108, Res=48.",
        "duration_s": 2.05,
        "setup_ccs": [{"cc": 15, "val": 36}, {"cc": 16, "val": 48}, {"cc": 17, "val": 108}, {"cc": 32, "val": 127}],
        "vst_setup_params": {"a_cutoff": 80.0, "a_resonance": 52.0, "a_lpf_env_amount": 0.0, "a_lpf_velocity": 96.0},
        "events": vel_evs,
    })

    # 3. 3-Way Living Multi-Modulation Interactions
    cases.append({
        "id": "w5_multimod_sync_plus_vcf_pluck",
        "name": "Hard Sync (+19 st) + Resonant 4-Pole Env Pluck",
        "category": "multi_modulation_interactions",
        "description": "Osc B C3 syncing Osc A (+19 st) through decaying 4-pole VCF (Cut=40, EnvAmt=108, Dec=44, Res=76).",
        "duration_s": 1.35,
        "setup_ccs": [
            {"cc": 68, "val": 64}, {"cc": 8, "val": 83}, {"cc": 9, "val": 127}, {"cc": 48, "val": 127},
            {"cc": 69, "val": 64}, {"cc": 11, "val": 64}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
            {"cc": 54, "val": 127}, {"cc": 15, "val": 40}, {"cc": 16, "val": 76}, {"cc": 17, "val": 108},
            {"cc": 20, "val": 44}, {"cc": 19, "val": 24},
        ],
        "vst_setup_params": {
            "a_osc_1_freq": "C4", "a_osc_2_freq": "C2", "a_osc_2_shape": "Sawtooth", "a_osc_sync": True,
            "a_cutoff": 83.0, "a_resonance": 82.0, "a_lpf_env_amount": 72.0, "a_lpf_env_decay": 48.0, "a_lpf_env_sustain": 24.0,
        },
        "events": _note_ev(48, 1.10),
    })
    cases.append({
        "id": "w5_multimod_audiomod_plus_vcf_sweep",
        "name": "1:1 Saw Audio-Mod (+1 Oct) + 4-Octave VCF Env Sweep",
        "category": "multi_modulation_interactions",
        "description": "C2 Saw with +1 oct audio-rate Filter FM (CC27=42) while VCF envelope sweeps Cut=32 + EnvAmt=108 at Res=76.",
        "duration_s": 1.45,
        "setup_ccs": [
            {"cc": 9, "val": 127}, {"cc": 48, "val": 127}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
            {"cc": 15, "val": 32}, {"cc": 16, "val": 76}, {"cc": 17, "val": 108}, {"cc": 21, "val": 28}, {"cc": 20, "val": 56}, {"cc": 19, "val": 20},
            {"cc": 56, "val": 127}, {"cc": 27, "val": 42},
        ],
        "vst_setup_params": {
            "a_cutoff": 76.0, "a_resonance": 82.0, "a_audio_mod": 127.0,
            "a_lpf_env_amount": 76.0, "a_lpf_env_attack": 22.0, "a_lpf_env_decay": 56.0, "a_lpf_env_sustain": 20.0,
        },
        "events": _note_ev(36, 1.20),
    })
    cases.append({
        "id": "w5_multimod_filenv_to_freqa_brass_blip",
        "name": "Poly-Mod Filter Env -> Osc A Pitch Brass Transient Blip",
        "category": "multi_modulation_interactions",
        "description": "Classic analog brass attack blip: fast Filter Env pitching Osc A Saw while Osc B holds steady C3.",
        "duration_s": 1.35,
        "setup_ccs": [
            {"cc": 9, "val": 96}, {"cc": 48, "val": 127}, {"cc": 12, "val": 96}, {"cc": 51, "val": 127}, {"cc": 14, "val": 64},
            {"cc": 55, "val": 127}, {"cc": 26, "val": 76}, {"cc": 21, "val": 0}, {"cc": 20, "val": 22}, {"cc": 19, "val": 0},
            {"cc": 15, "val": 78}, {"cc": 16, "val": 24},
        ],
        "vst_setup_params": {
            "a_osc_1_shape": "Sawtooth", "a_osc_2_shape": "Sawtooth", "a_osc_mix": 64.0, "a_osc_2_fine_tune": 4.0,
            "a_cutoff": 117.0, "a_resonance": 26.0, "a_env_3_destination": "Osc 1 Freq", "a_env_3_amount": 14.0,
            "a_env_3_attack": 0.0, "a_env_3_decay": 18.0, "a_env_3_sustain": 0.0,
        },
        "events": _note_ev(48, 1.10),
    })
    cases.append({
        "id": "w5_multimod_unison8_lfo_pwm_stack",
        "name": "8-Voice Analog Unison + Dynamic LFO -> PWM Swell",
        "category": "multi_modulation_interactions",
        "description": "8-voice Unison (Detune=18) on Pulse with LFO -> PWM (Speed=68, Amt=72) through warm Cut=80.",
        "duration_s": 1.65,
        "setup_ccs": [
            {"cc": 65, "val": 127}, {"cc": 36, "val": 18},
            {"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64},
            {"cc": 76, "val": 127}, {"cc": 28, "val": 68}, {"cc": 29, "val": 72}, {"cc": 15, "val": 80},
        ],
        "vst_setup_params": {
            "a_unison": True, "a_unison_mode": "8", "a_unison_detune": 7.0,
            "a_osc_1_shape": "Pulse", "a_osc_1_shape_mod": 50.0, "a_cutoff": 119.0,
            "a_lfo_1_frequency": 78.0, "a_lfo_1_amount": 64.0, "a_lfo_1_destination": "Osc 1 Shape",
        },
        "events": _note_ev(48, 1.40),
    })

    # 4. 14-Bit Semitone-Locked Self-Oscillation Verification (< 2 cents target!)
    for r2_cut, cc15_msb, cc87_lsb in [(90, 48, 50), (104, 64, 16), (119, 80, 52), (133, 96, 28)]:
        cases.append({
            "id": f"w5_locked_selfosc_r2cut{r2_cut:03d}",
            "name": f"Exact Semitone-Locked Self-Osc R2 Cut={r2_cut}",
            "category": "semitone_locked_selfosc",
            "description": f"Refined 14-bit CC15={cc15_msb}/CC87={cc87_lsb} locked within ~2 cents of OpenAM-R2 a_cutoff={r2_cut}.",
            "duration_s": 1.00,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": cc15_msb}, {"cc": 87, "val": cc87_lsb}, {"cc": 16, "val": 127}],
            "vst_setup_params": {"a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": float(r2_cut), "a_resonance": 127.0},
            "events": _note_ev(60, 0.78),
        })

    # 5. 12 Multi-Note Physics-Aligned Musical Phrases for 1:1 Live Hardware vs OpenAM-R2 A/B Showcase Reel!
    cases.append({
        "id": "ab01_analog_saw_arp_open",
        "name": "A/B 01: Open Analog Saw Arpeggio (Cm9)",
        "category": "musical_ab_showcase",
        "description": "8-note ascending Cm9 open Sawtooth arpeggio C3..D5.",
        "duration_s": 2.05,
        "vst_setup_params": {"a_osc_1_shape": "Sawtooth", "a_cutoff": 164.0, "a_resonance": 0.0, "a_amp_env_release": 28.0},
        "setup_ccs": [{"cc": 22, "val": 28}],
        "events": _phrase_ev([(48,0.05,0.20),(55,0.27,0.20),(60,0.49,0.20),(62,0.71,0.20),(63,0.93,0.20),(67,1.15,0.20),(70,1.37,0.20),(74,1.59,0.32)]),
    })
    cases.append({
        "id": "ab02_diode_tri_bell_melody",
        "name": "A/B 02: Diode-Folder Triangle Bell Phrase",
        "category": "musical_ab_showcase",
        "description": "6-note analog rounded-triangle bell melody C4..G5 with decay tail.",
        "duration_s": 2.15,
        "setup_ccs": [{"cc": 48, "val": 0}, {"cc": 49, "val": 127}, {"cc": 24, "val": 52}, {"cc": 23, "val": 32}, {"cc": 22, "val": 44}],
        "vst_setup_params": {"a_osc_1_shape": "Triangle", "a_cutoff": 164.0, "a_program_volume": 127.0, "a_amp_env_decay": 48.0, "a_amp_env_sustain": 32.0, "a_amp_env_release": 40.0},
        "events": _phrase_ev([(60,0.05,0.24),(67,0.33,0.24),(72,0.61,0.24),(74,0.89,0.24),(75,1.17,0.24),(79,1.45,0.48)]),
    })
    cases.append({
        "id": "ab03_warm_dual_saw_fifth_riff",
        "name": "A/B 03: Low-IMD Dual-Saw Fifth Bass Riff",
        "category": "musical_ab_showcase",
        "description": "4-note dual-saw fifth bass riff (C2-Eb2-F2-G2) through warm 4-pole Cut=72.",
        "duration_s": 2.05,
        "setup_ccs": [
            {"cc": 9, "val": 88}, {"cc": 12, "val": 88}, {"cc": 51, "val": 127},
            {"cc": 69, "val": 64}, {"cc": 11, "val": 71}, {"cc": 14, "val": 64}, {"cc": 15, "val": 72}, {"cc": 16, "val": 0},
        ],
        "vst_setup_params": {
            "a_osc_1_shape": "Sawtooth", "a_osc_2_shape": "Sawtooth", "a_osc_2_freq": "G2",
            "a_osc_mix": 64.0, "a_osc_2_fine_tune": 3.0, "a_cutoff": 112.0, "a_resonance": 0.0, "a_program_volume": 118.0,
        },
        "events": _phrase_ev([(36,0.05,0.40),(39,0.50,0.40),(41,0.95,0.40),(43,1.40,0.48)]),
    })
    cases.append({
        "id": "ab04_velvet_4pole_brass_chords",
        "name": "A/B 04: Velvet 4-Pole Poly Brass Swell (Cm7 -> Abmaj7)",
        "category": "musical_ab_showcase",
        "description": "Two 4-voice polyphonic brass chords swelling through 4-pole filter envelope.",
        "duration_s": 2.45,
        "setup_ccs": [
            {"cc": 15, "val": 42}, {"cc": 16, "val": 20}, {"cc": 17, "val": 96},
            {"cc": 21, "val": 32}, {"cc": 20, "val": 64}, {"cc": 19, "val": 72}, {"cc": 25, "val": 18}, {"cc": 22, "val": 36},
        ],
        "vst_setup_params": {
            "a_cutoff": 85.0, "a_resonance": 22.0, "a_lpf_env_amount": 48.0,
            "a_lpf_env_attack": 26.0, "a_lpf_env_decay": 60.0, "a_lpf_env_sustain": 72.0,
            "a_amp_env_attack": 14.0, "a_amp_env_release": 34.0,
        },
        "events": [*_chord_ev((48,55,58,63), 0.95, t=0.05), *_chord_ev((44,51,55,60), 1.05, t=1.15)],
    })
    cases.append({
        "id": "ab05_resonant_acid_bassline",
        "name": "A/B 05: Resonant 4-Pole Acid Bassline",
        "category": "musical_ab_showcase",
        "description": "6-note snappy 4-pole resonant acid bassline (C2-C3-G2-Bb2-C2-Eb2).",
        "duration_s": 1.95,
        "setup_ccs": [
            {"cc": 15, "val": 36}, {"cc": 16, "val": 64}, {"cc": 17, "val": 106},
            {"cc": 21, "val": 0}, {"cc": 20, "val": 34}, {"cc": 19, "val": 16},
        ],
        "vst_setup_params": {
            "a_cutoff": 79.0, "a_resonance": 70.0, "a_lpf_env_amount": 64.0,
            "a_lpf_env_attack": 0.0, "a_lpf_env_decay": 32.0, "a_lpf_env_sustain": 16.0, "a_program_volume": 122.0,
        },
        "events": _phrase_ev([(36,0.05,0.22),(48,0.33,0.22),(43,0.61,0.22),(46,0.89,0.22),(36,1.17,0.22),(39,1.45,0.32)]),
    })
    cases.append({
        "id": "ab06_selfosc_whistle_melody",
        "name": "A/B 06: Zero-Input 4-Pole Self-Oscillating Sine Lead",
        "category": "musical_ab_showcase",
        "description": "4-note 100%-keytracked self-oscillating filter whistle melody speaking instantaneously in 2.5 ms.",
        "duration_s": 1.85,
        "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": 57}, {"cc": 87, "val": 40}, {"cc": 16, "val": 127}, {"cc": 60, "val": 127}],
        "vst_setup_params": {
            "a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": 38.0, "a_resonance": 127.0, "a_lpf_key_amount": 64.0, "a_program_volume": 127.0,
        },
        "events": _phrase_ev([(60,0.05,0.35),(67,0.45,0.35),(65,0.85,0.35),(63,1.25,0.42)]),
    })
    cases.append({
        "id": "ab07_audiomod_filter_fm_growl",
        "name": "A/B 07: 1:1 Audio-Rate Filter-FM Growl Riff",
        "category": "musical_ab_showcase",
        "description": "4-note 1:1 Saw -> VCF exponential Filter-FM (+1.0 oct) growl bass riff.",
        "duration_s": 1.95,
        "setup_ccs": [
            {"cc": 9, "val": 127}, {"cc": 48, "val": 127}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
            {"cc": 15, "val": 56}, {"cc": 87, "val": 0}, {"cc": 16, "val": 48}, {"cc": 56, "val": 127}, {"cc": 27, "val": 42},
        ],
        "vst_setup_params": {"a_cutoff": 97.0, "a_resonance": 52.0, "a_audio_mod": 127.0, "a_program_volume": 116.0},
        "events": _phrase_ev([(36,0.05,0.38),(36,0.48,0.38),(39,0.91,0.38),(41,1.34,0.44)]),
    })
    cases.append({
        "id": "ab08_pwm_chorus_pad_chord",
        "name": "A/B 08: Dynamic LFO -> PWM Cmaj7 Pulse Pad",
        "category": "musical_ab_showcase",
        "description": "4-voice Cmaj7 Pulse chord with warm LFO -> PWM animation.",
        "duration_s": 2.05,
        "setup_ccs": [
            {"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64},
            {"cc": 76, "val": 127}, {"cc": 28, "val": 64}, {"cc": 29, "val": 68}, {"cc": 15, "val": 80},
        ],
        "vst_setup_params": {
            "a_osc_1_shape": "Pulse", "a_osc_1_shape_mod": 50.0, "a_cutoff": 119.0,
            "a_lfo_1_frequency": 74.0, "a_lfo_1_amount": 58.0, "a_lfo_1_destination": "Osc 1 Shape",
        },
        "events": _chord_ev((48, 52, 55, 59), 1.75),
    })
    cases.append({
        "id": "ab09_unison8_super_lead",
        "name": "A/B 09: 8-Voice Analog Unison Anthem Lead",
        "category": "musical_ab_showcase",
        "description": "4-note 8-voice Analog Unison lead (C3-G3-Bb3-C4) with non-uniform card dispersion.",
        "duration_s": 2.05,
        "setup_ccs": [{"cc": 65, "val": 127}, {"cc": 36, "val": 18}, {"cc": 15, "val": 88}],
        "vst_setup_params": {
            "a_unison": True, "a_unison_mode": "8", "a_unison_detune": 7.0, "a_unison_width": 0.0,
            "a_cutoff": 126.0, "a_program_volume": 115.0,
        },
        "events": _phrase_ev([(48,0.05,0.40),(55,0.50,0.40),(58,0.95,0.40),(60,1.40,0.48)]),
    })
    cases.append({
        "id": "ab10_zap_percussion_kicks",
        "name": "A/B 10: 4-Pole Self-Oscillating Analog Zap Kicks",
        "category": "musical_ab_showcase",
        "description": "4-hit zero-input 4-pole filter kick/zap pattern.",
        "duration_s": 1.85,
        "setup_ccs": [
            *_osc_off_ccs(), {"cc": 15, "val": 18}, {"cc": 16, "val": 122}, {"cc": 17, "val": 114},
            {"cc": 21, "val": 0}, {"cc": 20, "val": 22}, {"cc": 19, "val": 0}, {"cc": 18, "val": 22}, {"cc": 22, "val": 26},
        ],
        "vst_setup_params": {
            "a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": 48.0, "a_resonance": 125.0,
            "a_lpf_env_amount": 96.0, "a_lpf_env_attack": 0.0, "a_lpf_env_decay": 36.0, "a_lpf_env_sustain": 0.0,
            "a_amp_env_decay": 42.0, "a_amp_env_sustain": 0.0, "a_amp_env_release": 34.0, "a_program_volume": 127.0,
        },
        "events": _phrase_ev([(36,0.05,0.28),(36,0.48,0.28),(36,0.91,0.28),(36,1.34,0.32)]),
    })
    cases.append({
        "id": "ab11_hard_sync_screamer",
        "name": "A/B 11: Swept Hard-Sync Lead Riff",
        "category": "musical_ab_showcase",
        "description": "3-note Hard-Sync lead riff (+19 st fifth+octave slave ratio).",
        "duration_s": 1.85,
        "setup_ccs": [
            {"cc": 68, "val": 64}, {"cc": 8, "val": 83}, {"cc": 9, "val": 127}, {"cc": 48, "val": 127},
            {"cc": 69, "val": 64}, {"cc": 11, "val": 64}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
            {"cc": 54, "val": 127}, {"cc": 15, "val": 88},
        ],
        "vst_setup_params": {
            "a_osc_1_freq": "C4", "a_osc_2_freq": "C2", "a_osc_2_shape": "Sawtooth", "a_osc_sync": True, "a_cutoff": 126.0,
        },
        "events": _phrase_ev([(48,0.05,0.48),(51,0.58,0.48),(55,1.11,0.56)]),
    })
    cases.append({
        "id": "ab12_full_8voice_grand_chord",
        "name": "A/B 12: 8-Voice Full Summing Bus Cmaj9 Grand Chord",
        "category": "musical_ab_showcase",
        "description": "8-voice full-range Cmaj9 analog summing bus chord through warm Cut=76.",
        "duration_s": 2.05,
        "setup_ccs": [{"cc": 15, "val": 76}, {"cc": 16, "val": 24}],
        "vst_setup_params": {"a_cutoff": 115.0, "a_resonance": 26.0},
        "events": _chord_ev((36, 43, 48, 52, 55, 59, 62, 67), 1.75),
    })

    return {
        "id": "p800_wave5_musical_ab_reel",
        "name": "Pro-800 Wave 5 Sub-Bass, Multi-Mod, Velocity & 12-Phrase Musical A/B Showcase",
        "profile_id": "p800",
        "description": "Sub-contrabass coupling tilt, 5-step velocity curves, 3-way multi-modulation interactions, <2ct semitone-locked self-oscillation, and 12 multi-note musical A/B showcase phrases.",
        "cases": cases,
    }


def build_p800_wave6_lfo_pumping_sweeps() -> dict[str, Any]:
    """Wave 6 LFO frequency/shape/delay law, 16th-note acid capacitor pumping, 5s interval beating, and continuous 6-octave cutoff/resonance sweeps."""
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c4_w6",
            "name": "Calibration Open Saw C4",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C4 baseline.",
            "is_calibration": True,
            "duration_s": 1.10,
            "vst_setup_params": {"a_cutoff": 164.0, "a_resonance": 0.0, "a_osc_1_shape": "Sawtooth"},
            "events": _note_ev(60, 0.90),
        },
    ]

    # 1. LFO Frequency Scale (CC 28 = 0..127) & Mod-Delay Vibrato Onset Ramp (CC 33 = 0, 48, 88)
    for lfo_cc in (0, 16, 32, 48, 64, 80, 96, 112, 127):
        cases.append({
            "id": f"w6_lfo_rate_cc28_{lfo_cc:03d}",
            "name": f"LFO Frequency Law CC28={lfo_cc}",
            "category": "lfo_rate_and_delay",
            "description": f"LFO -> self-oscillating VCF (Cut=64, Res=127, Amt CC29=48) at LFO Freq CC28={lfo_cc}.",
            "duration_s": 2.45 if lfo_cc <= 32 else 1.45,
            "setup_ccs": [
                *_osc_off_ccs(), {"cc": 15, "val": 64}, {"cc": 16, "val": 127},
                {"cc": 75, "val": 127}, {"cc": 28, "val": lfo_cc}, {"cc": 29, "val": 48},
            ],
            "events": _note_ev(60, 2.20 if lfo_cc <= 32 else 1.20),
        })
    for dly_cc in (0, 48, 88):
        cases.append({
            "id": f"w6_vibrato_mod_delay_cc33_{dly_cc:03d}",
            "name": f"Vibrato Mod Delay Ramp CC33={dly_cc}",
            "category": "lfo_rate_and_delay",
            "description": f"Open C4 Triangle with Vibrato (Freq CC34=76, Amt CC35=72) and Mod Delay CC33={dly_cc}.",
            "duration_s": 2.65,
            "setup_ccs": [
                {"cc": 48, "val": 0}, {"cc": 49, "val": 127},
                {"cc": 33, "val": dly_cc}, {"cc": 34, "val": 76}, {"cc": 35, "val": 72},
            ],
            "events": _note_ev(60, 2.40),
        })

    # 2. Rapid 16th-Note Acid / Arp Envelope Capacitor Pumping (120 BPM & 150 BPM across Short/Med/Long Release!)
    for bpm_tag, period_s, note_dur in [("120bpm", 0.125, 0.065), ("150bpm", 0.100, 0.052)]:
        evs16, dur16 = _staccato_train(36, count=16, note_dur=note_dur, period=period_s)
        for rel_cc, r2_rel in [(12, 14.0), (56, 52.0), (84, 78.0)]:
            for uni_tag, uni_cc, r2_uni in [("mono1v", 127, True), ("poly8v", 0, False)]:
                cases.append({
                    "id": f"w6_pump16_{bpm_tag}_{uni_tag}_rel{rel_cc:02d}",
                    "name": f"16th-Note Capacitor Pumping {bpm_tag} {uni_tag} Rel={rel_cc}",
                    "category": "capacitor_env_pumping",
                    "description": f"16x rapid 16th-note resonant bass plucks ({bpm_tag}, {uni_tag}, Cut=28, Res=80, EnvAmt=108, Dec=40, Sus=0, Rel={rel_cc}).",
                    "duration_s": dur16,
                    "setup_ccs": [
                        {"cc": 65, "val": uni_cc}, {"cc": 36, "val": 0},
                        {"cc": 15, "val": 28}, {"cc": 16, "val": 80}, {"cc": 17, "val": 108},
                        {"cc": 21, "val": 0}, {"cc": 20, "val": 40}, {"cc": 19, "val": 0}, {"cc": 18, "val": rel_cc},
                        {"cc": 24, "val": 56}, {"cc": 23, "val": 80}, {"cc": 22, "val": rel_cc},
                    ],
                    "vst_setup_params": {
                        "a_unison": r2_uni, "a_unison_mode": "1" if r2_uni else "8",
                        "a_cutoff": 72.0, "a_resonance": 86.0, "a_lpf_env_amount": 72.0,
                        "a_lpf_env_attack": 0.0, "a_lpf_env_decay": 38.0, "a_lpf_env_sustain": 0.0, "a_lpf_env_release": r2_rel,
                        "a_amp_env_decay": 52.0, "a_amp_env_sustain": 80.0, "a_amp_env_release": r2_rel,
                    },
                    "events": evs16,
                })

    # 3. 5.0-Second Sustained Polyphonic Interval Beating & Inter-Card Decorrelation
    for iv_tag, notes, ccs, vst_p in [
        ("oct_c2_c3", (36, 48), [], {}),
        ("fifth_c3_g3", (48, 55), [], {}),
        ("cmaj_triad", (48, 52, 55), [{"cc": 15, "val": 80}], {"a_cutoff": 119.0}),
        ("cm9_5voice", (36, 48, 51, 55, 62), [{"cc": 15, "val": 76}], {"a_cutoff": 115.0}),
        ("uni8_det06_c3", (48,), [{"cc": 65, "val": 127}, {"cc": 36, "val": 6}], {"a_unison": True, "a_unison_mode": "8", "a_unison_detune": 2.0}),
        ("uni8_det16_c3", (48,), [{"cc": 65, "val": 127}, {"cc": 36, "val": 16}], {"a_unison": True, "a_unison_mode": "8", "a_unison_detune": 6.0}),
    ]:
        cases.append({
            "id": f"w6_hold5s_{iv_tag}",
            "name": f"5s Sustained Analog Beating ({iv_tag})",
            "category": "sustained_interval_beating",
            "description": f"5.0-second sustained hold ({iv_tag}) measuring inter-card pitch beating and crest evolution.",
            "duration_s": 5.25,
            "setup_ccs": ccs,
            "vst_setup_params": vst_p,
            "events": _chord_ev(notes, 5.00),
        })

    # 4. Continuous Dynamic Resonance & Cutoff Sweeps Under Held Notes (Hopf -> Entrainment -> Self-Oscillation!)
    for sw_tag, note_num, cut_cc, r2_cut, extra_ccs, extra_vst in [
        ("c2_saw_cut44", 36, 44, 87.0, [], {}),
        ("c3_saw_cut60", 48, 60, 101.0, [], {}),
        ("c3_sq50_cut60", 48, 60, 101.0, [{"cc": 48, "val": 0}, {"cc": 50, "val": 127}], {"a_osc_1_shape": "Pulse", "a_osc_1_shape_mod": 50.0}),
        ("white_noise_cut64", 60, 64, 104.0, [*_osc_off_ccs(), {"cc": 37, "val": 127}], {"a_osc_1_shape": "Off", "a_noise": 127.0}),
    ]:
        cases.append({
            "id": f"w6_res_sweep_0_127_{sw_tag}",
            "name": f"Continuous 3s Resonance Sweep 0->127 ({sw_tag})",
            "category": "continuous_filter_sweeps",
            "description": f"3.0s continuous CC16 ramp 0->127 on {sw_tag} through Hopf threshold and harmonic entrainment.",
            "duration_s": 3.35,
            "setup_ccs": [*extra_ccs, {"cc": 15, "val": cut_cc}, {"cc": 16, "val": 0}],
            "vst_setup_params": {**extra_vst, "a_cutoff": r2_cut, "a_resonance": 0.0},
            "events": [
                {"type": "note", "t": 0.05, "dur": 3.10, "note": note_num, "vel": 100},
                {"type": "cc_ramp", "t": 0.15, "t_end": 3.00, "cc": 16, "start": 0, "end": 127, "steps": 64},
            ],
        })
    for res_cc, r2_res in [(0, 0.0), (64, 70.0), (96, 106.0), (118, 122.0)]:
        cases.append({
            "id": f"w6_cut_sweep_down_up_c2saw_res{res_cc:03d}",
            "name": f"Continuous 3.4s Cutoff Sweep 127->20->127 Res={res_cc}",
            "category": "continuous_filter_sweeps",
            "description": f"6-octave down-and-up CC15 cutoff sweep on C2 Saw at Res={res_cc}.",
            "duration_s": 3.65,
            "setup_ccs": [{"cc": 15, "val": 127}, {"cc": 16, "val": res_cc}],
            "vst_setup_params": {"a_cutoff": 164.0, "a_resonance": r2_res},
            "events": [
                {"type": "note", "t": 0.05, "dur": 3.40, "note": 36, "vel": 100},
                {"type": "cc_ramp", "t": 0.12, "t_end": 1.72, "cc": 15, "start": 127, "end": 20, "steps": 54},
                {"type": "cc_ramp", "t": 1.75, "t_end": 3.35, "cc": 15, "start": 20, "end": 127, "steps": 54},
            ],
        })

    return {
        "id": "p800_wave6_lfo_pumping_sweeps",
        "name": "Pro-800 Wave 6 LFO Law, 16th-Note Capacitor Pumping, 5s Interval Beating & Continuous Sweeps",
        "profile_id": "p800",
        "description": "LFO rate/delay calibration, rapid 16th-note capacitor residual pumping across release settings, 5s sustained interval beating, and continuous 64-step resonance/cutoff sweeps.",
        "cases": cases,
    }


def build_p800_wave7_overdrive_pulse_asymmetry() -> dict[str, Any]:
    """Wave 7 resonant peak frequency pull under heavy input overdrive, upward vs downward acid chirp sweeps,
    12% vs 88% polarity-inverted narrow pulse OTA asymmetry, 16-strike dual-VCO comb statistics, and 5-octave noise formants."""
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c4_w7",
            "name": "Calibration Open Saw C4",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C4 baseline.",
            "is_calibration": True,
            "duration_s": 1.10,
            "vst_setup_params": {"a_cutoff": 164.0, "a_resonance": 0.0, "a_osc_1_shape": "Sawtooth"},
            "events": _note_ev(60, 0.90),
        },
    ]

    # 1. Resonant Peak Frequency Pull Under Stepped Input Overdrive (White Noise & Dual-Saw Vol = 16 -> 48 -> 80 -> 112 -> 127 -> 2x127!)
    for res_cc, r2_res in [(80, 86.0), (94, 104.0)]:
        for n_vol in (16, 48, 88, 127):
            cases.append({
                "id": f"w7_drive_pull_noise_cut64_res{res_cc:02d}_v{n_vol:03d}",
                "name": f"Overdrive Peak-Pull Noise Cut=64 Res={res_cc} Vol={n_vol}",
                "category": "overdrive_resonant_pull",
                "description": f"White noise at level {n_vol} driving resonant 4-pole ladder (Cut=64, Res={res_cc}) to measure OTA g-compression frequency pull.",
                "duration_s": 2.25,
                "setup_ccs": [*_osc_off_ccs(), {"cc": 37, "val": n_vol}, {"cc": 15, "val": 64}, {"cc": 16, "val": res_cc}],
                "vst_setup_params": {"a_osc_1_shape": "Off", "a_noise": float(n_vol), "a_cutoff": 104.0, "a_resonance": r2_res},
                "events": _note_ev(60, 2.00),
            })
        for osc_vol, pgm_v in [(24, 30.0), (64, 70.0), (96, 100.0), (127, 127.0)]:
            cases.append({
                "id": f"w7_drive_pull_2saw_c2_cut64_res{res_cc:02d}_v{osc_vol:03d}",
                "name": f"Overdrive Peak-Pull 2-Saw C2 Cut=64 Res={res_cc} Vol={osc_vol}",
                "category": "overdrive_resonant_pull",
                "description": f"Dual detuned C2 Saws at Vol={osc_vol}+{osc_vol} driving Cut=64, Res={res_cc}.",
                "duration_s": 1.45,
                "setup_ccs": [
                    {"cc": 9, "val": osc_vol}, {"cc": 48, "val": 127},
                    {"cc": 12, "val": osc_vol}, {"cc": 51, "val": 127}, {"cc": 14, "val": 65},
                    {"cc": 15, "val": 64}, {"cc": 16, "val": res_cc},
                ],
                "vst_setup_params": {
                    "a_osc_1_shape": "Sawtooth", "a_osc_2_shape": "Sawtooth", "a_osc_mix": 64.0, "a_osc_2_fine_tune": 6.0,
                    "a_cutoff": 104.0, "a_resonance": r2_res, "a_program_volume": pgm_v,
                },
                "events": _note_ev(36, 1.20),
            })

    # 2. Polarity-Inverted Narrow Pulse Asymmetry (12%, 24%, 50%, 76%, 88% Duty Cycle through Open & Resonant 4-Pole VCF!)
    # Tests asymmetric +1.76 / -0.24 pulse spikes vs -1.76 / +0.24 inverted spikes into satOta, otaStageG4, and vcaSat!
    pw_points = [(14, 12.0, "pw12"), (30, 24.0, "pw24"), (64, 50.0, "pw50"), (98, 76.0, "pw76"), (114, 88.0, "pw88")]
    for cut_cc, res_cc, r2_cut, r2_res, vcf_tag in [
        (127, 0, 164.0, 0.0, "open"),
        (58, 0, 99.0, 0.0, "cut58_res00"),
        (58, 76, 99.0, 82.0, "cut58_res76"),
        (58, 106, 99.0, 114.0, "cut58_res106"),
    ]:
        for pw_cc, r2_pw, pw_tag in pw_points:
            if vcf_tag == "cut58_res00" and pw_tag in ("pw24", "pw76"):
                continue
            cases.append({
                "id": f"w7_pulse_asym_{pw_tag}_{vcf_tag}_c2",
                "name": f"Narrow Pulse Polarity {pw_tag} ({vcf_tag}) C2",
                "category": "narrow_pulse_ota_asymmetry",
                "description": f"C2 Pulse {pw_tag} (CC10={pw_cc} <-> R2 ShapeMod={int(r2_pw)}) through {vcf_tag} testing polarity-asymmetric OTA drive.",
                "duration_s": 1.15,
                "setup_ccs": [
                    {"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": pw_cc},
                    {"cc": 15, "val": cut_cc}, {"cc": 16, "val": res_cc},
                ],
                "vst_setup_params": {
                    "a_osc_1_shape": "Pulse", "a_osc_1_shape_mod": r2_pw,
                    "a_cutoff": r2_cut, "a_resonance": r2_res,
                },
                "events": _note_ev(36, 0.92),
            })

    # 3. Upward vs Downward Resonant Acid Chirp Hysteresis (Slow Attack Up-Sweep vs Fast-Attack Down-Sweep across Res = 76, 96, 112)
    for res_cc, r2_res in [(76, 82.0), (96, 106.0), (112, 119.0)]:
        cases.append({
            "id": f"w7_chirp_up_c2saw_res{res_cc:03d}",
            "name": f"Upward Resonant Chirp Sweep C2 Res={res_cc}",
            "category": "up_vs_down_chirp_hysteresis",
            "description": f"Upward VCF attack sweep (Att=54, Dec=0, Sus=127, Cut=24, EnvAmt=110, Res={res_cc}) across C2 Saw harmonics.",
            "duration_s": 1.55,
            "setup_ccs": [
                {"cc": 15, "val": 24}, {"cc": 16, "val": res_cc}, {"cc": 17, "val": 110},
                {"cc": 21, "val": 54}, {"cc": 20, "val": 64}, {"cc": 19, "val": 127},
            ],
            "vst_setup_params": {
                "a_cutoff": 69.0, "a_resonance": r2_res, "a_lpf_env_amount": 74.0,
                "a_lpf_env_attack": 48.0, "a_lpf_env_sustain": 127.0,
            },
            "events": _note_ev(36, 1.30),
        })
        cases.append({
            "id": f"w7_chirp_down_c2saw_res{res_cc:03d}",
            "name": f"Downward Resonant Chirp Sweep C2 Res={res_cc}",
            "category": "up_vs_down_chirp_hysteresis",
            "description": f"Downward VCF decay sweep (Att=0, Dec=54, Sus=0, Cut=24, EnvAmt=110, Res={res_cc}) across C2 Saw harmonics.",
            "duration_s": 1.55,
            "setup_ccs": [
                {"cc": 15, "val": 24}, {"cc": 16, "val": res_cc}, {"cc": 17, "val": 110},
                {"cc": 21, "val": 0}, {"cc": 20, "val": 54}, {"cc": 19, "val": 0},
            ],
            "vst_setup_params": {
                "a_cutoff": 69.0, "a_resonance": r2_res, "a_lpf_env_amount": 74.0,
                "a_lpf_env_attack": 0.0, "a_lpf_env_decay": 50.0, "a_lpf_env_sustain": 0.0,
            },
            "events": _note_ev(36, 1.30),
        })

    # 4. 16-Strike Dual-Oscillator Per-Card Phase/Comb Tomography & 5-Octave Resonant White-Noise Formant Ladder
    rr16_evs, rr16_dur = _staccato_train(48, count=16, note_dur=0.20, period=0.32)
    cases.append({
        "id": "w7_dual_vco_16strikes_0ct_c3",
        "name": "16-Strike Dual-VCO Unison Phase/Comb Distribution C3",
        "category": "dual_vco_phase_statistics",
        "description": "16 round-robin poly strikes with Osc A + Osc B both on C3 Saw (0 ct nominal) measuring free-running comb variance.",
        "duration_s": rr16_dur,
        "setup_ccs": [{"cc": 9, "val": 96}, {"cc": 48, "val": 127}, {"cc": 12, "val": 96}, {"cc": 51, "val": 127}, {"cc": 14, "val": 63}],
        "vst_setup_params": {"a_osc_1_shape": "Sawtooth", "a_osc_2_shape": "Sawtooth", "a_osc_mix": 64.0, "a_program_volume": 120.0},
        "events": rr16_evs,
    })
    for cut_cc in (32, 48, 64, 80, 96):
        r2_cut = _p800_cc15_to_r2_cutoff(cut_cc)
        cases.append({
            "id": f"w7_noise_formant_res88_cut{cut_cc:02d}",
            "name": f"Resonant White-Noise Formant Transfer Cut={cut_cc} Res=88",
            "category": "noise_formant_transfer",
            "description": f"2.2s high-Q white-noise transfer function at Cut={cut_cc} (R2 {r2_cut}), Res=88.",
            "duration_s": 2.45,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 37, "val": 112}, {"cc": 15, "val": cut_cc}, {"cc": 16, "val": 88}],
            "vst_setup_params": {"a_osc_1_shape": "Off", "a_noise": 112.0, "a_cutoff": round(r2_cut), "a_resonance": 96.0},
            "events": _note_ev(60, 2.20),
        })

    return {
        "id": "p800_wave7_overdrive_pulse_asymmetry",
        "name": "Pro-800 Wave 7 Overdrive Peak-Pull, Narrow-Pulse Polarity Asymmetry & Chirp Hysteresis",
        "profile_id": "p800",
        "description": "Resonant peak frequency pull under stepped input overdrive, 12% vs 88% polarity-inverted pulse OTA asymmetry, up/down acid chirp hysteresis, 16-strike dual-VCO comb stats, and 5-octave resonant noise formants.",
        "cases": cases,
    }


def build_p800_wave8_final_ab_verification() -> dict[str, Any]:
    """Wave 8 upper-register (2..5 kHz) resonant overdrive & audio-rate Filter-FM, expressive Aftertouch/ModWheel/PitchBend ramps,
    split-velocity polyphonic chord voicing + sustain-pedal overflow, and final physics-locked 12-phrase Musical A/B Showcase."""
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c4_w8",
            "name": "Calibration Open Saw C4",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C4 baseline.",
            "is_calibration": True,
            "duration_s": 1.10,
            "vst_setup_params": {"a_cutoff": 164.0, "a_resonance": 0.0, "a_osc_1_shape": "Sawtooth"},
            "events": _note_ev(60, 0.90),
        },
    ]

    # 1. Upper-Register (2..4.5 kHz) Resonant Overdrive & High-Pitch Audio-Rate Filter FM (validating Pass 3 poleRail=5.6+0.34*wRes)
    for cut_cc, r2_cut in [(80, 119.0), (92, 130.0)]:
        for res_cc, r2_res in [(76, 82.0), (96, 106.0)]:
            for drv_tag, osc_vol, pgm_v in [("soft", 28, 34.0), ("hot2saw", 127, 127.0)]:
                is_hot = drv_tag == "hot2saw"
                cases.append({
                    "id": f"w8_hf_drive_cut{cut_cc}_res{res_cc:02d}_{drv_tag}",
                    "name": f"Upper-Register Drive Cut={cut_cc} Res={res_cc} ({drv_tag})",
                    "category": "hf_resonant_drive_and_fm",
                    "description": f"C3 Saw ({drv_tag}) driving upper-register 4-pole formant Cut={cut_cc} (R2 {int(r2_cut)}), Res={res_cc}.",
                    "duration_s": 1.25,
                    "setup_ccs": [
                        {"cc": 9, "val": osc_vol}, {"cc": 48, "val": 127},
                        {"cc": 12, "val": osc_vol if is_hot else 0}, {"cc": 51, "val": 127 if is_hot else 0},
                        {"cc": 14, "val": 65}, {"cc": 15, "val": cut_cc}, {"cc": 16, "val": res_cc},
                    ],
                    "vst_setup_params": {
                        "a_osc_1_shape": "Sawtooth",
                        "a_osc_2_shape": "Sawtooth" if is_hot else "Off",
                        "a_osc_mix": 64.0 if is_hot else 0.0,
                        "a_osc_2_fine_tune": 6.0 if is_hot else 0.0,
                        "a_cutoff": r2_cut, "a_resonance": r2_res, "a_program_volume": pgm_v,
                    },
                    "events": _note_ev(48, 1.00),
                })
    for note_num, n_tag, cut_cc, r2_cut in [(60, "c4", 80, 119.0), (72, "c5", 92, 130.0)]:
        for res_cc, r2_res in [(48, 52.0), (88, 96.0)]:
            cases.append({
                "id": f"w8_hf_audiomod_{n_tag}_cut{cut_cc}_res{res_cc:02d}",
                "name": f"High-Register 1:1 Filter-FM {n_tag.upper()} Cut={cut_cc} Res={res_cc}",
                "category": "hf_resonant_drive_and_fm",
                "description": f"High-register {n_tag.upper()} 1:1 Saw -> VCF exponential FM (+1.0 oct) at Cut={cut_cc}, Res={res_cc}.",
                "duration_s": 1.25,
                "setup_ccs": [
                    {"cc": 9, "val": 127}, {"cc": 48, "val": 127}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
                    {"cc": 15, "val": cut_cc}, {"cc": 16, "val": res_cc}, {"cc": 56, "val": 127}, {"cc": 27, "val": 35},
                ],
                "vst_setup_params": {"a_cutoff": r2_cut, "a_resonance": r2_res, "a_audio_mod": 127.0},
                "events": _note_ev(note_num, 1.00),
            })

    # 2. Real-Time Channel Aftertouch (0xD0), Mod-Wheel (CC 1), and 14-Bit Pitch-Bend Expressive Control Laws
    cases.append({
        "id": "w8_expr_aftertouch_to_vcf_res72",
        "name": "Channel Aftertouch Ramp -> 4-Pole VCF Cutoff (Res=72)",
        "category": "expressive_aftertouch_wheels",
        "description": "2.4s C2 Saw with Channel Aftertouch ramping 0->127->0 into VCF Aftertouch CC40=112 (Cut=36, Res=72).",
        "duration_s": 2.65,
        "setup_ccs": [{"cc": 15, "val": 36}, {"cc": 16, "val": 72}, {"cc": 40, "val": 112}],
        "vst_setup_params": {
            "a_cutoff": 79.0, "a_resonance": 78.0,
            "a_pressure_destination": "Cutoff", "a_pressure_amount": 72.0,
        },
        "events": [
            {"type": "note", "t": 0.05, "dur": 2.40, "note": 36, "vel": 100},
            {"type": "aftertouch_ramp", "t": 0.15, "t_end": 1.25, "start": 0, "end": 127, "steps": 36},
            {"type": "aftertouch_ramp", "t": 1.30, "t_end": 2.35, "start": 127, "end": 0, "steps": 36},
        ],
    })
    cases.append({
        "id": "w8_expr_aftertouch_to_vca_swell",
        "name": "Channel Aftertouch Ramp -> VCA Swell",
        "category": "expressive_aftertouch_wheels",
        "description": "2.4s C3 Cm7 chord with Channel Aftertouch ramping 0->127->0 into VCA Aftertouch CC39=112.",
        "duration_s": 2.65,
        "setup_ccs": [{"cc": 15, "val": 82}, {"cc": 23, "val": 36}, {"cc": 39, "val": 112}],
        "vst_setup_params": {
            "a_cutoff": 121.0, "a_amp_env_sustain": 36.0,
            "a_pressure_destination": "VCA", "a_pressure_amount": 90.0,
        },
        "events": [
            *_chord_ev((48, 55, 58, 63), 2.40),
            {"type": "aftertouch_ramp", "t": 0.15, "t_end": 1.25, "start": 0, "end": 127, "steps": 36},
            {"type": "aftertouch_ramp", "t": 1.30, "t_end": 2.35, "start": 127, "end": 0, "steps": 36},
        ],
    })
    cases.append({
        "id": "w8_expr_aftertouch_to_lfo_vibrato",
        "name": "Channel Aftertouch Ramp -> LFO Vibrato Depth",
        "category": "expressive_aftertouch_wheels",
        "description": "2.4s C4 Triangle lead with Aftertouch -> LFO Pitch Vibrato (CC41=96, LFO->Freq CC74=127, Speed CC28=76).",
        "duration_s": 2.65,
        "setup_ccs": [
            {"cc": 48, "val": 0}, {"cc": 49, "val": 127},
            {"cc": 74, "val": 127}, {"cc": 28, "val": 76}, {"cc": 29, "val": 0}, {"cc": 41, "val": 96},
        ],
        "vst_setup_params": {
            "a_osc_1_shape": "Triangle", "a_program_volume": 127.0,
            "a_lfo_1_frequency": 90.0, "a_lfo_1_destination": "Osc All Freq", "a_lfo_1_amount": 0.0,
            "a_pressure_destination": "LFO 1 Amount", "a_pressure_amount": 42.0,
        },
        "events": [
            {"type": "note", "t": 0.05, "dur": 2.40, "note": 60, "vel": 100},
            {"type": "aftertouch_ramp", "t": 0.15, "t_end": 1.30, "start": 0, "end": 127, "steps": 36},
            {"type": "aftertouch_ramp", "t": 1.35, "t_end": 2.35, "start": 127, "end": 0, "steps": 36},
        ],
    })
    cases.append({
        "id": "w8_expr_modwheel_lfo_filter_trem",
        "name": "Mod Wheel (CC 1) Ramp -> LFO Filter Wah",
        "category": "expressive_aftertouch_wheels",
        "description": "2.4s C3 Saw chord with Mod Wheel CC1 ramping 0->127->0 scaling LFO -> Filter wah.",
        "duration_s": 2.65,
        "setup_ccs": [
            {"cc": 15, "val": 56}, {"cc": 16, "val": 64},
            {"cc": 75, "val": 127}, {"cc": 28, "val": 74}, {"cc": 29, "val": 0}, {"cc": 67, "val": 108},
        ],
        "vst_setup_params": {
            "a_cutoff": 97.0, "a_resonance": 70.0,
            "a_lfo_1_frequency": 88.0, "a_lfo_1_destination": "Cutoff", "a_lfo_1_amount": 0.0,
            "a_mod_wheel_destination": "LFO 1 Amount", "a_mod_wheel_amount": 72.0,
        },
        "events": [
            *_chord_ev((48, 55, 60), 2.40),
            {"type": "cc_ramp", "t": 0.15, "t_end": 1.30, "cc": 1, "start": 0, "end": 127, "steps": 36},
            {"type": "cc_ramp", "t": 1.35, "t_end": 2.35, "cc": 1, "start": 127, "end": 0, "steps": 36},
        ],
    })
    cases.append({
        "id": "w8_expr_pitchbend_14bit_lead",
        "name": "14-Bit Pitch-Bend Ramp Up/Down Unison Lead",
        "category": "expressive_aftertouch_wheels",
        "description": "Smooth 14-bit pitch-bend up/down sweep (8192 -> 16383 -> 0 -> 8192) on 4-voice Unison lead.",
        "duration_s": 2.45,
        "setup_ccs": [{"cc": 65, "val": 127}, {"cc": 36, "val": 14}, {"cc": 15, "val": 88}],
        "vst_setup_params": {
            "a_unison": True, "a_unison_mode": "4", "a_unison_detune": 5.0,
            "a_pitchbend_range": 2.0, "a_cutoff": 126.0,
        },
        "events": [
            {"type": "note", "t": 0.05, "dur": 2.20, "note": 60, "vel": 100},
            {"type": "pitch_bend_ramp", "t": 0.20, "t_end": 0.85, "start": 8192, "end": 16383, "steps": 40},
            {"type": "pitch_bend_ramp", "t": 0.90, "t_end": 1.65, "start": 16383, "end": 0, "steps": 48},
            {"type": "pitch_bend_ramp", "t": 1.70, "t_end": 2.15, "start": 0, "end": 8192, "steps": 32},
        ],
    })

    # 3. Split-Velocity Polyphonic Voicing & Sustain-Pedal (CC 64) 8-Voice Damper / Steal Physics
    cases.append({
        "id": "w8_poly_splitvel_top_bright_cmaj9",
        "name": "Split-Velocity Poly Chord: Soft Bass (v36) + Bright Lead Top (v126)",
        "category": "poly_velocity_and_sustain",
        "description": "5-voice Cmaj9 where low accompaniment is soft/warm (vel=36) while top B4/D5 melody sparkles bright (vel=126) via per-voice VCF+VCA velocity.",
        "duration_s": 1.85,
        "setup_ccs": [{"cc": 15, "val": 38}, {"cc": 16, "val": 36}, {"cc": 17, "val": 106}, {"cc": 31, "val": 88}, {"cc": 32, "val": 116}],
        "vst_setup_params": {
            "a_cutoff": 81.0, "a_resonance": 38.0, "a_lpf_env_amount": 0.0,
            "a_lpf_velocity": 88.0, "a_amp_env_amount": 38.0, "a_amp_velocity": 89.0,
        },
        "events": [
            {"type": "note", "t": 0.05, "dur": 1.55, "note": 36, "vel": 36},
            {"type": "note", "t": 0.05, "dur": 1.55, "note": 48, "vel": 40},
            {"type": "note", "t": 0.05, "dur": 1.55, "note": 52, "vel": 44},
            {"type": "note", "t": 0.05, "dur": 1.55, "note": 59, "vel": 124},
            {"type": "note", "t": 0.05, "dur": 1.55, "note": 62, "vel": 127},
        ],
    })
    cases.append({
        "id": "w8_poly_splitvel_bass_accent_cmaj9",
        "name": "Split-Velocity Poly Chord: Accented Bass (v127) + Velvet Upper Pad (v36)",
        "category": "poly_velocity_and_sustain",
        "description": "Inverted velocity voicing: C2/C3 bass strikes hot (vel=127) while upper E3/B3/D4 pad stays soft/dark (vel=36).",
        "duration_s": 1.85,
        "setup_ccs": [{"cc": 15, "val": 38}, {"cc": 16, "val": 36}, {"cc": 17, "val": 106}, {"cc": 31, "val": 88}, {"cc": 32, "val": 116}],
        "vst_setup_params": {
            "a_cutoff": 81.0, "a_resonance": 38.0, "a_lpf_env_amount": 0.0,
            "a_lpf_velocity": 88.0, "a_amp_env_amount": 38.0, "a_amp_velocity": 89.0,
        },
        "events": [
            {"type": "note", "t": 0.05, "dur": 1.55, "note": 36, "vel": 127},
            {"type": "note", "t": 0.05, "dur": 1.55, "note": 48, "vel": 122},
            {"type": "note", "t": 0.05, "dur": 1.55, "note": 52, "vel": 38},
            {"type": "note", "t": 0.05, "dur": 1.55, "note": 59, "vel": 36},
            {"type": "note", "t": 0.05, "dur": 1.55, "note": 62, "vel": 34},
        ],
    })
    sus_notes = (36, 43, 48, 52, 55, 59, 62, 64, 67, 71)
    sus_evs: list[dict[str, Any]] = [{"type": "cc", "t": 0.02, "cc": 64, "val": 127}]
    for idx, nn in enumerate(sus_notes):
        sus_evs.append({"type": "note", "t": round(0.06 + idx * 0.14, 4), "dur": 0.08, "note": nn, "vel": 96})
    sus_evs.append({"type": "cc", "t": 1.70, "cc": 64, "val": 0})
    cases.append({
        "id": "w8_poly_sustain_pedal_10note_arp_release",
        "name": "Sustain Pedal (CC 64) 10-Note 8-Voice Damper Hold & Pedal-Up Release",
        "category": "poly_velocity_and_sustain",
        "description": "CC64=127 holds 10 staccato arpeggiated notes across 8 analog voices (stealing 2 oldest), then CC64=0 releases all 8 together.",
        "duration_s": 2.35,
        "setup_ccs": [{"cc": 15, "val": 76}, {"cc": 16, "val": 24}, {"cc": 22, "val": 42}, {"cc": 18, "val": 42}],
        "vst_setup_params": {"a_cutoff": 115.0, "a_resonance": 26.0, "a_amp_env_release": 38.0, "a_lpf_env_release": 38.0},
        "events": sus_evs,
    })

    # 4. Final Physics-Locked 12-Phrase Hardware vs OpenAM-R2 v0.4.1 Musical A/B Showcase!
    cases.append({
        "id": "w8_ab01_analog_saw_arp_open",
        "name": "Final A/B 01: Open Analog Saw Arpeggio (Cm9)",
        "category": "final_ab_showcase",
        "description": "8-note ascending Cm9 open Sawtooth arpeggio C3..D5.",
        "duration_s": 2.05,
        "vst_setup_params": {"a_osc_1_shape": "Sawtooth", "a_cutoff": 164.0, "a_resonance": 0.0, "a_amp_env_release": 28.0},
        "setup_ccs": [{"cc": 22, "val": 28}],
        "events": _phrase_ev([(48,0.05,0.20),(55,0.27,0.20),(60,0.49,0.20),(62,0.71,0.20),(63,0.93,0.20),(67,1.15,0.20),(70,1.37,0.20),(74,1.59,0.32)]),
    })
    cases.append({
        "id": "w8_ab02_diode_tri_bell_melody",
        "name": "Final A/B 02: Diode-Folder Triangle Bell Phrase",
        "category": "final_ab_showcase",
        "description": "6-note analog rounded-triangle bell melody C4..G5 with decay tail.",
        "duration_s": 2.15,
        "setup_ccs": [{"cc": 48, "val": 0}, {"cc": 49, "val": 127}, {"cc": 24, "val": 52}, {"cc": 23, "val": 32}, {"cc": 22, "val": 44}],
        "vst_setup_params": {"a_osc_1_shape": "Triangle", "a_cutoff": 164.0, "a_program_volume": 127.0, "a_amp_env_decay": 48.0, "a_amp_env_sustain": 32.0, "a_amp_env_release": 40.0},
        "events": _phrase_ev([(60,0.05,0.24),(67,0.33,0.24),(72,0.61,0.24),(74,0.89,0.24),(75,1.17,0.24),(79,1.45,0.48)]),
    })
    cases.append({
        "id": "w8_ab03_warm_dual_saw_fifth_riff",
        "name": "Final A/B 03: Low-IMD Dual-Saw Fifth Bass Riff",
        "category": "final_ab_showcase",
        "description": "4-note dual-saw fifth bass riff (C2-Eb2-F2-G2) through warm 4-pole Cut=72.",
        "duration_s": 2.05,
        "setup_ccs": [
            {"cc": 9, "val": 88}, {"cc": 12, "val": 88}, {"cc": 51, "val": 127},
            {"cc": 69, "val": 64}, {"cc": 11, "val": 71}, {"cc": 14, "val": 64}, {"cc": 15, "val": 72}, {"cc": 16, "val": 0},
        ],
        "vst_setup_params": {
            "a_osc_1_shape": "Sawtooth", "a_osc_2_shape": "Sawtooth", "a_osc_2_freq": "G2",
            "a_osc_mix": 64.0, "a_osc_2_fine_tune": 3.0, "a_cutoff": 112.0, "a_resonance": 0.0, "a_program_volume": 118.0,
        },
        "events": _phrase_ev([(36,0.05,0.40),(39,0.50,0.40),(41,0.95,0.40),(43,1.40,0.48)]),
    })
    cases.append({
        "id": "w8_ab04_velvet_4pole_brass_chords",
        "name": "Final A/B 04: Velvet 4-Pole Poly Brass Swell (Cm7 -> Abmaj7)",
        "category": "final_ab_showcase",
        "description": "Two 4-voice polyphonic brass chords swelling through 4-pole filter envelope.",
        "duration_s": 2.45,
        "setup_ccs": [
            {"cc": 15, "val": 42}, {"cc": 16, "val": 20}, {"cc": 17, "val": 96},
            {"cc": 21, "val": 32}, {"cc": 20, "val": 64}, {"cc": 19, "val": 72}, {"cc": 25, "val": 18}, {"cc": 22, "val": 36},
        ],
        "vst_setup_params": {
            "a_cutoff": 85.0, "a_resonance": 22.0, "a_lpf_env_amount": 48.0,
            "a_lpf_env_attack": 26.0, "a_lpf_env_decay": 60.0, "a_lpf_env_sustain": 72.0,
            "a_amp_env_attack": 14.0, "a_amp_env_release": 34.0,
        },
        "events": [*_chord_ev((48,55,58,63), 0.95, t=0.05), *_chord_ev((44,51,55,60), 1.05, t=1.15)],
    })
    cases.append({
        "id": "w8_ab05_resonant_acid_bassline",
        "name": "Final A/B 05: Resonant 4-Pole Acid Bassline",
        "category": "final_ab_showcase",
        "description": "6-note snappy 4-pole resonant acid bassline (C2-C3-G2-Bb2-C2-Eb2).",
        "duration_s": 1.95,
        "setup_ccs": [
            {"cc": 15, "val": 36}, {"cc": 16, "val": 64}, {"cc": 17, "val": 106},
            {"cc": 21, "val": 0}, {"cc": 20, "val": 34}, {"cc": 19, "val": 16},
        ],
        "vst_setup_params": {
            "a_cutoff": 79.0, "a_resonance": 70.0, "a_lpf_env_amount": 64.0,
            "a_lpf_env_attack": 0.0, "a_lpf_env_decay": 32.0, "a_lpf_env_sustain": 16.0, "a_program_volume": 122.0,
        },
        "events": _phrase_ev([(36,0.05,0.22),(48,0.33,0.22),(43,0.61,0.22),(46,0.89,0.22),(36,1.17,0.22),(39,1.45,0.32)]),
    })
    cases.append({
        "id": "w8_ab06_selfosc_whistle_melody",
        "name": "Final A/B 06: Semitone-Locked 4-Pole Self-Oscillating Sine Lead",
        "category": "final_ab_showcase",
        "description": "4-note 100%-keytracked self-oscillating filter whistle melody locked to <5 cents with 2.5 ms onset.",
        "duration_s": 1.85,
        "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": 57}, {"cc": 87, "val": 40}, {"cc": 16, "val": 127}, {"cc": 60, "val": 127}],
        "vst_setup_params": {
            "a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": 39.0, "a_resonance": 127.0, "a_lpf_key_amount": 64.0, "a_program_volume": 127.0,
        },
        "events": _phrase_ev([(60,0.05,0.35),(67,0.45,0.35),(65,0.85,0.35),(63,1.25,0.42)]),
    })
    cases.append({
        "id": "w8_ab07_audiomod_filter_fm_growl",
        "name": "Final A/B 07: 1:1 Audio-Rate Filter-FM Growl Riff",
        "category": "final_ab_showcase",
        "description": "4-note 1:1 Saw -> VCF exponential Filter-FM (+1.0 oct) growl bass riff.",
        "duration_s": 1.95,
        "setup_ccs": [
            {"cc": 9, "val": 127}, {"cc": 48, "val": 127}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
            {"cc": 15, "val": 56}, {"cc": 87, "val": 0}, {"cc": 16, "val": 48}, {"cc": 56, "val": 127}, {"cc": 27, "val": 35},
        ],
        "vst_setup_params": {"a_cutoff": 97.0, "a_resonance": 52.0, "a_audio_mod": 127.0, "a_program_volume": 116.0},
        "events": _phrase_ev([(36,0.05,0.38),(36,0.48,0.38),(39,0.91,0.38),(41,1.34,0.44)]),
    })
    cases.append({
        "id": "w8_ab08_pwm_chorus_pad_chord",
        "name": "Final A/B 08: Dynamic LFO -> PWM Cmaj7 Pulse Pad",
        "category": "final_ab_showcase",
        "description": "4-voice Cmaj7 Pulse chord with warm LFO -> PWM animation.",
        "duration_s": 2.05,
        "setup_ccs": [
            {"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64},
            {"cc": 76, "val": 127}, {"cc": 28, "val": 64}, {"cc": 29, "val": 68}, {"cc": 15, "val": 80},
        ],
        "vst_setup_params": {
            "a_osc_1_shape": "Pulse", "a_osc_1_shape_mod": 50.0, "a_cutoff": 119.0,
            "a_lfo_1_frequency": 74.0, "a_lfo_1_amount": 58.0, "a_lfo_1_destination": "Osc 1 Shape",
        },
        "events": _chord_ev((48, 52, 55, 59), 1.75),
    })
    cases.append({
        "id": "w8_ab09_unison8_super_lead",
        "name": "Final A/B 09: 8-Voice Analog Unison Anthem Lead",
        "category": "final_ab_showcase",
        "description": "4-note 8-voice Analog Unison lead (C3-G3-Bb3-C4) with non-uniform card dispersion.",
        "duration_s": 2.05,
        "setup_ccs": [{"cc": 65, "val": 127}, {"cc": 36, "val": 18}, {"cc": 15, "val": 88}],
        "vst_setup_params": {
            "a_unison": True, "a_unison_mode": "8", "a_unison_detune": 7.0, "a_unison_width": 0.0,
            "a_cutoff": 126.0, "a_program_volume": 115.0,
        },
        "events": _phrase_ev([(48,0.05,0.40),(55,0.50,0.40),(58,0.95,0.40),(60,1.40,0.48)]),
    })
    cases.append({
        "id": "w8_ab10_zap_percussion_kicks",
        "name": "Final A/B 10: 4-Pole Self-Oscillating Analog Zap Kicks",
        "category": "final_ab_showcase",
        "description": "4-hit zero-input 4-pole filter kick/zap pattern with matched decay envelope.",
        "duration_s": 1.85,
        "setup_ccs": [
            *_osc_off_ccs(), {"cc": 15, "val": 18}, {"cc": 16, "val": 122}, {"cc": 17, "val": 114},
            {"cc": 21, "val": 0}, {"cc": 20, "val": 22}, {"cc": 19, "val": 0}, {"cc": 18, "val": 22}, {"cc": 22, "val": 26},
        ],
        "vst_setup_params": {
            "a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": 48.0, "a_resonance": 125.0,
            "a_lpf_env_amount": 96.0, "a_lpf_env_attack": 0.0, "a_lpf_env_decay": 26.0, "a_lpf_env_sustain": 0.0,
            "a_amp_env_decay": 30.0, "a_amp_env_sustain": 0.0, "a_amp_env_release": 28.0, "a_program_volume": 127.0,
        },
        "events": _phrase_ev([(36,0.05,0.28),(36,0.48,0.28),(36,0.91,0.28),(36,1.34,0.32)]),
    })
    cases.append({
        "id": "w8_ab11_hard_sync_screamer",
        "name": "Final A/B 11: Ratio-Locked (+19 st) Hard-Sync Lead Riff",
        "category": "final_ab_showcase",
        "description": "3-note Hard-Sync lead riff with exact 3:1 (+19 st, G3 over C2) slave-to-master harmonic ratio.",
        "duration_s": 1.85,
        "setup_ccs": [
            {"cc": 68, "val": 64}, {"cc": 8, "val": 83}, {"cc": 9, "val": 127}, {"cc": 48, "val": 127},
            {"cc": 69, "val": 64}, {"cc": 11, "val": 64}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
            {"cc": 54, "val": 127}, {"cc": 15, "val": 88},
        ],
        "vst_setup_params": {
            "a_osc_1_freq": "G3", "a_osc_2_freq": "C2", "a_osc_2_shape": "Sawtooth", "a_osc_sync": True, "a_cutoff": 126.0,
        },
        "events": _phrase_ev([(48,0.05,0.48),(51,0.58,0.48),(55,1.11,0.56)]),
    })
    cases.append({
        "id": "w8_ab12_full_8voice_grand_chord",
        "name": "Final A/B 12: 8-Voice Full Summing Bus Cmaj9 Grand Chord",
        "category": "final_ab_showcase",
        "description": "8-voice full-range Cmaj9 analog summing bus chord through warm Cut=76.",
        "duration_s": 2.05,
        "setup_ccs": [{"cc": 15, "val": 76}, {"cc": 16, "val": 24}],
        "vst_setup_params": {"a_cutoff": 115.0, "a_resonance": 26.0},
        "events": _chord_ev((36, 43, 48, 52, 55, 59, 62, 67), 1.75),
    })

    return {
        "id": "p800_wave8_final_ab_verification",
        "name": "Pro-800 Wave 8 Upper-Register Drive/FM, Expressive Aftertouch/Wheels, Split-Velocity & Final 12-Phrase A/B Showcase",
        "profile_id": "p800",
        "description": "2..4.5 kHz resonant overdrive & high-register Filter FM, real-time Aftertouch/ModWheel/PitchBend ramps, split-velocity poly chords & CC64 sustain steal, and final physics-locked 12-phrase Musical A/B Showcase.",
        "cases": cases,
    }


def build_p800_wave9_thermal_polymod_detune_audit() -> dict[str, Any]:
    """Wave 9 2.75-hour warm-chassis thermal drift audit, 12-step 8-voice Unison Detune curve tomography,
    dual-source simultaneous Poly-Mod cross-modulation, Fast vs Slow envelope range switches, and high-speed LFO sidebands."""
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c4_w9",
            "name": "Calibration Open Saw C4 (2.75h Warm Chassis)",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C4 baseline after 2.75 hours of continuous hardware operation.",
            "is_calibration": True,
            "duration_s": 1.10,
            "vst_setup_params": {"a_cutoff": 164.0, "a_resonance": 0.0, "a_osc_1_shape": "Sawtooth"},
            "events": _note_ev(60, 0.90),
        },
    ]

    # 1. 2.75-Hour Warm-Chassis Thermal Stability & 8-Card Repeatability Audit (comparing 1:20 PM vs 10:40 AM baseline!)
    for th_tag, th_ccs, th_vst in [
        ("tri_c4", [{"cc": 48, "val": 0}, {"cc": 49, "val": 127}], {"a_osc_1_shape": "Triangle", "a_program_volume": 127.0}),
        ("sq50_c4", [{"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64}], {"a_osc_1_shape": "Pulse", "a_osc_1_shape_mod": 50.0}),
        ("selfosc_cut64_res127", [*_osc_off_ccs(), {"cc": 15, "val": 64}, {"cc": 87, "val": 16}, {"cc": 16, "val": 127}],
         {"a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": 104.0, "a_resonance": 127.0}),
    ]:
        cases.append({
            "id": f"w9_thermal_{th_tag}",
            "name": f"2.75h Thermal Audit: {th_tag}",
            "category": "thermal_stability_2h45m",
            "description": f"Warm-chassis repeatability reference for {th_tag} after 165+ minutes of continuous synthesis.",
            "duration_s": 1.25,
            "setup_ccs": th_ccs,
            "vst_setup_params": th_vst,
            "events": _note_ev(60, 1.00),
        })
    rr16_c4, rr16_dur = _staccato_train(60, count=16, note_dur=0.22, period=0.34)
    rr16_c3, _ = _staccato_train(48, count=16, note_dur=0.22, period=0.34)
    for tomo_tag, tomo_ccs, tomo_vst, tomo_evs in [
        ("osca_saw_c4", [], {"a_osc_1_shape": "Sawtooth"}, rr16_c4),
        ("vcf_selfosc_cut64", [*_osc_off_ccs(), {"cc": 15, "val": 64}, {"cc": 16, "val": 127}],
         {"a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": 104.0, "a_resonance": 127.0}, rr16_c4),
        ("vcf_pluck_c3", [{"cc": 15, "val": 28}, {"cc": 16, "val": 88}, {"cc": 17, "val": 112}, {"cc": 20, "val": 28}, {"cc": 19, "val": 0}],
         {"a_cutoff": 72.0, "a_resonance": 96.0, "a_lpf_env_amount": 76.0, "a_lpf_env_decay": 28.0, "a_lpf_env_sustain": 0.0}, rr16_c3),
    ]:
        cases.append({
            "id": f"w9_tomo8_2h45m_{tomo_tag}",
            "name": f"2.75h Warm 8-Card Tomography (16x): {tomo_tag}",
            "category": "thermal_stability_2h45m",
            "description": f"16-note 2-pass 8-card physical tomography after 2.75 hours warm-up ({tomo_tag}).",
            "duration_s": rr16_dur,
            "setup_ccs": tomo_ccs,
            "vst_setup_params": tomo_vst,
            "events": tomo_evs,
        })

    # 2. 12-Step Fine-Grained 8-Voice Unison Detune Law (CC 36 = 0 .. 127)
    for det_cc, r2_det in [
        (0, 0.0), (4, 1.0), (8, 3.0), (12, 4.0), (18, 7.0), (24, 9.0),
        (32, 11.0), (44, 13.0), (60, 14.0), (80, 15.0), (104, 16.0), (127, 16.0),
    ]:
        cases.append({
            "id": f"w9_unison8_detune_curve_cc36_{det_cc:03d}",
            "name": f"8-Voice Unison Detune Law CC36={det_cc}",
            "category": "unison_detune_12step_law",
            "description": f"2.2s C3 8-voice Unison Saw hold at Unison Detune CC36={det_cc} (R2 Detune={int(r2_det)}).",
            "duration_s": 2.45,
            "setup_ccs": [{"cc": 65, "val": 127}, {"cc": 36, "val": det_cc}],
            "vst_setup_params": {"a_unison": True, "a_unison_mode": "8", "a_unison_detune": r2_det, "a_unison_width": 0.0},
            "events": _note_ev(48, 2.20),
        })

    # 3. Dual-Source Simultaneous Poly-Mod Matrix (Filter Env + Audio-Rate Osc B -> Freq A + VCF simultaneously!)
    for fenv_pm, fenv_tag, r2_e3 in [(28, "neg_env", -24.0), (100, "pos_env", 24.0)]:
        for oscb_pm, r2_am in [(24, 86.0), (44, 127.0)]:
            for dest_tag, to_freq, to_vcf in [
                ("freqA_only", 127, 0),
                ("freqA_and_vcf", 127, 127),
            ]:
                cases.append({
                    "id": f"w9_dual_polymod_{fenv_tag}_oscb{oscb_pm:02d}_{dest_tag}",
                    "name": f"Dual Poly-Mod ({fenv_tag} + OscB={oscb_pm}) -> {dest_tag}",
                    "category": "dual_polymod_crossmod",
                    "description": f"Simultaneous Filter Env (CC26={fenv_pm}) + Osc B Tri (CC27={oscb_pm}) modulating {dest_tag} on C3 Saw.",
                    "duration_s": 1.35,
                    "setup_ccs": [
                        {"cc": 9, "val": 127}, {"cc": 48, "val": 127},
                        {"cc": 12, "val": 0}, {"cc": 52, "val": 127}, {"cc": 11, "val": 71},
                        {"cc": 15, "val": 64}, {"cc": 16, "val": 56},
                        {"cc": 21, "val": 0}, {"cc": 20, "val": 48}, {"cc": 19, "val": 0},
                        {"cc": 26, "val": fenv_pm}, {"cc": 27, "val": oscb_pm},
                        {"cc": 55, "val": to_freq}, {"cc": 56, "val": to_vcf},
                    ],
                    "vst_setup_params": {
                        "a_cutoff": 104.0, "a_resonance": 60.0,
                        "a_audio_mod": r2_am if to_vcf else 0.0,
                        "a_env_3_destination": "Osc 1 Freq", "a_env_3_amount": r2_e3,
                        "a_env_3_decay": 48.0, "a_env_3_sustain": 0.0,
                    },
                    "events": _note_ev(48, 1.10),
                })

    # 4. Fast vs Slow Hardware Envelope Range Switches (CC 62 VCF Env Speed & CC 72 VCA Env Speed: 0=Fast vs 127=Slow)
    for spd_tag, spd_cc_val, r2_offset in [("fast", 0, 0.0), ("slow", 127, 28.0)]:
        for stage_val in (28, 52):
            cases.append({
                "id": f"w9_env_range_vca_{spd_tag}_adr{stage_val:02d}",
                "name": f"VCA Envelope Speed={spd_tag.upper()} (CC72={spd_cc_val}) ADR={stage_val}",
                "category": "envelope_fast_vs_slow_range",
                "description": f"Open C4 Triangle with VCA Env Speed CC72={spd_cc_val} ({spd_tag}), Att={stage_val}, Dec={stage_val}, Sus=36, Rel={stage_val}.",
                "duration_s": 2.45,
                "setup_ccs": [
                    {"cc": 48, "val": 0}, {"cc": 49, "val": 127}, {"cc": 72, "val": spd_cc_val},
                    {"cc": 25, "val": stage_val}, {"cc": 24, "val": stage_val}, {"cc": 23, "val": 36}, {"cc": 22, "val": stage_val},
                ],
                "vst_setup_params": {
                    "a_osc_1_shape": "Triangle", "a_program_volume": 127.0,
                    "a_amp_env_attack": stage_val + r2_offset, "a_amp_env_decay": stage_val + r2_offset,
                    "a_amp_env_sustain": 36.0, "a_amp_env_release": stage_val + r2_offset,
                },
                "events": _note_ev(60, 1.25),
            })
            cases.append({
                "id": f"w9_env_range_vcf_{spd_tag}_ad{stage_val:02d}",
                "name": f"VCF Envelope Speed={spd_tag.upper()} (CC62={spd_cc_val}) AD={stage_val}",
                "category": "envelope_fast_vs_slow_range",
                "description": f"C2 Saw through resonant 4-pole VCF (Cut=28, Res=72, EnvAmt=108) with VCF Env Speed CC62={spd_cc_val} ({spd_tag}), Att={stage_val}, Dec={stage_val}.",
                "duration_s": 2.45,
                "setup_ccs": [
                    {"cc": 62, "val": spd_cc_val}, {"cc": 15, "val": 28}, {"cc": 16, "val": 72}, {"cc": 17, "val": 108},
                    {"cc": 21, "val": stage_val}, {"cc": 20, "val": stage_val}, {"cc": 19, "val": 16},
                ],
                "vst_setup_params": {
                    "a_cutoff": 72.0, "a_resonance": 78.0, "a_lpf_env_amount": 72.0,
                    "a_lpf_env_attack": stage_val + r2_offset, "a_lpf_env_decay": stage_val + r2_offset, "a_lpf_env_sustain": 16.0,
                },
                "events": _note_ev(36, 1.85),
            })

    # 5. High-Speed / Audio-Rate LFO Sideband Transition (CC 28 = 104, 127 into Freq, VCF, and PWM)
    for lfo_cc, r2_lfo in [(104, 100.0), (127, 108.0)]:
        cases.append({
            "id": f"w9_fast_lfo_vcf_sidebands_cc28_{lfo_cc:03d}",
            "name": f"High-Speed LFO -> 4-Pole VCF Sidebands CC28={lfo_cc}",
            "category": "high_speed_lfo_sidebands",
            "description": f"Fast LFO (CC28={lfo_cc}, Amt=72) modulating resonant 4-pole VCF (Cut=60, Res=84) on C3 Saw.",
            "duration_s": 1.45,
            "setup_ccs": [{"cc": 15, "val": 60}, {"cc": 16, "val": 84}, {"cc": 75, "val": 127}, {"cc": 28, "val": lfo_cc}, {"cc": 29, "val": 72}],
            "vst_setup_params": {"a_cutoff": 101.0, "a_resonance": 91.0, "a_lfo_1_frequency": r2_lfo, "a_lfo_1_destination": "Cutoff", "a_lfo_1_amount": 48.0},
            "events": _note_ev(48, 1.20),
        })
        cases.append({
            "id": f"w9_fast_lfo_pwm_sidebands_cc28_{lfo_cc:03d}",
            "name": f"High-Speed LFO -> Pulse PWM Sidebands CC28={lfo_cc}",
            "category": "high_speed_lfo_sidebands",
            "description": f"Fast LFO (CC28={lfo_cc}, Amt=84) modulating Pulse Width on C3 Square.",
            "duration_s": 1.45,
            "setup_ccs": [{"cc": 48, "val": 0}, {"cc": 50, "val": 127}, {"cc": 10, "val": 64}, {"cc": 76, "val": 127}, {"cc": 28, "val": lfo_cc}, {"cc": 29, "val": 84}],
            "vst_setup_params": {"a_osc_1_shape": "Pulse", "a_osc_1_shape_mod": 50.0, "a_lfo_1_frequency": r2_lfo, "a_lfo_1_destination": "Osc 1 Shape", "a_lfo_1_amount": 72.0},
            "events": _note_ev(48, 1.20),
        })

    return {
        "id": "p800_wave9_thermal_polymod_detune_audit",
        "name": "Pro-800 Wave 9 2.75h Warm-Chassis Thermal Audit, 12-Step Unison Detune, Dual Poly-Mod & Fast/Slow Envelope Ranges",
        "profile_id": "p800",
        "description": "2.75-hour warm-chassis thermal drift & 8-card repeatability audit, 12-step 8-voice Unison Detune curve, dual-source simultaneous Poly-Mod cross-modulation, Fast vs Slow envelope range switches, and high-speed LFO sidebands.",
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
        "description": "Renders all 128 embedded Prophet '08 patches before and after PA397/V3320 analog-physics calibration to enforce zero patch breakage.",
        "cases": cases,
    }


def build_p800_wave10_hf_q_zap_thump_sync() -> dict[str, Any]:
    """Wave 10 dynamic analog-physics calibration suite:
    1) High-frequency (1..6 kHz) sub-Hopf resonant Q & V3320 GBW phase-lag Hopf shift,
    2) Fast swept-cutoff energy conservation (VCA-sustained downward zap kicks & upward/downward acid chirps),
    3) Zero-input VCA fast-attack control-voltage thump & frequency-referenced Hard-Sync resonant transients."""
    cases: list[dict[str, Any]] = [
        {
            "id": "cal_saw_c4_w10",
            "name": "Calibration Open Saw C4",
            "category": "calibration",
            "description": "1-voice open-VCF Saw C4 baseline.",
            "is_calibration": True,
            "duration_s": 1.10,
            "vst_setup_params": {"a_cutoff": 164.0, "a_resonance": 0.0, "a_osc_1_shape": "Sawtooth"},
            "events": _note_ev(60, 0.90),
        },
    ]

    # 1A. High-Frequency (1..6 kHz) Sub-Hopf Resonant White-Noise Q Ladder (Cut = 68, 76, 84, 92, 100 x Res = 76, 86, 92)
    for cut_cc in (68, 76, 84, 92, 100):
        r2_cut = round(_p800_cc15_to_r2_cutoff(cut_cc))
        for res_cc, r2_res in [(76, 82.0), (86, 94.0), (92, 101.0)]:
            cases.append({
                "id": f"w10_hf_noise_q_cut{cut_cc:03d}_res{res_cc:02d}",
                "name": f"HF Noise Formant Q Cut={cut_cc} Res={res_cc}",
                "category": "hf_subhopf_q_gbw",
                "description": f"2.1s white-noise transfer at Cut={cut_cc} (R2 {r2_cut}), Res={res_cc} (R2 {int(r2_res)}) measuring V3320 GBW Q boost.",
                "duration_s": 2.35,
                "setup_ccs": [*_osc_off_ccs(), {"cc": 37, "val": 112}, {"cc": 15, "val": cut_cc}, {"cc": 16, "val": res_cc}],
                "vst_setup_params": {"a_osc_1_shape": "Off", "a_noise": 112.0, "a_cutoff": float(r2_cut), "a_resonance": r2_res},
                "events": _note_ev(60, 2.10),
            })

    # 1B. Frequency-Dependent Hopf Threshold Probe (Zero-input Cut=48 vs Cut=88 across Res=92, 96, 100)
    for cut_cc, r2_cut in [(48, 90.0), (88, 126.0)]:
        for res_cc, r2_res in [(92, 101.0), (96, 106.0), (100, 111.0)]:
            cases.append({
                "id": f"w10_hopf_shift_cut{cut_cc:02d}_res{res_cc:03d}",
                "name": f"Zero-Input Hopf Threshold Cut={cut_cc} Res={res_cc}",
                "category": "hf_subhopf_q_gbw",
                "description": f"Zero-input self-oscillation check at Cut={cut_cc}, Res={res_cc} testing GBW phase-lag Hopf shift.",
                "duration_s": 0.95,
                "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": cut_cc}, {"cc": 16, "val": res_cc}],
                "vst_setup_params": {"a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": r2_cut, "a_resonance": r2_res},
                "events": _note_ev(60, 0.72),
            })

    # 2A. Fast Swept-Cutoff Self-Oscillating Zap Kicks (VCA Sustain=127 isolating pure 4-pole limit-cycle energy vs sweep speed!)
    for res_cc, r2_res in [(120, 123.0), (127, 127.0)]:
        for dec_cc, r2_dec in [(20, 20.0), (34, 34.0), (48, 46.0), (62, 58.0)]:
            cases.append({
                "id": f"w10_zap_sustvca_res{res_cc}_dec{dec_cc:02d}",
                "name": f"Pure Ladder Zap Sweep (VCA=100%) Res={res_cc} Dec={dec_cc}",
                "category": "swept_cutoff_zap_chirp",
                "description": f"Zero-input self-oscillating downward sweep (Cut=18, EnvAmt=116, VCF Dec={dec_cc}, VCA Sus=127) at Res={res_cc}.",
                "duration_s": 0.95,
                "setup_ccs": [
                    *_osc_off_ccs(), {"cc": 15, "val": 18}, {"cc": 16, "val": res_cc}, {"cc": 17, "val": 116},
                    {"cc": 21, "val": 0}, {"cc": 20, "val": dec_cc}, {"cc": 19, "val": 0}, {"cc": 23, "val": 127},
                ],
                "vst_setup_params": {
                    "a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": 58.0, "a_resonance": r2_res,
                    "a_lpf_env_amount": 92.0, "a_lpf_env_attack": 0.0, "a_lpf_env_decay": r2_dec,
                    "a_lpf_env_sustain": 0.0, "a_amp_env_sustain": 127.0, "a_program_volume": 127.0,
                },
                "events": _note_ev(36, 0.72),
            })

    # 2B. Complete Percussive 4-Hit Analog Zap Kick Pattern (VCA Sustain=0 on BOTH HW and VST!) + Band-Bounded Acid Chirps
    for vca_dec, vcf_dec, r2_vca_d, r2_vcf_d in [(44, 32, 24.0, 16.0), (58, 44, 33.0, 24.0)]:
        cases.append({
            "id": f"w10_zap_kick4_vcadec{vca_dec}_vcfdec{vcf_dec}",
            "name": f"4-Hit Analog Zap Kick VCA_Dec={vca_dec} VCF_Dec={vcf_dec}",
            "category": "swept_cutoff_zap_chirp",
            "description": f"4-hit percussive 4-pole filter kick (CC23=0, VCA Dec={vca_dec}, VCF Dec={vcf_dec}, Cut=16, EnvAmt=114, Res=125).",
            "duration_s": 1.85,
            "setup_ccs": [
                *_osc_off_ccs(), {"cc": 15, "val": 16}, {"cc": 16, "val": 125}, {"cc": 17, "val": 114},
                {"cc": 21, "val": 0}, {"cc": 20, "val": vcf_dec}, {"cc": 19, "val": 0}, {"cc": 18, "val": vcf_dec},
                {"cc": 25, "val": 0}, {"cc": 24, "val": vca_dec}, {"cc": 23, "val": 0}, {"cc": 22, "val": 32},
            ],
            "vst_setup_params": {
                "a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": 55.0, "a_resonance": 126.0,
                "a_lpf_env_amount": 102.0, "a_lpf_env_attack": 0.0, "a_lpf_env_decay": r2_vcf_d, "a_lpf_env_sustain": 0.0,
                "a_amp_env_attack": 0.0, "a_amp_env_decay": r2_vca_d, "a_amp_env_sustain": 0.0, "a_amp_env_release": 18.0,
                "a_program_volume": 127.0,
            },
            "events": _phrase_ev([(36, 0.05, 0.28), (36, 0.48, 0.28), (36, 0.91, 0.28), (36, 1.34, 0.32)]),
        })
    for res_cc, r2_res in [(76, 82.0), (88, 96.0)]:
        for dir_tag, att_cc, dec_cc, sus_cc, r2_att, r2_dec, r2_sus in [
            ("up", 52, 64, 127, 15.0, 42.0, 127.0),
            ("down", 0, 52, 0, 0.0, 38.0, 0.0),
        ]:
            cases.append({
                "id": f"w10_acid_chirp_{dir_tag}_res{res_cc:02d}",
                "name": f"Audible-Band Acid Chirp {dir_tag.upper()} C2 Saw Res={res_cc}",
                "category": "swept_cutoff_zap_chirp",
                "description": f"C2 Saw resonant {dir_tag} sweep bounded inside 75 Hz..3.2 kHz (Cut=22, EnvAmt=96, Res={res_cc}).",
                "duration_s": 1.45,
                "setup_ccs": [
                    {"cc": 15, "val": 22}, {"cc": 16, "val": res_cc}, {"cc": 17, "val": 96},
                    {"cc": 21, "val": att_cc}, {"cc": 20, "val": dec_cc}, {"cc": 19, "val": sus_cc},
                ],
                "vst_setup_params": {
                    "a_cutoff": 61.0, "a_resonance": r2_res, "a_lpf_env_amount": 68.0,
                    "a_lpf_env_attack": r2_att, "a_lpf_env_decay": r2_dec, "a_lpf_env_sustain": r2_sus,
                },
                "events": _note_ev(36, 1.20),
            })

    # 3A. Zero-Input VCA Fast-Attack Control-Voltage Feedthrough ("Analog Thump") Tomography
    thump_evs, thump_dur = _staccato_train(36, count=8, note_dur=0.14, period=0.25)
    for att_cc, r2_att in [(0, 0.0), (8, 6.0), (22, 18.0)]:
        cases.append({
            "id": f"w10_vca_cv_thump_zero_in_att{att_cc:02d}",
            "name": f"Zero-Input VCA CV Thump Probe VCA_Att={att_cc}",
            "category": "vca_thump_and_hard_sync",
            "description": f"8x gates with VCOs OFF, Noise OFF, Res=0, Open VCF, VCA Attack={att_cc}, Rel=0 isolating pure VCA CV feedthrough thump.",
            "duration_s": thump_dur,
            "setup_ccs": [*_osc_off_ccs(), {"cc": 15, "val": 127}, {"cc": 16, "val": 0}, {"cc": 25, "val": att_cc}, {"cc": 22, "val": 0}],
            "vst_setup_params": {
                "a_osc_1_shape": "Off", "a_noise": 0.0, "a_cutoff": 164.0, "a_resonance": 0.0,
                "a_amp_env_attack": r2_att, "a_amp_env_release": 0.0, "a_program_volume": 127.0,
            },
            "events": thump_evs,
        })
    cases.append({
        "id": "w10_vca_fast_pluck_c1_tri_att00",
        "name": "Fast 0ms VCA Pluck Sub-Bass C1 Triangle",
        "category": "vca_thump_and_hard_sync",
        "description": "4-hit C1 (32.7 Hz) Triangle bass pluck with 0ms VCA attack + fast decay testing attack punch + CV thump.",
        "duration_s": 1.65,
        "setup_ccs": [
            {"cc": 48, "val": 0}, {"cc": 49, "val": 127},
            {"cc": 25, "val": 0}, {"cc": 24, "val": 38}, {"cc": 23, "val": 0}, {"cc": 22, "val": 20},
        ],
        "vst_setup_params": {
            "a_osc_1_shape": "Triangle", "a_program_volume": 127.0,
            "a_amp_env_attack": 0.0, "a_amp_env_decay": 36.0, "a_amp_env_sustain": 0.0, "a_amp_env_release": 18.0,
        },
        "events": _phrase_ev([(24, 0.05, 0.25), (24, 0.43, 0.25), (24, 0.81, 0.25), (24, 1.19, 0.25)]),
    })

    # 3B. Exact Pitch-Referenced Hard Sync (Solo Slave Pitch Reference + Synced Open & Resonant VCF Pairs!)
    # Measure exact Osc A pitch at CC68=64, CC8=96 (+24 st -> C4) and CC8=112 (+36 st -> C5) without sync, then with sync!
    for cc8_val, approx_r2_note in [(96, "C4"), (112, "C5")]:
        cases.append({
            "id": f"w10_sync_ref_nosync_cc8_{cc8_val:03d}",
            "name": f"Hard-Sync Slave Pitch Reference (Sync OFF) CC8={cc8_val}",
            "category": "vca_thump_and_hard_sync",
            "description": f"Unsynced Osc A Saw at C3 with CC68=64, CC8={cc8_val} to measure exact slave frequency in Hz.",
            "duration_s": 0.90,
            "setup_ccs": [{"cc": 68, "val": 64}, {"cc": 8, "val": cc8_val}, {"cc": 9, "val": 127}, {"cc": 48, "val": 127}],
            "vst_setup_params": {"a_osc_1_freq": approx_r2_note, "a_osc_1_shape": "Sawtooth"},
            "events": _note_ev(48, 0.70),
        })
        for vcf_tag, cut_cc, res_cc, r2_cut, r2_res in [
            ("open", 127, 0, 164.0, 0.0),
            ("cut72_res76", 72, 76, 112.0, 82.0),
            ("cut64_res88", 64, 88, 104.0, 96.0),
        ]:
            cases.append({
                "id": f"w10_sync_on_cc8_{cc8_val:03d}_{vcf_tag}",
                "name": f"Hard Sync Saw CC8={cc8_val} ({vcf_tag})",
                "category": "vca_thump_and_hard_sync",
                "description": f"Osc B C3 master syncing Osc A Saw (CC68=64, CC8={cc8_val}) through {vcf_tag}.",
                "duration_s": 1.15,
                "setup_ccs": [
                    {"cc": 68, "val": 64}, {"cc": 8, "val": cc8_val}, {"cc": 9, "val": 127}, {"cc": 48, "val": 127},
                    {"cc": 69, "val": 64}, {"cc": 11, "val": 64}, {"cc": 12, "val": 0}, {"cc": 51, "val": 127},
                    {"cc": 54, "val": 127}, {"cc": 15, "val": cut_cc}, {"cc": 16, "val": res_cc},
                ],
                "vst_setup_params": {
                    "a_osc_1_freq": approx_r2_note, "a_osc_2_freq": "C2", "a_osc_2_shape": "Sawtooth",
                    "a_osc_sync": True, "a_cutoff": r2_cut, "a_resonance": r2_res,
                },
                "events": _note_ev(48, 0.92),
            })

    return {
        "id": "p800_wave10_hf_q_zap_thump_sync",
        "name": "Pro-800 Wave 10 HF Sub-Hopf GBW Q, Fast Zap/Chirp Swept Energy, VCA CV Thump & Hard-Sync Transients",
        "profile_id": "p800",
        "description": "High-frequency (1..6 kHz) sub-Hopf resonant Q & GBW Hopf shift, VCA-sustained & percussive fast zap-kick/acid-chirp sweeps, zero-input VCA CV thump tomography, and pitch-referenced hard-sync resonant transients.",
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
        build_p800_osc_shapes_pw_sync,
        build_p800_vcf_audiomod_fm,
        build_p800_vcf_dynamics_drive,
        build_p800_unison_spatial_thermal,
        build_p800_hopf_entrainment_lfo,
        build_p800_bus_resonant_chords,
        build_p800_musical_archetypes,
        build_p800_wave3_deep_physics,
        build_p800_wave4_micro_physics,
        build_p800_wave5_musical_ab_reel,
        build_p800_wave6_lfo_pumping_sweeps,
        build_p800_wave7_overdrive_pulse_asymmetry,
        build_p800_wave8_final_ab_verification,
        build_p800_wave9_thermal_polymod_detune_audit,
        build_p800_wave10_hf_q_zap_thump_sync,
        build_r2_alanm_128,
    ]
    for fn in builders:
        suite = fn()
        out_path = SUITES_DIR / f"{suite['id']}.json"
        out_path.write_text(json.dumps(suite, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {out_path} ({len(suite['cases'])} cases)")


if __name__ == "__main__":
    main()
