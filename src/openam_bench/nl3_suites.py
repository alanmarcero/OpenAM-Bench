"""Exhaustive Lead 3 OS v1.20 hardware calibration suite builders (9 suites + 16..24 high-stack pass).

Enforces NL3 Unison ('chorus in disguise', CC 16 / SysEx bit 445) = OFF (0) 100% everywhere,
while testing True Multi-Voice Stack (Chord Memory / Stack, CC 112 + CC 53) from 1 up to all 24 voices,
every parameter/mode/curve/morph/arp variation in the v1.2x manual, and all 256 loaded user patches.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .nl3_syx import build_active_slot_syx, encode_nl3_program, load_nl3_syx_bank

DEFAULT_BANK1_SYX = Path(r"C:\Users\Alan\Development\OpenAM-NL3\presets\Alan_M_NL3_rev3.syx")
DEFAULT_BANK2_SYX = Path(r"C:\Users\Alan\Development\OpenAM-NL3\presets\Alan_M_NL2_for_NL3.syx")


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:24] or "patch"


def _cal_case() -> dict[str, Any]:
    return {
        "id": "cal_init_saw_c4",
        "name": "Calibration: Init Osc 1 Saw C4 (Open Filter, Unison Off)",
        "category": "calibration",
        "description": "Clean-slate Sound Init Osc 1 Saw C4 reference for preamp gain & onset alignment.",
        "is_calibration": True,
        "duration_s": 1.05,
        "analysis_window": [0.10, 0.75],
        "expected_midi_note": 60,
        "setup_sysex": build_active_slot_syx("Cal Init Saw"),
        "events": [{"type": "note", "t": 0.05, "note": 60, "vel": 100, "dur": 0.75}],
    }


def _note_case(
    cid: str,
    name: str,
    category: str,
    desc: str,
    *,
    core: dict[str, int] | None = None,
    morph: dict[str, dict[str, int]] | None = None,
    chord_positions: list[int] | None = None,
    arp_mask: int = 0xFFFF,
    arp_mask_len: int = 16,
    note: int = 60,
    vel: int = 100,
    dur: float = 0.75,
    duration_s: float = 1.05,
    window: list[float] | None = None,
    expected_note: int | None = None,
    setup_ccs: list[dict[str, Any]] | None = None,
    extra_events: list[dict[str, Any]] | None = None,
    anchor_note: int | None = None,
    ext_stack_count: int | None = None,
) -> dict[str, Any]:
    raw_syx = bytearray(
        bytes.fromhex(
            build_active_slot_syx(
                cid[:16],
                core=core,
                morph=morph,
                chord_positions=chord_positions,
                arp_mask=arp_mask,
                arp_mask_len=arp_mask_len,
            )
        )
    )
    if ext_stack_count is not None:
        raw_syx[38] = int(ext_stack_count) & 0x7F
    syx_hex = bytes(raw_syx).hex(" ")
    events = (
        list(extra_events)
        if extra_events is not None
        else [{"type": "note", "t": 0.05, "note": note, "vel": vel, "dur": dur}]
    )
    out: dict[str, Any] = {
        "id": cid,
        "name": name,
        "category": category,
        "description": desc,
        "duration_s": duration_s,
        "analysis_window": window if window is not None else [0.10, round(min(dur - 0.05, duration_s - 0.25), 2)],
        "setup_sysex": syx_hex,
        "events": events,
    }
    if expected_note is not None:
        out["expected_midi_note"] = expected_note
    elif extra_events is None:
        out["expected_midi_note"] = note
    if setup_ccs:
        out["setup_ccs"] = setup_ccs
    if anchor_note is not None:
        out["anchor_note"] = anchor_note
    return out


def build_nl3_osc_waves_suite() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [_cal_case()]

    # 1A. All 6 waveforms on Osc 1 & Osc 2 across C2 (36), C4 (60), C6 (84)
    wave_names = ("saw", "pulse", "tri", "sine", "noise", "dualsine")
    for w_idx, w_name in enumerate(wave_names):
        shape = 127 if w_idx == 4 else (64 if w_idx == 5 else 0)
        for note, n_lbl in ((36, "c2"), (60, "c4"), (84, "c6")):
            if w_idx == 4 and note != 60:
                continue
            exp_n = None if w_idx in (4, 5) else note
            cases.append(
                _note_case(
                    f"o1_w{w_idx}_{w_name}_{n_lbl}",
                    f"Osc 1 {w_name.title()} ({n_lbl.upper()})",
                    "osc_waves",
                    f"Osc 1 wave={w_idx} ({w_name}), shape={shape} at {n_lbl.upper()}.",
                    core={"osc1_wave": w_idx, "osc1_shape": shape, "oscmix": 0},
                    note=note,
                    expected_note=exp_n,
                )
            )
        cases.append(
            _note_case(
                f"o2_w{w_idx}_{w_name}_c4",
                f"Osc 2 {w_name.title()} (C4)",
                "osc_waves",
                f"Osc 2 wave={w_idx} ({w_name}), shape={shape} isolated at OscMix=127.",
                core={"osc2_wave": w_idx, "osc2_shape": shape, "oscmix": 127},
                note=60,
                expected_note=None if w_idx in (4, 5) else 60,
            )
        )

    # 1B. Pulse Width ladder (Shape 0..127)
    for sh in (16, 32, 48, 64, 80, 96, 112, 127):
        cases.append(
            _note_case(
                f"o1_pulse_pw_{sh:03d}",
                f"Osc 1 Pulse Width Shape={sh}",
                "pulse_width",
                f"Pulse width taper and harmonic null measurement at Shape={sh}.",
                core={"osc1_wave": 1, "osc1_shape": sh},
            )
        )

    # 1C. Triangle Peak Clip ladder (Shape 0..127)
    for sh in (24, 48, 64, 80, 96, 112, 127):
        cases.append(
            _note_case(
                f"o1_tri_clip_{sh:03d}",
                f"Osc 1 Triangle Clip Shape={sh}",
                "tri_clip",
                f"Triangle peak-clip saturation harmonics at Shape={sh}.",
                core={"osc1_wave": 2, "osc1_shape": sh},
            )
        )

    # 1D. Sine 1-op Self-Feedback ladder (Shape 0..127)
    for sh in (16, 32, 48, 64, 80, 96, 112, 127):
        cases.append(
            _note_case(
                f"o1_sine_fb_{sh:03d}",
                f"Osc 1 Sine Self-FB Shape={sh}",
                "sine_fb",
                f"1-operator Sine self-feedback index curve at Shape={sh}.",
                core={"osc1_wave": 3, "osc1_shape": sh},
            )
        )

    # 1E. Osc 1 Noise 12 dB LPF ladder
    for sh in (0, 24, 48, 64, 80, 96, 112):
        cases.append(
            _note_case(
                f"o1_noise_lpf_{sh:03d}",
                f"Osc 1 Noise Color Shape={sh}",
                "noise_filter",
                f"Osc 1 12 dB lowpass noise color cutoff at Shape={sh}.",
                core={"osc1_wave": 4, "osc1_shape": sh},
                expected_note=None,
            )
        )

    # 1F. Osc 2 Noise Multimode SVF (LP -> BP -> HP, Freq, Res)
    for nt, lbl in ((0, "lp"), (32, "lpbp"), (64, "bp"), (96, "bphp"), (127, "hp")):
        cases.append(
            _note_case(
                f"o2_noise_type_{nt:03d}_{lbl}",
                f"Osc 2 Noise Type={nt} ({lbl.upper()})",
                "noise_filter",
                f"Osc 2 multimode noise SVF morph at Type={nt}, Freq=78, Res=80.",
                core={"osc2_wave": 4, "oscmix": 127, "osc2_noise_type": nt, "osc2_noise_freq": 78, "osc2_shape": 80},
                expected_note=None,
            )
        )
    for nf in (30, 58, 92, 118):
        cases.append(
            _note_case(
                f"o2_noise_bp_freq_{nf:03d}",
                f"Osc 2 Noise BP Freq={nf}",
                "noise_filter",
                f"Osc 2 bandpass noise cutoff at Freq={nf}, Res=96.",
                core={"osc2_wave": 4, "oscmix": 127, "osc2_noise_type": 64, "osc2_noise_freq": nf, "osc2_shape": 96},
                expected_note=None,
            )
        )
    for nr in (0, 48, 96, 127):
        cases.append(
            _note_case(
                f"o2_noise_bp_res_{nr:03d}",
                f"Osc 2 Noise BP Res={nr}",
                "noise_filter",
                f"Osc 2 bandpass noise SVF Q at Shape(Res)={nr}.",
                core={"osc2_wave": 4, "oscmix": 127, "osc2_noise_type": 64, "osc2_noise_freq": 78, "osc2_shape": nr},
                expected_note=None,
            )
        )

    # 1G. Dual Sine Additive & Carrier/Modulator Semi/Partial quantization
    for sh in (0, 48, 96, 127):
        cases.append(
            _note_case(
                f"o1_dualsine_add_{sh:03d}",
                f"Osc 1 Dual Sine Additive Shape={sh}",
                "dual_sine",
                f"Osc 1 additive 1A + 1B (+12 st) balance at Shape={sh}.",
                core={"osc1_wave": 5, "osc1_sync": 0, "osc1_shape": sh},
                expected_note=None,
            )
        )
    for car in (0, 51, 52, 115):
        cases.append(
            _note_case(
                f"o2_dualsine_car_part_{car:03d}",
                f"Osc 2 Dual Sine Carrier Partial={car}",
                "dual_sine",
                f"Verifies Osc 2 Dual Sine Carrier Partial boundary at val={car} (51->3 vs 52->4).",
                core={"osc2_wave": 5, "oscmix": 127, "osc2_partial": 1, "osc2_carrier": car, "osc2_shape": 0},
                expected_note=None,
            )
        )
    for mp in (0, 34, 62, 127):
        cases.append(
            _note_case(
                f"o2_dualsine_mod_semi_{mp:03d}",
                f"Osc 2 Dual Sine Mod Semi={mp}",
                "dual_sine",
                f"Osc 2 Dual Sine modulator 2B semitone offset at val={mp} (-19..+99 st).",
                core={"osc2_wave": 5, "oscmix": 127, "osc2_mod_pitch": mp, "osc2_shape": 127},
                expected_note=None,
            )
        )

    # 1H. Osc 2 Coarse (incl. 0 = -63 vs -64 st), Fine deadband, & Partial Subharmonics (v=0..25..60)
    for crs, note_in in ((0, 96), (40, 60), (52, 60), (71, 60), (76, 60), (127, 36)):
        cases.append(
            _note_case(
                f"o2_coarse_{crs:03d}",
                f"Osc 2 Coarse={crs} (Note {note_in})",
                "osc2_pitch",
                f"Osc 2 semitone coarse tuning at val={crs} (val=0 resolves -63 vs -64 st).",
                core={"osc2_wave": 3, "oscmix": 127, "osc2_coarse": crs},
                note=note_in,
                expected_note=None,
            )
        )
    for fn in (0, 32, 63, 64, 65, 96, 127):
        cases.append(
            _note_case(
                f"o2_fine_beat_{fn:03d}",
                f"Osc 2 Fine={fn} Beating vs Osc 1",
                "osc2_pitch",
                f"Osc 1 + Osc 2 Sine beating measures sub-cent fine tuning & deadband around 64 (Fine={fn}).",
                core={"osc1_wave": 3, "osc2_wave": 3, "oscmix": 64, "osc2_fine": fn},
                dur=1.15,
                duration_s=1.40,
            )
        )
    for pv in (0, 2, 5, 8, 11, 16, 19, 22, 24, 25, 26, 30, 43, 60):
        cases.append(
            _note_case(
                f"o2_partial_sub_{pv:03d}",
                f"Osc 2 Partial No. val={pv} (Note C5)",
                "osc2_partial",
                f"Hardware ground-truth subharmonic/harmonic ratio for Osc 2 Partial val={pv} on Sine C5.",
                core={"osc2_wave": 3, "oscmix": 127, "osc2_partial": 1, "osc2_coarse": pv},
                note=72,
                expected_note=None,
            )
        )

    # 1I. Osc 2 KBT Off Hz (Standard Saw + Dual Sine)
    for crs, note_in in ((36, 48), (69, 60), (69, 84), (100, 60)):
        cases.append(
            _note_case(
                f"o2_kbtoff_c{crs:03d}_n{note_in}",
                f"Osc 2 KBT Off Coarse={crs} Note={note_in}",
                "osc2_kbtoff",
                f"Fixed-Hz Osc 2 pitch with KBT Off at Coarse={crs}, Note={note_in}.",
                core={"osc2_wave": 0, "oscmix": 127, "osc2_kbt_off": 1, "osc2_coarse": crs},
                note=note_in,
                expected_note=None,
            )
        )
    for note_in in (36, 84):
        cases.append(
            _note_case(
                f"o2_kbtoff_dualsine_n{note_in}",
                f"Osc 2 KBT Off + Dual Sine Note={note_in}",
                "osc2_kbtoff",
                f"Proves whether Dual Sine 2B tracks fixed 2A Hz or keyboard when KBT Off=1 (Note={note_in}).",
                core={"osc2_wave": 5, "oscmix": 127, "osc2_kbt_off": 1, "osc2_coarse": 69, "osc2_shape": 127, "osc2_mod_pitch": 33},
                note=note_in,
                expected_note=None,
            )
        )

    # 1J. Osc Mix Crossfade law
    for mx in (0, 32, 64, 96, 127):
        cases.append(
            _note_case(
                f"oscmix_xfade_{mx:03d}",
                f"Osc Mix Crossfade={mx}",
                "osc_mix",
                f"Osc 1 Saw C4 + Osc 2 Sine C5 (+12 st) RMS balance at OscMix={mx}.",
                core={"osc1_wave": 0, "osc2_wave": 3, "osc2_coarse": 76, "oscmix": mx},
                expected_note=None,
            )
        )

    return {
        "id": "nl3_osc_waves",
        "name": "Lead 3 Suite 1 — Oscillators, Waveforms, Shape, Partials & Mix (Unison Off)",
        "profile_id": "nl3",
        "description": "Exhaustive calibration of Osc 1 & 2 waveforms, PW, Tri clip, Sine FB, Noise filters, Dual Sine, Partial subharmonics, KBT Off, and Mix.",
        "cases": cases,
    }


def build_nl3_osc_sync_fm_suite() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [_cal_case()]

    # 2A. Hard Sync (Waves 0..3 & Sync Tune ladder 0..127)
    for w_idx, w_name in enumerate(("saw", "pulse", "tri", "sine")):
        cases.append(
            _note_case(
                f"o1_sync_{w_name}_t64",
                f"Osc 1 Hard Sync {w_name.title()} Tune=64",
                "hard_sync",
                f"Osc 1 internal hard sync on {w_name} at SyncTune=64 (C3).",
                core={"osc1_wave": w_idx, "osc1_sync": 1, "osc1_sync_tune": 64},
                note=48,
            )
        )
    for st in (0, 16, 32, 48, 80, 96, 112, 127):
        cases.append(
            _note_case(
                f"o1_sync_saw_t{st:03d}",
                f"Osc 1 Hard Sync Saw Tune={st}",
                "hard_sync",
                f"Osc 1 hard-sync slave pitch ceiling fit at SyncTune={st} (C3).",
                core={"osc1_wave": 0, "osc1_sync": 1, "osc1_sync_tune": st},
                note=48,
            )
        )
    cases.append(
        _note_case(
            "o2_sync_saw_t72",
            "Osc 2 Hard Sync Saw Tune=72",
            "hard_sync",
            "Osc 2 independent internal hard sync at SyncTune=72.",
            core={"osc2_wave": 0, "osc2_sync": 1, "osc2_sync_tune": 72, "oscmix": 127},
            note=48,
        )
    )

    # 2B. Synced Noise Formant
    for sd in (0, 1, 15, 30, 31, 64, 96, 127):
        cases.append(
            _note_case(
                f"o1_sync_noise_s{sd:03d}",
                f"Osc 1 Synced Noise Seed={sd} (C4)",
                "synced_noise",
                f"Synced LFSR periodic noise formant spectrum at Seed={sd}.",
                core={"osc1_wave": 4, "osc1_sync": 1, "osc1_noise_seed": sd},
                note=60,
            )
        )
    for note_in, n_lbl in ((36, "c2"), (48, "c3"), (72, "c5")):
        cases.append(
            _note_case(
                f"o1_sync_noise_s030_{n_lbl}",
                f"Osc 1 Synced Noise Seed=30 ({n_lbl.upper()})",
                "synced_noise",
                f"Verifies static formant envelope across pitch {n_lbl.upper()} (clock rate proof).",
                core={"osc1_wave": 4, "osc1_sync": 1, "osc1_noise_seed": 30},
                note=note_in,
            )
        )

    # 2C. Dual Sine 2-Op FM index ladders
    for fm in (16, 32, 48, 64, 80, 96, 112, 127):
        cases.append(
            _note_case(
                f"o1_dualsine_fm_{fm:03d}",
                f"Osc 1 Dual Sine 2-Op FM={fm}",
                "dual_sine_fm",
                f"Osc 1 1B(+12st)->1A Bessel sideband index fit at FM={fm}.",
                core={"osc1_wave": 5, "osc1_sync": 1, "osc1_fm_amt": fm},
            )
        )
    for fm in (32, 64, 96, 127):
        cases.append(
            _note_case(
                f"o2_dualsine_fm11_{fm:03d}",
                f"Osc 2 Dual Sine 1:1 FM={fm}",
                "dual_sine_fm",
                f"Osc 2 2B->2A 1:1 Bessel sideband index fit at FM={fm}.",
                core={"osc2_wave": 5, "osc2_sync": 1, "oscmix": 127, "osc2_partial": 1, "osc2_carrier": 20, "osc2_mod_pitch": 26, "osc2_fm_amt": fm},
            )
        )

    # 2D. All 7 Manual p. 74 2/3/4-Op FM Algorithms
    alg_defs = [
        ("alg1_par_2op", "FM Alg 1: Parallel 2-Op + 2-Op", {"osc1_wave": 5, "osc1_sync": 1, "osc1_fm_amt": 64, "osc2_wave": 5, "osc2_sync": 1, "osc2_fm_amt": 72, "oscmix": 64, "oscmod_type": 4, "oscmod_amt": 0}),
        ("alg2_4op_tap", "FM Alg 2: 4-Op Y + Osc 2 Tap", {"osc1_wave": 5, "osc1_sync": 1, "osc1_fm_amt": 56, "osc2_wave": 5, "osc2_sync": 1, "osc2_fm_amt": 68, "oscmix": 64, "oscmod_type": 4, "oscmod_amt": 72}),
        ("alg3_pure_4op", "FM Alg 3: Pure 4-Op Y-Branch", {"osc1_wave": 5, "osc1_sync": 1, "osc1_fm_amt": 60, "osc2_wave": 5, "osc2_sync": 1, "osc2_fm_amt": 72, "oscmix": 0, "oscmod_type": 4, "oscmod_amt": 80}),
        ("alg4_3mod_1car", "FM Alg 4: 3 Parallel Mods -> 1A", {"osc1_wave": 5, "osc1_sync": 1, "osc1_fm_amt": 56, "osc2_wave": 5, "osc2_sync": 0, "osc2_shape": 100, "oscmix": 0, "oscmod_type": 4, "oscmod_amt": 76}),
        ("alg5_3op_add1b", "FM Alg 5: 3-Op Serial + 1B Additive", {"osc1_wave": 5, "osc1_sync": 0, "osc1_shape": 80, "osc2_wave": 5, "osc2_sync": 1, "osc2_fm_amt": 70, "oscmix": 0, "oscmod_type": 4, "oscmod_amt": 76}),
        ("alg6_car_fb_3op", "FM Alg 6: Carrier Self-FB + 2-Op Mod", {"osc1_wave": 3, "osc1_sync": 0, "osc1_shape": 72, "osc2_wave": 5, "osc2_sync": 1, "osc2_fm_amt": 68, "oscmix": 0, "oscmod_type": 4, "oscmod_amt": 76}),
        ("alg7_mod_fb_3op", "FM Alg 7: 2-Op Osc1 + Self-FB Osc2 Mod", {"osc1_wave": 5, "osc1_sync": 1, "osc1_fm_amt": 52, "osc2_wave": 3, "osc2_sync": 0, "osc2_shape": 84, "oscmix": 0, "oscmod_type": 4, "oscmod_amt": 76}),
    ]
    for cid, title, cdict in alg_defs:
        cases.append(_note_case(f"fm_{cid}", title, "fm_algorithms", f"Manual p. 74 {title}.", core=cdict))

    # 2E. OscMod FM (Linear FM, type=3)
    for amt in (16, 32, 64, 96, 127):
        cases.append(
            _note_case(
                f"oscmod_lfm_{amt:03d}_c4",
                f"OscMod Linear FM Amt={amt} (C4)",
                "oscmod_lfm",
                f"Linear FM Hz deviation fit (Sine->Sine 1:1) at Amt={amt}, C4.",
                core={"osc1_wave": 3, "osc2_wave": 3, "oscmod_type": 3, "oscmod_amt": amt},
            )
        )
    for note_in, n_lbl in ((36, "c2"), (72, "c5")):
        cases.append(
            _note_case(
                f"oscmod_lfm_064_{n_lbl}",
                f"OscMod Linear FM Amt=64 ({n_lbl.upper()})",
                "oscmod_lfm",
                f"Linear FM octave bandwidth narrowing check at {n_lbl.upper()}.",
                core={"osc1_wave": 3, "osc2_wave": 3, "oscmod_type": 3, "oscmod_amt": 64},
                note=note_in,
            )
        )
    cases.append(
        _note_case(
            "oscmod_lfm_sync_saw",
            "Osc 1 Hard Sync + Linear FM",
            "oscmod_lfm",
            "Proves whether Linear FM modulates master, slave, or both under Osc 1 Hard Sync.",
            core={"osc1_wave": 0, "osc1_sync": 1, "osc1_sync_tune": 48, "osc2_wave": 3, "oscmod_type": 3, "oscmod_amt": 64},
        )
    )

    # 2F. OscMod DFM (Phase Mod, type=4)
    for amt in (16, 32, 64, 96, 127):
        cases.append(
            _note_case(
                f"oscmod_dfm_{amt:03d}_c4",
                f"OscMod DFM Phase Mod Amt={amt} (C4)",
                "oscmod_dfm",
                f"Differential FM phase-mod index fit (Sine->Sine 1:1) at Amt={amt}.",
                core={"osc1_wave": 3, "osc2_wave": 3, "oscmod_type": 4, "oscmod_amt": amt},
            )
        )
    for note_in, n_lbl in ((36, "c2"), (72, "c5")):
        cases.append(
            _note_case(
                f"oscmod_dfm_064_{n_lbl}",
                f"OscMod DFM Amt=64 ({n_lbl.upper()})",
                "oscmod_dfm",
                f"Confirms pitch-invariant DFM Bessel sideband ratios at {n_lbl.upper()}.",
                core={"osc1_wave": 3, "osc2_wave": 3, "oscmod_type": 4, "oscmod_amt": 64},
                note=note_in,
            )
        )

    # 2G. OscMod RM (AM -> Balanced RM, type=5)
    for amt in (16, 32, 63, 64, 65, 96, 127):
        cases.append(
            _note_case(
                f"oscmod_rm_{amt:03d}",
                f"OscMod AM/RM Amt={amt}",
                "oscmod_rm",
                f"Sine C4 x Sine +7 st AM (0..64) -> RM (64..127) carrier suppression at Amt={amt}.",
                core={"osc1_wave": 3, "osc2_wave": 3, "osc2_coarse": 71, "oscmod_type": 5, "oscmod_amt": amt},
                expected_note=None,
            )
        )

    # 2H. OscMod FILT (Filter FM, type=2)
    for amt in (24, 48, 72, 96, 127):
        cases.append(
            _note_case(
                f"oscmod_filt_lp24_{amt:03d}",
                f"OscMod Filter FM LP24 Amt={amt}",
                "oscmod_filt",
                f"Audio-rate Osc 2 Sine -> Filter 1 LP24 (Freq=64, Res=85) at Amt={amt}.",
                core={"osc1_wave": 0, "osc2_wave": 3, "oscmod_type": 2, "oscmod_amt": amt, "filt_freq1": 64, "filt_res": 85},
            )
        )

    # 2I. OscMod DM (Distortion Mod, type=0)
    for amt in (0, 32, 52, 64, 76, 96, 127):
        cases.append(
            _note_case(
                f"oscmod_dm_sine_{amt:03d}",
                f"OscMod DM Sine Amt={amt}",
                "oscmod_dm",
                f"Distortion Modulation hidden-oscillator pitch & saturation curve at Amt={amt} (0=bypass check).",
                core={"osc1_wave": 3, "oscmod_type": 0, "oscmod_amt": amt},
                expected_note=None if amt > 0 else 60,
            )
        )

    # 2J. OscMod DIST (Pre-Filter Overdrive, type=1)
    for amt in (16, 32, 64, 96, 127):
        cases.append(
            _note_case(
                f"oscmod_dist_sine_{amt:03d}",
                f"OscMod DIST Sine Amt={amt}",
                "oscmod_dist",
                f"Pre-filter oscillator overdrive transfer curve on Sine C4 at Amt={amt}.",
                core={"osc1_wave": 3, "oscmod_type": 1, "oscmod_amt": amt},
            )
        )

    # 2K. 4-Way Noise3 x Osc2Byp Routing Matrix
    cases.extend([
        _note_case(
            "route_noise3_plus_dfm",
            "Routing: Noise3 Mix + Osc 2 Feeding DFM",
            "osc_routing",
            "Verifies Noise3 replaces Osc 2 in mixer while Osc 2 still modulates Osc 1 DFM.",
            core={"osc1_wave": 3, "osc2_wave": 3, "osc2_coarse": 76, "oscmod_type": 4, "oscmod_amt": 72, "oscmix": 64, "oscmix_noise": 1},
        ),
        _note_case(
            "route_osc2byp_filt_closed",
            "Routing: Osc2Byp with Filter Closed (Freq1=0)",
            "osc_routing",
            "Filter closed mutes Osc 1 while Osc 2 Sine (+12 st) bypasses filter cleanly to Amp.",
            core={"osc1_wave": 0, "osc2_wave": 3, "osc2_coarse": 76, "oscmix": 64, "filt_bypass": 1, "filt_freq1": 0},
            expected_note=72,
        ),
        _note_case(
            "route_osc2byp_with_dist",
            "Routing: Osc2Byp + OscMod DIST=100",
            "osc_routing",
            "Proves whether post-mix DIST hits Osc 2's filter-bypassed branch.",
            core={"osc1_wave": 3, "osc2_wave": 3, "osc2_coarse": 76, "oscmix": 64, "filt_bypass": 1, "filt_freq1": 0, "oscmod_type": 1, "oscmod_amt": 100},
            expected_note=72,
        ),
        _note_case(
            "route_noise3_only_byp",
            "Routing: Noise3 + Osc2Byp (White Noise Bypassing Closed Filter)",
            "osc_routing",
            "Both Noise3=1 and FiltBypass=1 routes uncolored white noise straight around closed filter.",
            core={"osc1_wave": 0, "oscmix": 64, "oscmix_noise": 1, "filt_bypass": 1, "filt_freq1": 0},
            expected_note=None,
        ),
    ])

    return {
        "id": "nl3_osc_sync_fm",
        "name": "Lead 3 Suite 2 — Hard Sync, Synced Noise, 2/4-Op FM & All 6 OscMod Modes (Unison Off)",
        "profile_id": "nl3",
        "description": "Exhaustive calibration of Hard Sync, Synced Noise, Dual Sine FM, 7 FM topologies, LFM/DFM/RM/FILT/DM/DIST, and Noise3/Osc2Byp routing.",
        "cases": cases,
    }


def build_nl3_filters_suite() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [_cal_case()]

    # 3A. LP 24 Cutoff Frequency Ladder (Saw & White Noise)
    for fc in (20, 36, 48, 61, 75, 90, 105, 118, 127):
        cases.append(
            _note_case(
                f"flt_lp24_cut_{fc:03d}",
                f"Single LP 24 dB Cutoff={fc} (Res=0)",
                "filter_cutoff",
                f"1.0 st/step cutoff mapping & roll-off slope on Saw C3 at Freq1={fc}.",
                core={"filt_mode": 0, "filt1_type": 0, "filt1_slope": 2, "filt_freq1": fc, "filt_res": 0},
                note=48,
            )
        )

    # 3B. Single LP x 3 Slopes (6, 12, 24 dB) x Resonance
    for sl_idx, sl_lbl in ((0, "6db"), (1, "12db"), (2, "24db")):
        res_vals = (0, 64, 120) if sl_idx == 0 else (0, 40, 72, 96, 114, 127)
        for res in res_vals:
            cases.append(
                _note_case(
                    f"flt_lp_{sl_lbl}_r{res:03d}",
                    f"Single LP {sl_lbl.upper()} Freq=68 Res={res}",
                    "filter_lp",
                    f"Single LP {sl_lbl} passband gain, Q, and self-oscillation check at Res={res}.",
                    core={"filt_mode": 0, "filt1_type": 0, "filt1_slope": sl_idx, "filt_freq1": 68, "filt_res": res},
                    note=48,
                    expected_note=None if res >= 114 else 48,
                )
            )

    # 3C. Single HP x 3 Slopes x Resonance
    for sl_idx, sl_lbl in ((0, "6db"), (1, "12db"), (2, "24db")):
        for res in (0, 64, 112):
            cases.append(
                _note_case(
                    f"flt_hp_{sl_lbl}_r{res:03d}",
                    f"Single HP {sl_lbl.upper()} Freq=68 Res={res}",
                    "filter_hp",
                    f"Single HP {sl_lbl} slope and resonance behavior at Freq1=68, Res={res}.",
                    core={"filt_mode": 0, "filt1_type": 1, "filt1_slope": sl_idx, "filt_freq1": 68, "filt_res": res},
                    note=48,
                )
            )

    # 3D. Single BP (incl. 6 dB Parametric Peak EQ!) x 3 Slopes
    for res in (0, 32, 64, 96, 127):
        cases.append(
            _note_case(
                f"flt_bp_6db_peq_r{res:03d}",
                f"Single BP 6 dB Peak EQ Freq=72 Res={res}",
                "filter_bp",
                f"Manual p. 80 BP 6 dB unity passband + resonant peak boost at Res={res}.",
                core={"filt_mode": 0, "filt1_type": 2, "filt1_slope": 0, "filt_freq1": 72, "filt_res": res},
                note=48,
            )
        )
    for sl_idx, sl_lbl in ((1, "12db"), (2, "24db")):
        for res in (0, 64, 112):
            cases.append(
                _note_case(
                    f"flt_bp_{sl_lbl}_r{res:03d}",
                    f"Single BP {sl_lbl.upper()} Freq=72 Res={res}",
                    "filter_bp",
                    f"Single BP {sl_lbl} Q and passband compensation at Res={res}.",
                    core={"filt_mode": 0, "filt1_type": 2, "filt1_slope": sl_idx, "filt_freq1": 72, "filt_res": res},
                    note=48,
                )
            )

    # 3E. Single BR (Band Reject / Notch)
    for res in (0, 48, 96, 127):
        cases.append(
            _note_case(
                f"flt_br_notch_r{res:03d}",
                f"Single BR Notch Freq=72 Res={res}",
                "filter_br",
                f"Band-reject notch width narrowing at Freq1=72, Res={res}.",
                core={"filt_mode": 0, "filt1_type": 3, "filt1_slope": 2, "filt_freq1": 72, "filt_res": res},
                note=48,
            )
        )

    # 3F. Single CLASSIC 4-Pole Transistor Ladder
    for fc in (52, 72):
        for res in (0, 56, 88, 114, 127):
            cases.append(
                _note_case(
                    f"flt_classic_f{fc:03d}_r{res:03d}",
                    f"Single Classic Ladder Freq={fc} Res={res}",
                    "filter_classic",
                    f"Classic 4-pole ladder stagger, bass thinning, saturation & self-oscillation (Freq={fc}, Res={res}).",
                    core={"filt_mode": 0, "filt1_type": 4, "filt_freq1": fc, "filt_res": res},
                    note=48,
                    expected_note=None if res >= 114 else 48,
                )
            )

    # 3G. Single DIST LP (Distortion Lowpass)
    for dist in (0, 24, 48, 72, 96, 112, 127):
        cases.append(
            _note_case(
                f"flt_distlp_d{dist:03d}_r056",
                f"Single Dist LP Drive={dist} Res=56",
                "filter_dist_lp",
                f"Dist LP pre/in-loop/post drive harmonics & gain at Dist={dist}, Freq1=68, Res=56.",
                core={"filt_mode": 0, "filt1_type": 5, "filt_freq1": 68, "filt_res": 56, "filt_dist": dist},
                note=48,
            )
        )
    for res in (0, 96, 120):
        cases.append(
            _note_case(
                f"flt_distlp_d088_r{res:03d}",
                f"Single Dist LP Drive=88 Res={res}",
                "filter_dist_lp",
                f"Dist LP resonance-drive interaction at Dist=88, Res={res}.",
                core={"filt_mode": 0, "filt1_type": 5, "filt_freq1": 68, "filt_res": res, "filt_dist": 88},
                note=48,
            )
        )

    # 3H. All 6 Multi Filter Modes (LP-BP, LP-HP, HP-LP, BP-BP, Multi Peak, Multi Notch)
    multi_cases = [
        ("m0_lpbp_r00", "Multi LP-BP Parallel F1=52 F2=86 Res=0", {"filt_mode": 1, "filt2_type": 0, "filt_freq1": 52, "filt_freq2": 86, "filt_res": 0}),
        ("m0_lpbp_r84", "Multi LP-BP Parallel F1=52 F2=86 Res=84", {"filt_mode": 1, "filt2_type": 0, "filt_freq1": 52, "filt_freq2": 86, "filt_res": 84}),
        ("m1_lphp_notch", "Multi LP-HP Parallel Notch F1=50 F2=88 Res=80", {"filt_mode": 1, "filt2_type": 1, "filt_freq1": 50, "filt_freq2": 88, "filt_res": 80}),
        ("m1_lphp_overlap", "Multi LP-HP Parallel Overlap F1=88 F2=50 Res=80", {"filt_mode": 1, "filt2_type": 1, "filt_freq1": 88, "filt_freq2": 50, "filt_res": 80}),
        ("m2_hplp_pass", "Multi HP-LP Serial Passband F1=48 F2=88 Res=72", {"filt_mode": 1, "filt2_type": 2, "filt_freq1": 48, "filt_freq2": 88, "filt_res": 72}),
        ("m2_hplp_cross", "Multi HP-LP Serial Crossover F1=82 F2=58 Res=40", {"filt_mode": 1, "filt2_type": 2, "filt_freq1": 82, "filt_freq2": 58, "filt_res": 40}),
        ("m3_bpbp_formant", "Multi BP-BP Dual Formant F1=58 F2=86 Res=88", {"filt_mode": 1, "filt2_type": 3, "filt_freq1": 58, "filt_freq2": 86, "filt_res": 88}),
    ]
    for cid, title, cdict in multi_cases:
        cases.append(_note_case(f"flt_{cid}", title, "filter_multi", f"Multi filter topology & parallel sum gain check: {title}.", core=cdict, note=48))

    for mtype, mlbl in ((4, "mpeak"), (5, "mnotch")):
        for sp in (0, 32, 64, 96, 127):
            cases.append(
                _note_case(
                    f"flt_{mlbl}_sp{sp:03d}_r088",
                    f"Multi {mlbl.title()} Spread(F2)={sp} Res=88",
                    "filter_multi_phaser",
                    f"6-pole triple peak/notch frequency spread ratio fit at F1=70, F2={sp}, Res=88.",
                    core={"filt_mode": 1, "filt2_type": mtype, "filt_freq1": 70, "filt_freq2": sp, "filt_res": 88},
                    note=48,
                )
            )

    # 3I. Filter KB Track Pivot (C1..C5 + Octave Shift) & Flt2 Env
    for note_in, n_lbl in ((24, "c1"), (36, "c2"), (48, "c3"), (60, "c4"), (72, "c5")):
        cases.append(
            _note_case(
                f"flt_kbt_pivot_{n_lbl}",
                f"Filter KBT=On Pivot Probe ({n_lbl.upper()})",
                "filter_kbt",
                f"High-res LP24 (Freq1=64, Res=105, KBT=1) on Noise resolves exact KBT pivot note ({n_lbl.upper()}).",
                core={"osc1_wave": 4, "osc1_shape": 127, "filt_freq1": 64, "filt_res": 105, "filt1_kbt": 1},
                note=note_in,
                expected_note=None,
            )
        )
    cases.extend([
        _note_case(
            "flt2_env_off_multi",
            "Multi LP-BP with Flt2 Env=Off",
            "filter_env2",
            "FEnv sweeps Freq1 only while Freq2 stays fixed.",
            core={"filt_mode": 1, "filt2_type": 0, "filt_freq1": 36, "filt_freq2": 92, "filt_res": 75, "filt2_env": 0, "fenv_amt": 108, "fenv_dec": 52, "fenv_sus": 0},
            note=48,
        ),
        _note_case(
            "flt2_env_on_multi",
            "Multi LP-BP with Flt2 Env=On",
            "filter_env2",
            "FEnv sweeps both Freq1 and Freq2 together.",
            core={"filt_mode": 1, "filt2_type": 0, "filt_freq1": 36, "filt_freq2": 56, "filt_res": 75, "filt2_env": 1, "fenv_amt": 108, "fenv_dec": 52, "fenv_sus": 0},
            note=48,
        ),
        # 3J. Dynamic CC 74 cutoff sweep
        _note_case(
            "flt_lp24_cc74_sweep",
            "Dynamic CC 74 Cutoff Sweep (18 -> 118)",
            "filter_sweep",
            "Continuous CC 74 sweep on resonant LP24 verifies parameter smoothing.",
            core={"filt_freq1": 18, "filt_res": 78},
            dur=1.40,
            duration_s=1.65,
            extra_events=[
                {"type": "note", "t": 0.05, "note": 48, "vel": 100, "dur": 1.35},
                {"type": "cc_ramp", "t": 0.12, "t_end": 1.25, "cc": 74, "start": 18, "end": 118, "steps": 48},
            ],
            expected_note=48,
        ),
    ])

    return {
        "id": "nl3_filters",
        "name": "Lead 3 Suite 3 — All 12 Filter Modes, Slopes, Classic, Dist LP, Multi & KBT (Unison Off)",
        "profile_id": "nl3",
        "description": "Exhaustive calibration of all 6 Single + 6 Multi filter modes, 3 slopes, resonance/self-oscillation, Classic ladder, Dist LP, KBT pivot, and Flt2 Env.",
        "cases": cases,
    }


def build_nl3_envs_amp_suite() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [_cal_case()]

    # 4A. Amp Envelope Attack, Decay, Release timing ladders (incl. Release=127 Inf)
    for atk in (18, 36, 54, 72, 86):
        dur = 1.65 if atk >= 72 else 1.05
        cases.append(
            _note_case(
                f"aenv_atk_lin_{atk:03d}",
                f"Amp Env Linear Attack={atk}",
                "amp_env",
                f"Linear Amp Attack time & slope at Attack={atk}.",
                core={"aenv_atk": atk, "aenv_exp_atk": 0, "aenv_sus": 127},
                dur=dur,
                duration_s=dur + 0.30,
                window=[0.02, round(dur - 0.05, 2)],
            )
        )
    for exp_flag, lbl in ((1, "aenv"), (2, "fenv")):
        for atk in (54, 72):
            cdict = (
                {"aenv_atk": atk, "aenv_exp_atk": 1, "aenv_sus": 127}
                if exp_flag == 1
                else {"filt_freq1": 28, "fenv_amt": 112, "fenv_atk": atk, "fenv_exp_atk": 1, "fenv_sus": 127}
            )
            cases.append(
                _note_case(
                    f"{lbl}_atk_exp_{atk:03d}",
                    f"{lbl.upper()} Exponential Attack={atk}",
                    "exp_attack",
                    f"Concave-upward exponential attack curvature fit ({lbl}, Attack={atk}).",
                    core=cdict,
                    dur=1.40,
                    duration_s=1.70,
                    window=[0.02, 1.35],
                )
            )
    for dec in (18, 36, 54, 72):
        dur = 1.65 if dec >= 72 else 1.10
        cases.append(
            _note_case(
                f"aenv_dec_{dec:03d}",
                f"Amp Env Decay={dec} (Sus=0)",
                "amp_env",
                f"Exponential Amp Decay time constant (-60 dB vs -48 dB fit) at Decay={dec}.",
                core={"aenv_atk": 0, "aenv_dec": dec, "aenv_sus": 0},
                dur=dur,
                duration_s=dur + 0.25,
                window=[0.02, round(dur - 0.05, 2)],
            )
        )
    for rel in (0, 24, 48, 68, 127):
        cases.append(
            _note_case(
                f"aenv_rel_{rel:03d}",
                f"Amp Env Release={rel}",
                "amp_env",
                f"Amp Release tail curve at Release={rel} (127=Infinite hold until explicit cleanup).",
                core={"aenv_atk": 0, "aenv_sus": 127, "aenv_rel": rel},
                dur=0.35,
                duration_s=1.55,
                window=[0.05, 1.35],
            )
        )

    # 4C. Sustain Taper Ladder (Amp & Filter)
    for sus in (16, 32, 48, 64, 80, 96, 112):
        cases.append(
            _note_case(
                f"aenv_sus_taper_{sus:03d}",
                f"Amp Env Sustain Taper={sus}",
                "sustain_taper",
                f"Exact hardware dB attenuation at Amp Sustain={sus} (after fast Decay=15).",
                core={"aenv_atk": 0, "aenv_dec": 15, "aenv_sus": sus},
                window=[0.30, 0.75],
            )
        )
    for fsus in (32, 64, 96):
        cases.append(
            _note_case(
                f"fenv_sus_taper_{fsus:03d}",
                f"Filter Env Sustain Taper={fsus}",
                "sustain_taper",
                f"Exact Filter Env sustain plateau cutoff at FEnv Sus={fsus}.",
                core={"filt_freq1": 24, "filt_res": 72, "fenv_amt": 100, "fenv_atk": 0, "fenv_dec": 15, "fenv_sus": fsus},
                window=[0.30, 0.75],
            )
        )

    # 4D. Output Level (CC 71), Channel Volume (CC 7), & Left-Channel Pan Law (CC 10)
    for lvl in (20, 40, 64, 80, 100, 114, 127):
        cases.append(
            _note_case(
                f"amp_out_lvl_{lvl:03d}",
                f"Program Output Level={lvl}",
                "gain_pan",
                f"Hardware program Output Level (CC 71) gain taper at val={lvl}.",
                core={"output_lvl": lvl},
            )
        )
    for pan in (0, 16, 32, 48, 64, 80, 96, 112, 127):
        cases.append(
            _note_case(
                f"amp_cc10_pan_{pan:03d}",
                f"MIDI CC 10 Pan={pan} (Left Channel Gain)",
                "gain_pan",
                f"Left output (OUT A) pan attenuation/boost curve at CC 10 = {pan}.",
                setup_ccs=[{"cc": 10, "val": pan, "name": f"Pan={pan}"}],
                expected_note=None if pan >= 120 else 60,
            )
        )

    # 4E. Filter Env Polarity (Unipolar Invert) & Velocity Curve
    cases.append(
        _note_case(
            "fenv_invert_unipolar",
            "Filter Env Unipolar Invert (+A*(1-e))",
            "filter_env",
            "Manual p. 51 unipolar inverted Filter Env starts at Freq1+Amt, dips to Freq1 at peak, rises back.",
            core={"filt_freq1": 40, "filt_res": 72, "fenv_amt": 96, "fenv_inv": 1, "fenv_atk": 48, "fenv_dec": 52, "fenv_sus": 0},
            dur=1.20,
            duration_s=1.50,
            window=[0.02, 1.15],
        )
    )
    for vel in (24, 64, 96, 127):
        cases.append(
            _note_case(
                f"fenv_vel_{vel:03d}",
                f"Filter Env Velocity={vel}",
                "filter_env",
                f"Filter Env velocity scaling curve at FEnv Vel=On, note velocity={vel}.",
                core={"filt_freq1": 30, "filt_res": 64, "fenv_amt": 110, "fenv_vel": 1, "fenv_dec": 64, "fenv_sus": 80},
                vel=vel,
            )
        )

    # 4F. Mod Envelope: A/D vs A/R x Norm/Inv, Repeat, Destinations & Pitch Depth Ladder
    menv_modes = [
        ("ad_norm", "Mod Env A/D Normal -> Osc2 Pitch", {"menv_mode": 0, "menv_inv": 0}),
        ("ad_inv", "Mod Env A/D Invert -> Osc2 Pitch", {"menv_mode": 0, "menv_inv": 1}),
        ("ar_norm", "Mod Env A/R Normal -> Osc2 Pitch (-A->0->-A)", {"menv_mode": 1, "menv_inv": 0}),
        ("ar_inv", "Mod Env A/R Invert -> Osc2 Pitch (+A->0->+A)", {"menv_mode": 1, "menv_inv": 1}),
        ("ad_repeat", "Mod Env A/D Repeat Loop", {"menv_mode": 0, "menv_inv": 0, "menv_repeat": 1, "menv_atk": 32, "menv_dec_rel": 36}),
        ("ar_repeat_override", "Mod Env A/R Overrides Repeat", {"menv_mode": 1, "menv_inv": 0, "menv_repeat": 1, "menv_atk": 36, "menv_dec_rel": 42}),
    ]
    for cid, title, extra in menv_modes:
        base = {"osc2_wave": 3, "oscmix": 127, "menv_dest": 1, "menv_amt": 58, "menv_atk": 44, "menv_dec_rel": 48, "aenv_rel": 55}
        base.update(extra)
        cases.append(
            _note_case(
                f"menv_{cid}",
                title,
                "mod_env",
                title,
                core=base,
                dur=0.80,
                duration_s=1.45,
                window=[0.02, 1.30],
                expected_note=None,
            )
        )

    for pamt in (20, 40, 58, 76, 96, 114, 127):
        cases.append(
            _note_case(
                f"menv_pitch_depth_{pamt:03d}",
                f"Mod Env Pitch Depth Amt={pamt}",
                "mod_env_pitch",
                f"Sustained A/D slow-decay peak pitch shift measures exact semitone curve at Amt={pamt} (58=+12st).",
                core={"osc1_wave": 3, "menv_dest": 0, "menv_amt": pamt, "menv_atk": 0, "menv_dec_rel": 127},
                note=48,
                expected_note=None,
            )
        )

    cases.append(
        _note_case(
            "menv_dest11_lfo1amt",
            "Mod Env Dest 11 -> LFO 1 Amt (Delayed Vibrato)",
            "mod_env",
            "Mod Env ramps LFO 1 vibrato depth in smoothly over Attack=56.",
            core={"osc1_wave": 3, "lfo1_dest": 0, "lfo1_rate": 86, "lfo1_amt": 0, "menv_dest": 11, "menv_mode": 1, "menv_inv": 1, "menv_atk": 56, "menv_dec_rel": 40, "menv_amt": 80},
            dur=1.25,
            duration_s=1.50,
            window=[0.05, 1.20],
            expected_note=None,
        )
    )

    return {
        "id": "nl3_envs_amp",
        "name": "Lead 3 Suite 4 — Envelopes, Exp Attack, Sustain/Output Tapers, Pan Law & Mod Env (Unison Off)",
        "profile_id": "nl3",
        "description": "Exhaustive calibration of Amp/Filter/Mod envelope timing, exp attack, sustain/output tapers, +6 dB linear pan law, and Mod Env pitch curve.",
        "cases": cases,
    }


def build_nl3_lfo_morph_ctrl_suite() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [_cal_case()]

    # 5A. All 6 LFO Waveforms (KBS=2 for deterministic phase lock!)
    for w_idx, w_name in enumerate(("tri", "saw", "square", "rand", "smrand", "special")):
        cases.append(
            _note_case(
                f"lfo1_wave_{w_idx}_{w_name}",
                f"LFO 1 Wave {w_idx}: {w_name.title()} (KBS -> Osc Pitch)",
                "lfo_waves",
                f"LFO 1 waveform {w_name} shape & polarity with KB Sync on Sine C4 pitch.",
                core={"osc1_wave": 3, "lfo1_wave": w_idx, "lfo1_rate": 72, "lfo1_dest": 0, "lfo1_amt": 58, "lfo1_env_kbs": 2},
                dur=1.20,
                duration_s=1.45,
                expected_note=None,
            )
        )

    # 5B. LFO Rate Ladder (slow -> 523.25 Hz audio-rate!)
    for rt in (25, 50, 75, 92, 108, 120, 127):
        cases.append(
            _note_case(
                f"lfo1_rate_{rt:03d}",
                f"LFO 1 Rate={rt} (KBS -> Osc Pitch)",
                "lfo_rate",
                f"LFO 1 rate mapping up to 523.25 Hz audio-rate FM at Rate={rt}.",
                core={"osc1_wave": 3, "lfo1_wave": 0, "lfo1_rate": rt, "lfo1_dest": 0, "lfo1_amt": 44, "lfo1_env_kbs": 2},
                dur=1.10,
                duration_s=1.35,
                expected_note=None,
            )
        )

    # 5C. LFO Env One-Shot Hold, Invert & Mono Legato
    for inv in (0, 1):
        cases.append(
            _note_case(
                f"lfo1_env_oneshot_inv{inv}",
                f"LFO 1 Env One-Shot Saw (Inv={inv})",
                "lfo_trig",
                f"Single-cycle LFO Env mode stops and holds end value (Inv={inv}).",
                core={"osc1_wave": 3, "lfo1_wave": 1, "lfo1_rate": 66, "lfo1_dest": 0, "lfo1_amt": 58, "lfo1_env_kbs": 1, "lfo1_inv": inv},
                dur=1.15,
                duration_s=1.40,
                expected_note=None,
            )
        )

    # 5D. Key LFO 1 & LFO 2 Destinations (incl. LFO1->AMP Ring-Mod & LFO2->PAN / RES!)
    lfo_dest_cases = [
        ("lfo1_d2_oscmix", "LFO 1 -> Osc Mix", {"osc1_wave": 0, "osc2_wave": 3, "osc2_coarse": 76, "oscmix": 64, "lfo1_dest": 2, "lfo1_rate": 78, "lfo1_amt": 96, "lfo1_env_kbs": 2}),
        ("lfo1_d4_pw1", "LFO 1 -> Osc 1 Pulse Width", {"osc1_wave": 1, "osc1_shape": 48, "lfo1_dest": 4, "lfo1_rate": 78, "lfo1_amt": 84, "lfo1_env_kbs": 2}),
        ("lfo1_d6_flt1", "LFO 1 -> Filter Freq 1", {"filt_freq1": 64, "filt_res": 75, "lfo1_dest": 6, "lfo1_rate": 78, "lfo1_amt": 84, "lfo1_env_kbs": 2}),
        ("lfo1_d9_fmamt", "LFO 1 -> OscMod DFM Amt", {"osc1_wave": 3, "osc2_wave": 3, "oscmod_type": 4, "oscmod_amt": 48, "lfo1_dest": 9, "lfo1_rate": 78, "lfo1_amt": 84, "lfo1_env_kbs": 2}),
        ("lfo1_d11_amp_trem", "LFO 1 -> Amp Tremolo (Amt=64)", {"lfo1_dest": 11, "lfo1_rate": 80, "lfo1_amt": 64, "lfo1_env_kbs": 2}),
        ("lfo1_d11_amp_rm127", "LFO 1 -> Amp Bipolar Ring-Mod (Amt=127 Audio Rate)", {"osc1_wave": 3, "lfo1_dest": 11, "lfo1_rate": 118, "lfo1_amt": 127, "lfo1_env_kbs": 2}),
        ("lfo2_d10_res", "LFO 2 -> Filter Resonance", {"filt_freq1": 68, "filt_res": 56, "lfo2_dest": 10, "lfo2_rate": 78, "lfo2_amt": 96, "lfo2_env_kbs": 2}),
        ("lfo2_d11_pan", "LFO 2 -> Stereo Pan (Left Channel Sweep)", {"lfo2_dest": 11, "lfo2_rate": 76, "lfo2_amt": 120, "lfo2_env_kbs": 2}),
    ]
    for cid, title, cdict in lfo_dest_cases:
        cases.append(_note_case(cid, title, "lfo_dest", title, core=cdict, dur=1.10, duration_s=1.35, expected_note=None))

    # 5E. LFO Clock Sync (125 BPM Internal + Clock Key Sync = ON)
    for div_val, div_lbl in ((50, "1_2"), (69, "1_4"), (88, "1_8"), (96, "1_8t"), (105, "1_16")):
        cases.append(
            _note_case(
                f"lfo1_sync_{div_lbl}",
                f"LFO 1 Clock Sync Div={div_lbl} (@ 125 BPM)",
                "lfo_sync",
                f"Clock-synced LFO 1 filter sweep at divisor {div_lbl} (val={div_val}).",
                core={"filt_freq1": 64, "filt_res": 72, "lfo1_dest": 6, "lfo1_amt": 88, "lfo1_sync": 1, "lfo1_sync_div": div_val},
                dur=1.25,
                duration_s=1.50,
            )
        )

    # 5F. All 4 Morph Groups (Wheel, Aftertouch, Velocity, Keyboard) + Multiplexed Slots + Opposing Sum
    cases.extend([
        _note_case(
            "morph_whl_flt_up",
            "Wheel Morph: Filter Freq1 32 -> +84",
            "morph_wheel",
            "CC 1 Mod Wheel sweep 0->127 opens LP24 cutoff via Wheel Morph.",
            core={"filt_freq1": 32, "filt_res": 72},
            morph={"wheel": {"filt_freq1": 84}},
            dur=1.30,
            duration_s=1.55,
            extra_events=[
                {"type": "note", "t": 0.05, "note": 48, "vel": 100, "dur": 1.25},
                {"type": "cc_ramp", "t": 0.15, "t_end": 1.15, "cc": 1, "start": 0, "end": 127, "steps": 40},
            ],
            expected_note=48,
        ),
        _note_case(
            "morph_whl_o2coarse_up12",
            "Wheel Morph: Osc 2 Coarse +12 st",
            "morph_wheel",
            "CC 1 Mod Wheel sweeps Osc 2 pitch smoothly/stepped +12 st.",
            core={"osc2_wave": 3, "oscmix": 127, "osc2_coarse": 64},
            morph={"wheel": {"osc2_coarse": 12}},
            dur=1.30,
            duration_s=1.55,
            extra_events=[
                {"type": "note", "t": 0.05, "note": 60, "vel": 100, "dur": 1.25},
                {"type": "cc_ramp", "t": 0.15, "t_end": 1.15, "cc": 1, "start": 0, "end": 127, "steps": 40},
            ],
            expected_note=None,
        ),
        _note_case(
            "morph_whl_distlp_slot23",
            "Wheel Morph: Multiplexed Slot 23 -> DIST LP Drive",
            "morph_multiplex",
            "Proves Morph Slot 23 (filt_freq2) reroutes to DIST LP Drive when Single DIST LP is active.",
            core={"filt_mode": 0, "filt1_type": 5, "filt_freq1": 72, "filt_res": 48, "filt_dist": 0},
            morph={"wheel": {"filt_freq2": 110}},
            dur=1.30,
            duration_s=1.55,
            extra_events=[
                {"type": "note", "t": 0.05, "note": 48, "vel": 100, "dur": 1.25},
                {"type": "cc_ramp", "t": 0.15, "t_end": 1.15, "cc": 1, "start": 0, "end": 127, "steps": 40},
            ],
            expected_note=48,
        ),
        _note_case(
            "morph_whl_dualsine_fm_slot11",
            "Wheel Morph: Multiplexed Slot 11 -> Osc 1 Dual Sine FM",
            "morph_multiplex",
            "Proves Morph Slot 11 (osc1_shape) reroutes to Dual Sine FM index when Wave=5, Sync=1.",
            core={"osc1_wave": 5, "osc1_sync": 1, "osc1_fm_amt": 0},
            morph={"wheel": {"osc1_shape": 100}},
            dur=1.30,
            duration_s=1.55,
            extra_events=[
                {"type": "note", "t": 0.05, "note": 60, "vel": 100, "dur": 1.25},
                {"type": "cc_ramp", "t": 0.15, "t_end": 1.15, "cc": 1, "start": 0, "end": 127, "steps": 40},
            ],
        ),
        _note_case(
            "morph_atouch_flt_up",
            "Aftertouch Morph: Channel Pressure 0->127 -> Filter Freq1",
            "morph_atouch",
            "Channel Aftertouch (0xD0) ramp sweeps Filter Freq1 via Morph3.",
            core={"filt_freq1": 32, "filt_res": 72},
            morph={"atouch": {"filt_freq1": 84}},
            dur=1.30,
            duration_s=1.55,
            extra_events=[
                {"type": "note", "t": 0.05, "note": 48, "vel": 100, "dur": 1.25},
                {"type": "aftertouch_ramp", "t": 0.15, "t_end": 1.15, "start": 0, "end": 127, "steps": 40},
            ],
            expected_note=48,
        ),
    ])

    for vel in (24, 72, 120):
        cases.append(
            _note_case(
                f"morph_vel_flt_v{vel:03d}",
                f"Velocity Morph -> Filter Freq1 (Vel={vel})",
                "morph_velocity",
                f"Per-voice latched Velocity Morph scaling at velocity={vel}.",
                core={"filt_freq1": 28, "filt_res": 64},
                morph={"velocity": {"filt_freq1": 88}},
                note=48,
                vel=vel,
            )
        )

    for note_in, n_lbl in ((24, "c1"), (36, "c2"), (60, "c4"), (84, "c6"), (96, "c7")):
        cases.append(
            _note_case(
                f"morph_kbd_o2hz_{n_lbl}",
                f"Keyboard Morph Extrapolation ({n_lbl.upper()} -> Osc2 Fixed Hz)",
                "morph_keyboard",
                f"Tests C2..C6 Keyboard Morph pivot & unclamped C1/C7 extrapolation on fixed-Hz Osc 2 ({n_lbl.upper()}).",
                core={"osc2_wave": 3, "oscmix": 127, "osc2_kbt_off": 1, "osc2_coarse": 60},
                morph={"keyboard": {"osc2_coarse": 24}},
                note=note_in,
                expected_note=None,
            )
        )

    cases.append(
        _note_case(
            "morph_opposing_sum_clamp",
            "Morph Sum-Before-Clamp: Base=0, Vel=+90, Kbd=-40",
            "morph_sum",
            "Proves opposing Morph groups sum before clamping to [0..127] rather than clamping individually.",
            core={"filt_freq1": 0, "filt_res": 60},
            morph={"velocity": {"filt_freq1": 96}, "keyboard": {"filt_freq1": -48}},
            note=84,
            vel=127,
        )
    )

    # 5G. Global Vibrato, MIDI Pitch Bend Linearity (HW-1 audit!), & Sustain Pedal
    cases.extend([
        _note_case(
            "vib_wheel_r64_a60",
            "Global Vibrato via Mod Wheel (Rate=64, Amt=60c)",
            "vibrato",
            "Global Vibrato waveform & rate/depth under CC 1 = 127.",
            core={"osc1_wave": 3, "vib_source": 1, "vib_rate": 64, "vib_amt": 60},
            setup_ccs=[{"cc": 1, "val": 127, "name": "Wheel=127"}],
            dur=1.20,
            duration_s=1.45,
            expected_note=None,
        ),
        _note_case(
            "vib_atouch_r96_a100",
            "Global Vibrato via Aftertouch (Rate=96, Amt=100c)",
            "vibrato",
            "Global Vibrato driven by Channel Aftertouch (0xD0 = 127).",
            core={"osc1_wave": 3, "vib_source": 2, "vib_rate": 96, "vib_amt": 100},
            dur=1.20,
            duration_s=1.45,
            extra_events=[
                {"type": "aftertouch", "t": 0.01, "val": 127},
                {"type": "note", "t": 0.05, "note": 60, "vel": 100, "dur": 1.15},
            ],
            expected_note=None,
        ),
    ])

    for pb_val, pb_lbl in ((0, "dn100"), (4096, "dn50"), (12288, "up50"), (16383, "up100")):
        cases.append(
            _note_case(
                f"ctrl_pitchbend_{pb_lbl}",
                f"MIDI Pitch Bend={pb_val} ({pb_lbl})",
                "pitch_bend",
                f"Audits linear MIDI Pitch Bend (±2 st) vs exponential Pitch Stick curve at value={pb_val}.",
                core={"osc1_wave": 3},
                extra_events=[
                    {"type": "pitch_bend", "t": 0.01, "value": pb_val},
                    {"type": "note", "t": 0.05, "note": 60, "vel": 100, "dur": 0.75},
                    {"type": "pitch_bend", "t": 0.85, "value": 8192},
                ],
                expected_note=None,
            )
        )

    cases.append(
        _note_case(
            "ctrl_sustain_pedal",
            "Sustain Pedal Hold & Release (CC 64)",
            "sustain",
            "Note released while CC 64=127 sustains until CC 64=0 at t=0.85s.",
            core={"aenv_rel": 15},
            duration_s=1.30,
            window=[0.05, 1.15],
            extra_events=[
                {"type": "cc", "t": 0.01, "cc": 64, "val": 127},
                {"type": "note", "t": 0.05, "note": 60, "vel": 100, "dur": 0.20},
                {"type": "cc", "t": 0.85, "cc": 64, "val": 0},
            ],
        )
    )

    return {
        "id": "nl3_lfo_morph_ctrl",
        "name": "Lead 3 Suite 5 — LFO 1 & 2, 4x26 Morph Engine, Vibrato & Controllers (Unison Off)",
        "profile_id": "nl3",
        "description": "Exhaustive calibration of LFO waveforms/rates/triggers/destinations/sync, all 4 Morph groups & multiplexed slots, Vibrato, Pitch Bend linearity, and Sustain.",
        "cases": cases,
    }


def build_nl3_true_stack_suite() -> dict[str, Any]:
    """Suite 6: TRUE MULTI-VOICE STACK (Chord Memory / Stack, CC 16 = 0 100% EVERYWHERE!)."""
    cases: list[dict[str, Any]] = [_cal_case()]

    # 6A. Complete Automated True Stack Voice-Count Ladder N = 2..15 on Saw C4 (Detune = 50, CC 16 = 0)
    for n_voices in range(2, 16):
        cases.append(
            _note_case(
                f"stack_saw_n{n_voices:02d}_d050",
                f"True Stack {n_voices} Voices — Saw C4 (Detune=50, Unison Off)",
                "stack_count_saw",
                f"Hardware Chord Memory Stack=[0]*{n_voices} with Unison(CC 16)=0 and Stack Detune(CC 53)=50.",
                core={"osc1_wave": 0, "chord_mem": 1, "nl3_unison": 0, "nl3_unison_detune": 50},
                chord_positions=[0] * n_voices,
                dur=1.45,
                duration_s=1.75,
                window=[0.12, 1.35],
            )
        )

    # 6A-Sine. Pure Sine C4 True Stack Voice-Count Ladder (262k FFT resolves exact per-voice cent offsets!)
    for n_voices in (2, 3, 4, 5, 6, 8, 10, 12, 15):
        cases.append(
            _note_case(
                f"stack_sine_n{n_voices:02d}_d064",
                f"True Stack {n_voices} Voices — Pure Sine C4 (Detune=64, Unison Off)",
                "stack_count_sine",
                f"Pure Sine [0]*{n_voices} stack isolates exact per-voice DSP56362 cent detune offsets & amplitudes.",
                core={"osc1_wave": 3, "chord_mem": 1, "nl3_unison": 0, "nl3_unison_detune": 64},
                chord_positions=[0] * n_voices,
                dur=1.95,
                duration_s=2.20,
                window=[0.10, 1.85],
            )
        )

    # 6C. Full Stack Detune Curve Ladder (CC 53 = 0..127 with CC 16 = 0) across N = 2, 5, 8, 15
    for det in (0, 5, 12, 24, 36, 48, 64, 84, 104, 127):
        cases.append(
            _note_case(
                f"stack_det_n05_sine_d{det:03d}",
                f"True Stack N=5 Sine — Stack Detune={det} (Unison Off)",
                "stack_detune_curve",
                f"Fits exact Stack Detune (CC 53) cent spread curve on 5-voice Sine stack at Detune={det}.",
                core={"osc1_wave": 3, "chord_mem": 1, "nl3_unison": 0, "nl3_unison_detune": det},
                chord_positions=[0] * 5,
                dur=1.80,
                duration_s=2.05,
                window=[0.10, 1.70],
            )
        )
    for det in (0, 20, 40, 64, 96, 127):
        cases.append(
            _note_case(
                f"stack_det_n15_saw_d{det:03d}",
                f"True Stack N=15 Saw — Stack Detune={det} (Unison Off)",
                "stack_detune_curve",
                f"15-voice supersaw stack headroom, phase coherence & spread at Detune={det}.",
                core={"osc1_wave": 0, "chord_mem": 1, "nl3_unison": 0, "nl3_unison_detune": det},
                chord_positions=[0] * 15,
                dur=1.50,
                duration_s=1.80,
                window=[0.12, 1.40],
            )
        )

    # 6D. Register Scaling, Waveforms, Resonant Filters & DIST LP under True Stack (N = 6 & N = 12)
    for note_in, n_lbl in ((36, "c2"), (48, "c3"), (72, "c5"), (84, "c6")):
        cases.append(
            _note_case(
                f"stack_reg_n06_sine_{n_lbl}",
                f"True Stack N=6 Sine Register={n_lbl.upper()} (Detune=64)",
                "stack_register",
                f"Proves constant-cents vs constant-Hz stack detune across octaves ({n_lbl.upper()}).",
                core={"osc1_wave": 3, "chord_mem": 1, "nl3_unison": 0, "nl3_unison_detune": 64},
                chord_positions=[0] * 6,
                note=note_in,
                dur=1.60,
                duration_s=1.85,
                window=[0.10, 1.50],
            )
        )
    cases.extend([
        _note_case(
            "stack_n08_pulse_pwm",
            "True Stack N=8 Pulse PWM + LFO1",
            "stack_character",
            "8 stacked PWM voices with LFO 1 -> PW.",
            core={"osc1_wave": 1, "osc1_shape": 48, "lfo1_dest": 4, "lfo1_rate": 68, "lfo1_amt": 64, "chord_mem": 1, "nl3_unison_detune": 48},
            chord_positions=[0] * 8,
            dur=1.35,
            duration_s=1.65,
        ),
        _note_case(
            "stack_n08_dualsine_fm",
            "True Stack N=8 Dual Sine 2-Op FM",
            "stack_character",
            "8 stacked FM voices (FM=68, Detune=44).",
            core={"osc1_wave": 5, "osc1_sync": 1, "osc1_fm_amt": 68, "chord_mem": 1, "nl3_unison_detune": 44},
            chord_positions=[0] * 8,
            dur=1.35,
            duration_s=1.65,
        ),
        _note_case(
            "stack_n08_classic_res80",
            "True Stack N=8 through Classic Ladder (Res=80)",
            "stack_character",
            "8 per-voice Classic ladder filters summed across multiple DSP56362 chips.",
            core={"filt1_type": 4, "filt_freq1": 68, "filt_res": 80, "chord_mem": 1, "nl3_unison_detune": 52},
            chord_positions=[0] * 8,
            note=48,
            dur=1.35,
            duration_s=1.65,
        ),
        _note_case(
            "stack_n12_distlp_d090",
            "True Stack N=12 through DIST LP (Drive=90, Res=52)",
            "stack_character",
            "12 independent per-voice DIST LP nonlinear filters summed (tests 18-bit DAC headroom!).",
            core={"filt1_type": 5, "filt_freq1": 70, "filt_res": 52, "filt_dist": 90, "chord_mem": 1, "nl3_unison_detune": 56},
            chord_positions=[0] * 12,
            note=48,
            dur=1.35,
            duration_s=1.65,
        ),
        # 6E. Live CC 53 Stack Detune Ramp while note is held (Manual p. 114 Note-On latch check!)
        _note_case(
            "stack_n06_live_cc53_ramp",
            "True Stack N=6 Live CC 53 Ramp (0 -> 127 While Held)",
            "stack_live_cc",
            "Tests whether CC 53 updates sounding stacked voices live or latches on next Note-On (Manual p. 114).",
            core={"osc1_wave": 3, "chord_mem": 1, "nl3_unison_detune": 0},
            chord_positions=[0] * 6,
            dur=1.40,
            duration_s=1.65,
            extra_events=[
                {"type": "note", "t": 0.05, "note": 60, "vel": 100, "dur": 1.35},
                {"type": "cc_ramp", "t": 0.25, "t_end": 1.20, "cc": 53, "start": 0, "end": 127, "steps": 36},
            ],
        ),
    ])

    # 6F. Mixed Chord + Duplicate Stack Intervals (matching Alan's real patches!)
    mixed_chords = [
        ("chord_oct_no_det", "Pure Octave Chord [0, 12] at Detune=100 (Zero Detune Check)", [0, 12]),
        ("chord_sub_3root", "Mixed Sub + 3x Root [-12, 0, 0, 0] (BA Mod Me Slow)", [-12, 0, 0, 0]),
        ("chord_2sub_2root", "Mixed 2x Sub + 2x Root [-12, -12, 0, 0] (BA Sidechainer 2)", [-12, -12, 0, 0]),
        ("chord_3root_oct", "Mixed 3x Root + Octave [0, 0, 0, 12] (BA Superbass)", [0, 0, 0, 12]),
        ("chord_nonzero_3x", "Non-Zero Root Triple Stack [-4, -4, -4]", [-4, -4, -4]),
    ]
    for cid, title, pos in mixed_chords:
        cases.append(
            _note_case(
                f"stack_{cid}",
                title,
                "stack_mixed_chord",
                title,
                core={"osc1_wave": 3, "chord_mem": 1, "nl3_unison_detune": 80},
                chord_positions=pos,
                dur=1.50,
                duration_s=1.75,
                expected_note=None,
            )
        )

    # 6G. Polyphonic Voice Stealing & Mono + Stack + Legato + Glide
    cases.extend([
        _note_case(
            "stack_steal_n08_x4notes",
            "True Stack N=8 Playing 4 Overlapping Notes (32 > 24 Voices)",
            "stack_poly_steal",
            "24-voice ceiling allows 3 simultaneous 8-voice stacked notes; 4th note triggers voice stealing.",
            core={"osc1_wave": 0, "chord_mem": 1, "nl3_unison_detune": 45},
            chord_positions=[0] * 8,
            duration_s=1.80,
            window=[0.05, 1.55],
            extra_events=[
                {"type": "note", "t": 0.05, "note": 48, "vel": 100, "dur": 1.50},
                {"type": "note", "t": 0.35, "note": 52, "vel": 100, "dur": 1.20},
                {"type": "note", "t": 0.65, "note": 55, "vel": 100, "dur": 0.90},
                {"type": "note", "t": 0.95, "note": 60, "vel": 100, "dur": 0.60},
            ],
            expected_note=None,
        ),
        _note_case(
            "stack_mono_legato_glide_n06",
            "Mono + True Stack N=6 + Legato + Auto Glide",
            "stack_mono_glide",
            "6-voice stacked mono lead gliding C3 -> G3 -> C4 legato (matches BA Fat and Wide / LD In Ya Face).",
            core={"mono_mode": 1, "legato_mode": 1, "glide_mode": 2, "glide_rate": 56, "chord_mem": 1, "nl3_unison_detune": 52},
            chord_positions=[0] * 6,
            duration_s=1.85,
            window=[0.05, 1.60],
            extra_events=[
                {"type": "note", "t": 0.05, "note": 48, "vel": 105, "dur": 0.60},
                {"type": "note", "t": 0.55, "note": 55, "vel": 100, "dur": 0.60},
                {"type": "note", "t": 1.05, "note": 60, "vel": 100, "dur": 0.55},
            ],
            expected_note=None,
        ),
    ])

    return {
        "id": "nl3_true_stack",
        "name": "Lead 3 Suite 6 — True Multi-Voice Stack (Chord Memory + Stack Detune, Unison Off Everywhere)",
        "profile_id": "nl3",
        "description": "Exhaustive calibration of true multi-voice Chord Memory stacking (N=2..15 automated), Stack Detune curves, registers, filters, mixed chords, stealing, and Mono+Stack.",
        "cases": cases,
    }


def build_nl3_true_stack_high24_suite() -> dict[str, Any]:
    """Suite 6B: High-Pool True Stack N = 16, 18, 20, 22, 24 (Up to ALL 24 Voices Stacked, Unison Off)."""
    cases: list[dict[str, Any]] = [_cal_case()]
    for n_voices in (16, 18, 20, 22, 24):
        cases.append(
            _note_case(
                f"stack_high_saw_n{n_voices:02d}_d050",
                f"True Stack {n_voices} Voices — Saw C4 (Detune=50, Unison Off)",
                "stack_high24_saw",
                f"Full-pool {n_voices}-voice stack across all 6 DSP56362 chips (Unison Off, Detune=50).",
                core={"osc1_wave": 0, "chord_mem": 1, "nl3_unison": 0, "nl3_unison_detune": 50},
                chord_positions=[0] * 15,
                ext_stack_count=n_voices,
                dur=1.50,
                duration_s=1.80,
                window=[0.12, 1.40],
            )
        )
    for det in (0, 32, 64, 100, 127):
        cases.append(
            _note_case(
                f"stack_all24_sine_d{det:03d}",
                f"ALL 24 Voices Stacked — Pure Sine C4 (Detune={det}, Unison Off)",
                "stack_all24_sine",
                f"All 24 Lead 3 voices stacked on 1 key (Pure Sine, Detune={det}, Unison Off).",
                core={"osc1_wave": 3, "chord_mem": 1, "nl3_unison": 0, "nl3_unison_detune": det},
                chord_positions=[0] * 15,
                ext_stack_count=24,
                dur=1.95,
                duration_s=2.20,
                window=[0.10, 1.85],
            )
        )
    return {
        "id": "nl3_true_stack_high24",
        "name": "Lead 3 Suite 6B — High-Pool 16..24 Voice True Stack (Up to All 24 Voices Stacked, Unison Off)",
        "profile_id": "nl3",
        "description": "Tests 16, 18, 20, 22, and all 24 voices stacked on a single key across Saw and Pure Sine.",
        "cases": cases,
    }


def build_nl3_voice_glide_arp_suite() -> dict[str, Any]:
    cases: list[dict[str, Any]] = [_cal_case()]

    # 7A. Mono Note Priority (Last=0, Lo=1, Hi=2) & Mono/Poly Legato
    for prio, plbl in ((0, "last"), (1, "lo"), (2, "hi")):
        cases.append(
            _note_case(
                f"voice_mono_prio_{plbl}",
                f"Mono Priority={plbl.title()} (C4 Held + E4/G3 Overlap)",
                "voice_priority",
                f"Verifies {plbl} note priority on overlapping higher (E4) & lower (G3) trills with release return to C4.",
                core={"osc1_wave": 3, "mono_mode": 1, "mono_alloc": prio, "legato_mode": 1},
                duration_s=1.65,
                window=[0.05, 1.45],
                extra_events=[
                    {"type": "note", "t": 0.05, "note": 60, "vel": 100, "dur": 1.40},
                    {"type": "note", "t": 0.35, "note": 64, "vel": 100, "dur": 0.35},
                    {"type": "note", "t": 0.85, "note": 55, "vel": 100, "dur": 0.35},
                ],
                expected_note=None,
            )
        )

    cases.extend([
        _note_case(
            "voice_poly_legato_2to2",
            "Poly Legato: Overlapping 2-Note Chords (Env Inheritance)",
            "poly_legato",
            "Slow filter attack (Atk=70) continues without retriggering when 2-note chord moves legato [48,55]->[53,60].",
            core={"mono_mode": 0, "legato_mode": 1, "filt_freq1": 30, "filt_res": 64, "fenv_amt": 96, "fenv_atk": 70, "fenv_sus": 127},
            duration_s=1.75,
            window=[0.05, 1.55],
            extra_events=[
                {"type": "note", "t": 0.05, "note": 48, "vel": 100, "dur": 0.80},
                {"type": "note", "t": 0.05, "note": 55, "vel": 100, "dur": 0.80},
                {"type": "note", "t": 0.75, "note": 53, "vel": 100, "dur": 0.80},
                {"type": "note", "t": 0.75, "note": 60, "vel": 100, "dur": 0.80},
            ],
            expected_note=None,
        ),
        _note_case(
            "voice_poly_legato_2to3",
            "Poly Legato: 2-Note -> 3-Note Overlapping Chord",
            "poly_legato",
            "Tests M_new > M_old envelope phase inheritance on newly added 3rd voice.",
            core={"mono_mode": 0, "legato_mode": 1, "filt_freq1": 30, "filt_res": 64, "fenv_amt": 96, "fenv_atk": 70, "fenv_sus": 127},
            duration_s=1.75,
            window=[0.05, 1.55],
            extra_events=[
                {"type": "note", "t": 0.05, "note": 48, "vel": 100, "dur": 0.80},
                {"type": "note", "t": 0.05, "note": 55, "vel": 100, "dur": 0.80},
                {"type": "note", "t": 0.75, "note": 52, "vel": 100, "dur": 0.80},
                {"type": "note", "t": 0.75, "note": 59, "vel": 100, "dur": 0.80},
                {"type": "note", "t": 0.75, "note": 64, "vel": 100, "dur": 0.80},
            ],
            expected_note=None,
        ),
    ])

    # 7B. Glide Constant-Rate Ladder, Auto Legato vs Staccato, Interval Scaling & Poly Glide
    for gr in (12, 28, 44, 60, 76, 92, 108):
        dur = 1.60 if gr >= 92 else 1.15
        cases.append(
            _note_case(
                f"glide_mono_on_r{gr:03d}",
                f"Mono Glide ON Rate={gr} (C3 -> C4)",
                "glide_rate",
                f"Constant-rate Glide sec/oct trajectory fit at Rate={gr}.",
                core={"osc1_wave": 3, "mono_mode": 1, "legato_mode": 1, "glide_mode": 1, "glide_rate": gr},
                anchor_note=48,
                duration_s=dur + 0.30,
                window=[0.05, round(dur, 2)],
                extra_events=[
                    {"type": "note", "t": 0.05, "note": 48, "vel": 100, "dur": 0.25},
                    {"type": "note", "t": 0.25, "note": 60, "vel": 100, "dur": round(dur - 0.25, 2)},
                ],
                expected_note=None,
            )
        )

    for semi, slbl in ((5, "up5"), (24, "up24"), (-12, "dn12")):
        n_start = 60 if semi < 0 else 48
        n_end = n_start + semi
        cases.append(
            _note_case(
                f"glide_interval_{slbl}_r068",
                f"Mono Glide Interval {semi:+d} st at Rate=68",
                "glide_interval",
                f"Verifies constant-rate (time proportional to semitone distance) vs constant-time glide ({semi:+d} st).",
                core={"osc1_wave": 3, "mono_mode": 1, "legato_mode": 1, "glide_mode": 1, "glide_rate": 68},
                anchor_note=n_start,
                duration_s=1.65,
                window=[0.05, 1.45],
                extra_events=[
                    {"type": "note", "t": 0.05, "note": n_start, "vel": 100, "dur": 0.25},
                    {"type": "note", "t": 0.25, "note": n_end, "vel": 100, "dur": 1.20},
                ],
                expected_note=None,
            )
        )

    cases.extend([
        _note_case(
            "glide_auto_staccato_off",
            "Mono Auto Glide — Staccato Gap (No Glide)",
            "glide_auto",
            "Auto Glide does NOT glide across a non-overlapping staccato note gap.",
            core={"osc1_wave": 3, "mono_mode": 1, "legato_mode": 1, "glide_mode": 2, "glide_rate": 72},
            anchor_note=48,
            duration_s=1.35,
            extra_events=[
                {"type": "note", "t": 0.05, "note": 48, "vel": 100, "dur": 0.30},
                {"type": "note", "t": 0.50, "note": 60, "vel": 100, "dur": 0.60},
            ],
            expected_note=None,
        ),
        _note_case(
            "glide_auto_legato_on",
            "Mono Auto Glide — Overlapping Legato (Glides)",
            "glide_auto",
            "Auto Glide glides cleanly across overlapping legato notes.",
            core={"osc1_wave": 3, "mono_mode": 1, "legato_mode": 1, "glide_mode": 2, "glide_rate": 72},
            anchor_note=48,
            duration_s=1.35,
            extra_events=[
                {"type": "note", "t": 0.05, "note": 48, "vel": 100, "dur": 0.45},
                {"type": "note", "t": 0.42, "note": 60, "vel": 100, "dur": 0.68},
            ],
            expected_note=None,
        ),
        _note_case(
            "glide_poly_on_chords",
            "Poly Glide ON Across Consecutive Chords",
            "glide_poly",
            "Audits hardware Poly Glide source-pitch pairing across [48,55] -> [60,67].",
            core={"osc1_wave": 3, "mono_mode": 0, "glide_mode": 1, "glide_rate": 68},
            anchor_note=48,
            duration_s=1.45,
            extra_events=[
                {"type": "note", "t": 0.05, "note": 48, "vel": 100, "dur": 0.45},
                {"type": "note", "t": 0.05, "note": 55, "vel": 100, "dur": 0.45},
                {"type": "note", "t": 0.52, "note": 60, "vel": 100, "dur": 0.68},
                {"type": "note", "t": 0.52, "note": 67, "vel": 100, "dur": 0.68},
            ],
            expected_note=None,
        ),
    ])

    # 7C. Octave Shift (-2..+2) & 25-Note Polyphony Voice Stealing
    for oct_v, exp_n in ((0, 36), (1, 48), (3, 72), (4, 84)):
        cases.append(
            _note_case(
                f"voice_oct_shift_{oct_v}",
                f"Octave Shift={oct_v - 2:+d} Oct (Note 60 -> {exp_n})",
                "octave_shift",
                f"Verifies Octave Shift={oct_v} transposes C4 to MIDI {exp_n}.",
                core={"osc1_wave": 3, "octave_shift": oct_v},
                note=60,
                expected_note=exp_n,
            )
        )

    events_25 = [{"type": "note", "t": round(0.04 + i * 0.04, 3), "note": 48 + i, "vel": 92, "dur": round(1.55 - i * 0.04, 3)} for i in range(25)]
    cases.append(
        _note_case(
            "voice_poly25_steal",
            "25 Simultaneous Notes — 24-Voice Ceiling & Steal Policy",
            "poly_stealing",
            "25 overlapping chromatic notes across all 6 DSP56362 chips verifies 24-voice cap and voice stealing.",
            core={"osc1_wave": 3},
            duration_s=1.80,
            window=[0.05, 1.55],
            extra_events=events_25,
            expected_note=None,
        )
    )

    # 7D. Main Arpeggiator: Directions, Octave Range, Free BPM & Clock Sync
    arp_chord = [
        {"type": "note", "t": 0.05, "note": 60, "vel": 100, "dur": 1.60},
        {"type": "note", "t": 0.05, "note": 64, "vel": 100, "dur": 1.60},
        {"type": "note", "t": 0.05, "note": 67, "vel": 100, "dur": 1.60},
    ]
    for amode, albl in ((0, "up"), (1, "down"), (2, "updown")):
        cases.append(
            _note_case(
                f"arp_dir_{albl}_2oct",
                f"Main Arp {albl.title()} 2 Oct (Free Rate=76)",
                "arp_main",
                f"Main Arpeggiator {albl} direction & endpoint-repeat check across 2 octaves + gate duty %.",
                core={"arp_run": 1, "arp_mode": amode, "arp_range": 1, "arp_rate": 76, "arp_kbd_sync": 1, "aenv_rel": 8},
                duration_s=1.85,
                window=[0.05, 1.65],
                extra_events=arp_chord,
                expected_note=None,
            )
        )
    for arate in (24, 64, 108):
        cases.append(
            _note_case(
                f"arp_free_rate_{arate:03d}",
                f"Main Arp Free Rate={arate}",
                "arp_rate",
                f"Proves exact free-rate BPM step division (1/8 vs 1/16) and gate duty cycle at Rate={arate}.",
                core={"arp_run": 1, "arp_mode": 0, "arp_range": 0, "arp_rate": arate, "arp_kbd_sync": 1, "aenv_rel": 6},
                duration_s=1.85,
                window=[0.05, 1.65],
                extra_events=arp_chord,
                expected_note=None,
            )
        )
    for sdiv, slbl in ((69, "1_4"), (88, "1_8"), (96, "1_8t"), (105, "1_16")):
        cases.append(
            _note_case(
                f"arp_sync_{slbl}",
                f"Main Arp Clock Sync Div={slbl} (@ 125 BPM)",
                "arp_sync",
                f"Clock-synced Arp step rate & gate length at {slbl} (@ 125 BPM + KeySync).",
                core={"arp_run": 1, "arp_sync": 1, "arp_sync_div": sdiv, "arp_mode": 0, "arp_range": 0, "aenv_rel": 6},
                duration_s=1.85,
                window=[0.05, 1.65],
                extra_events=arp_chord,
                expected_note=None,
            )
        )

    # 7E. Sub-Arpeggiator & 16-Step Polymetric Mask + Arp x Chord Memory
    for sub_m, sub_lbl in ((0, "up"), (1, "down"), (2, "updown"), (4, "still")):
        cases.append(
            _note_case(
                f"arp_sub_{sub_lbl}_rng3",
                f"Sub-Arp {sub_lbl.title()} Range=3 Notes",
                "arp_sub",
                f"OS v1.20 Sub-Arpeggiator mode={sub_lbl} with SubRange=3 notes.",
                core={"arp_run": 1, "arp_sub_mode": 1, "sub_arp_mode": sub_m, "sub_arp_range": 2, "arp_rate": 84, "arp_range": 1, "arp_kbd_sync": 1, "aenv_rel": 6},
                duration_s=1.85,
                window=[0.05, 1.65],
                extra_events=arp_chord,
                expected_note=None,
            )
        )
    for mlen, mmask in ((3, 0xA000), (5, 0xD800), (8, 0xB500)):
        cases.append(
            _note_case(
                f"arp_mask_len{mlen:02d}",
                f"Polymetric Arp Mask Len={mlen} (0x{mmask:04X})",
                "arp_mask",
                f"OS v1.20 polymetric {mlen}-step mask mutes steps while advancing arp note cursor.",
                core={"arp_run": 1, "arp_sub_mode": 2, "arp_rate": 88, "arp_range": 1, "arp_kbd_sync": 1, "aenv_rel": 6},
                arp_mask=mmask,
                arp_mask_len=mlen,
                duration_s=1.85,
                window=[0.05, 1.65],
                extra_events=arp_chord,
                expected_note=None,
            )
        )
    cases.append(
        _note_case(
            "arp_plus_chord_memory",
            "Arp + Chord Memory (1 Key Arpeggiating Stored Maj7 Chord)",
            "arp_chord",
            "Manual p. 97 pressing 1 key with Chord Mem=On + Arp=On arpeggiates the stored chord intervals.",
            core={"arp_run": 1, "chord_mem": 1, "arp_rate": 84, "arp_mode": 0, "arp_range": 1, "arp_kbd_sync": 1, "aenv_rel": 6},
            chord_positions=[0, 4, 7, 11],
            dur=1.60,
            duration_s=1.85,
            window=[0.05, 1.65],
            expected_note=None,
        )
    )

    return {
        "id": "nl3_voice_glide_arp",
        "name": "Lead 3 Suite 7 — Voice Modes, Poly Legato, Glide, Stealing & Arp/Sub-Arp/Mask (Unison Off)",
        "profile_id": "nl3",
        "description": "Exhaustive calibration of Mono priority, Mono/Poly Legato, Glide curve & Poly Glide, 24-voice ceiling, and Main Arp / Sub-Arp / Polymetric Mask.",
        "cases": cases,
    }


def build_nl3_bank_suite(
    suite_id: str,
    suite_name: str,
    syx_path: str | Path,
    bank_num: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build a full 128-patch regression suite + feature-tagged metadata JSON from a .syx bank (Unison forced OFF)."""
    patches = load_nl3_syx_bank(syx_path)
    cases: list[dict[str, Any]] = [_cal_case()]
    presets_meta: list[dict[str, Any]] = []

    oscmod_names = ("dm", "dist", "filt_fm", "lfm", "dfm", "rm")
    single_flt_names = ("lp", "hp", "bp", "br_notch", "classic", "dist_lp")
    multi_flt_names = ("multi_lpbp", "multi_lphp", "multi_hplp", "multi_bpbp", "multi_peak", "multi_notch")

    for idx, prog in enumerate(patches):
        c = prog["core"]
        pname = prog["name"].strip() or f"Patch {idx + 1:03d}"
        cid = f"b{bank_num}_p{idx + 1:03d}_{_slug(pname)}"

        tags: list[str] = []
        if c["nl3_unison"]:
            tags.append("had_nl3_chorus_disabled")
        if c["chord_mem"]:
            cnt = prog["chord_count"]
            pos = prog["chord_positions"][:cnt]
            tags.append("true_stack" if len(set(pos)) < len(pos) else "chord_mem")
        if c["mono_mode"]:
            tags.append("mono")
        if c["legato_mode"]:
            tags.append("legato")
        if c["glide_mode"] > 0:
            tags.append("glide")
        if c["arp_run"]:
            tags.append("arp")
        if c["osc1_sync"] or c["osc2_sync"]:
            tags.append("sync_or_op_fm")
        if c["osc1_wave"] == 5 or c["osc2_wave"] == 5:
            tags.append("dual_sine")
        if c["oscmod_amt"] > 0:
            tags.append(f"oscmod_{oscmod_names[c['oscmod_type']]}")
        if c["oscmix_noise"] or c["filt_bypass"]:
            tags.append("noise3_or_byp")
        if c["filt_mode"] == 0:
            tags.append(f"flt_{single_flt_names[c['filt1_type']]}")
        else:
            tags.append(multi_flt_names[c["filt2_type"]])
        if c["fenv_vel"]:
            tags.append("fenv_vel")
        for g_name, g_slots in prog["morph"].items():
            if g_slots:
                tags.append(f"morph_{g_name}")

        sanitized_hex = encode_nl3_program(
            prog,
            msg_type=0x20,
            bank=0x04,
            location=0x00,
            force_unison_off=True,
        ).hex(" ")

        # Musical phrase tailored to Arp, Pad, Mono/Glide, or Poly Lead/Pluck + Mod Wheel Morph sweep
        has_whl = bool(prog["morph"].get("wheel"))
        if c["arp_run"]:
            duration_s = 1.95
            events: list[dict[str, Any]] = [
                {"type": "note", "t": 0.05, "note": 60, "vel": 104, "dur": 1.65},
                {"type": "note", "t": 0.05, "note": 64, "vel": 104, "dur": 1.65},
                {"type": "note", "t": 0.05, "note": 67, "vel": 104, "dur": 1.65},
            ]
            if has_whl:
                events.append({"type": "cc_ramp", "t": 0.95, "t_end": 1.60, "cc": 1, "start": 0, "end": 100, "steps": 24})
        elif c["aenv_atk"] >= 45:
            duration_s = 2.10
            events = [
                {"type": "note", "t": 0.05, "note": 60, "vel": 104, "dur": 1.65},
                {"type": "note", "t": 0.05, "note": 67, "vel": 100, "dur": 1.65},
            ]
            if has_whl:
                events.append({"type": "cc_ramp", "t": 1.00, "t_end": 1.65, "cc": 1, "start": 0, "end": 100, "steps": 24})
        elif c["mono_mode"] or c["glide_mode"] > 0:
            duration_s = 1.85
            base_n = 48 if pname.upper().startswith("BA") else 60
            events = [
                {"type": "note", "t": 0.05, "note": base_n, "vel": 108, "dur": 0.78},
                {"type": "note", "t": 0.76, "note": base_n + 7, "vel": 82, "dur": 0.84},
            ]
            if has_whl:
                events.append({"type": "cc_ramp", "t": 0.95, "t_end": 1.55, "cc": 1, "start": 0, "end": 100, "steps": 24})
        else:
            duration_s = 1.85
            base_n = 48 if pname.upper().startswith("BA") else 60
            events = [
                {"type": "note", "t": 0.05, "note": base_n, "vel": 108, "dur": 0.70},
                {"type": "note", "t": 0.85, "note": base_n + 7, "vel": 78, "dur": 0.75},
            ]
            if has_whl:
                events.append({"type": "cc_ramp", "t": 1.00, "t_end": 1.55, "cc": 1, "start": 0, "end": 100, "steps": 24})

        cases.append({
            "id": cid,
            "name": f"{bank_num}:{idx + 1:03d} {pname}",
            "category": f"bank{bank_num}_patch",
            "description": f"Bank {bank_num} #{idx + 1:03d} {pname} (Unison CC 16 forced OFF; tags: {', '.join(tags) or 'clean'}).",
            "duration_s": duration_s,
            "analysis_window": [0.04, round(duration_s - 0.20, 2)],
            "setup_sysex": sanitized_hex,
            "events": events,
        })
        presets_meta.append({
            "program_0based": idx,
            "preset_number": idx + 1,
            "bank": bank_num,
            "case_id": cid,
            "name": pname,
            "tags": tags,
        })

    suite = {
        "id": suite_id,
        "name": suite_name,
        "profile_id": "nl3",
        "description": f"All 128 patches from {Path(syx_path).name} loaded via bit-exact $20 04 00 SysEx with NL3 Unison (CC 16) forced OFF everywhere.",
        "cases": cases,
    }
    meta = {
        "profile_id": "nl3",
        "suite_id": suite_id,
        "source_syx": str(syx_path),
        "num_presets": len(patches),
        "presets": presets_meta,
    }
    return suite, meta


def write_all_nl3_calibration_suites(
    suites_dir: str | Path,
    bank1_syx: str | Path = DEFAULT_BANK1_SYX,
    bank2_syx: str | Path = DEFAULT_BANK2_SYX,
) -> list[Path]:
    out_dir = Path(suites_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    builders = [
        build_nl3_osc_waves_suite,
        build_nl3_osc_sync_fm_suite,
        build_nl3_filters_suite,
        build_nl3_envs_amp_suite,
        build_nl3_lfo_morph_ctrl_suite,
        build_nl3_true_stack_suite,
        build_nl3_true_stack_high24_suite,
        build_nl3_voice_glide_arp_suite,
    ]
    for fn in builders:
        suite = fn()
        p = out_dir / f"{suite['id']}.json"
        p.write_text(json.dumps(suite, indent=2), encoding="utf-8")
        written.append(p)

    for bnum, sid, sname, bpath in [
        (1, "nl3_bank1_rev3_all128", "Lead 3 Suite 8 — Bank 1 (NL3 rev3 All 128 Patches, Unison Off)", bank1_syx),
        (2, "nl3_bank2_nl2_all128", "Lead 3 Suite 9 — Bank 2 (NL2 for NL3 All 128 Patches, Unison Off)", bank2_syx),
    ]:
        if Path(bpath).exists():
            suite, meta = build_nl3_bank_suite(sid, sname, bpath, bnum)
            sp = out_dir / f"{sid}.json"
            mp = out_dir / f"{sid}_meta.json"
            sp.write_text(json.dumps(suite, indent=2), encoding="utf-8")
            mp.write_text(json.dumps(meta, indent=2), encoding="utf-8")
            written.append(sp)
            written.append(mp)

    return written
