"""Precision SH-01A hardware probe for all preset-level DSP curves:
1. VCO waveform polarities (Saw, Pulse, Sub 1oct/2oct/2oct-pulse) & relative levels
2. Mixer slider tapers (Saw, Pulse, Sub, Noise ORIG & VAR)
3. Assign mode gains & Unison detune (MONO, UNISON, POLY 1..4, CHORD 2v & 4v)
4. Bender VCO, Bender VCF, VCO Mod, Mod Wheel, VCF Mod curves
5. PWM (MAN, LFO, ENV) exact duty cycles & polarity
6. Advanced LFO rate curve, Portamento time curve, VCA GATE release
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
from scipy import signal

from openam_bench.hw_capture import parse_channel_map, resolve_audio_input
from openam_bench.midi_io import WinMidiOut, resolve_midi_output
from openam_bench.schema import load_profile

REPO = Path(__file__).resolve().parents[1]
SR = 44100
MIDI_PORT = "Focusrite"
AUDIO_DEV = 18
CH_IDX = 1  # 0-based for Focusrite input 2


def record_window(audio_dev_idx: int, dur_s: float, fn) -> np.ndarray:
    chunks: list[np.ndarray] = []

    def cb(indata, frames, time_info, status):
        chunks.append(indata[:, CH_IDX].copy())

    with sd.InputStream(device=audio_dev_idx, channels=2, samplerate=SR, dtype="float32", callback=cb):
        fn()
        time.sleep(dur_s)
    y = np.concatenate(chunks) if chunks else np.zeros(int(dur_s * SR), dtype=np.float32)
    return y


def send_init(midi: WinMidiOut, profile) -> None:
    ch = profile.midi_channel
    midi.send_cc(ch, 72, 0)
    midi.all_notes_off(ch)
    midi.send_bytes(bytes([0xE0 | ((ch - 1) & 0xF), 0x00, 0x40]))
    midi.send_cc(ch, 1, 0)
    for s in profile.init_ccs:
        midi.send_cc(ch, s.cc, s.val)
        time.sleep(0.002)
    midi.send_cc(ch, 18, 0)  # bend vco
    midi.send_cc(ch, 27, 0)  # bend vcf
    midi.send_cc(ch, 17, 0)  # mod depth
    time.sleep(0.08)


def send_pb(midi: WinMidiOut, ch: int, val14: int) -> None:
    v = max(0, min(16383, int(val14)))
    midi.send_bytes(bytes([0xE0 | ((ch - 1) & 0xF), v & 0x7F, (v >> 7) & 0x7F]))


def rms_db(x: np.ndarray) -> float:
    x = x - np.mean(x)
    return float(20.0 * np.log10(max(np.sqrt(np.mean(x.astype(np.float64) ** 2)), 1e-9)))


def dom_freq(x: np.ndarray, fmin: float = 20.0, fmax: float = 16000.0) -> float:
    x = x.astype(np.float64) - np.mean(x)
    if len(x) < 256 or np.sqrt(np.mean(x**2)) < 1e-4:
        return 0.0
    nfft = 1 << int(np.ceil(np.log2(len(x) * 2)))
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / SR)
    mask = (freqs >= fmin) & (freqs <= fmax)
    idx_rel = int(np.argmax(spec[mask]))
    idx = np.flatnonzero(mask)[idx_rel]
    if 1 <= idx < len(spec) - 1:
        y0, y1, y2 = np.log(spec[idx - 1] + 1e-12), np.log(spec[idx] + 1e-12), np.log(spec[idx + 1] + 1e-12)
        d = y0 - 2 * y1 + y2
        delta = 0.5 * (y0 - y2) / d if abs(d) > 1e-12 else 0.0
        return float((idx + np.clip(delta, -0.5, 0.5)) * SR / nfft)
    return float(freqs[idx])


def est_f0_autocorr(x: np.ndarray, fmin: float = 40.0, fmax: float = 2500.0) -> float:
    x = x.astype(np.float64) - np.mean(x)
    if len(x) < 512 or np.sqrt(np.mean(x**2)) < 1e-4:
        return 0.0
    nfft = 1 << int(np.ceil(np.log2(len(x) * 2)))
    spec = np.fft.rfft(x * np.hanning(len(x)), n=nfft)
    ac = np.fft.irfft(np.abs(spec) ** 2, n=nfft)[: len(x)]
    if ac[0] <= 1e-12:
        return 0.0
    ac /= ac[0]
    l0 = max(2, int(SR / fmax))
    l1 = min(len(ac) - 2, int(SR / fmin))
    p = l0 + int(np.argmax(ac[l0 : l1 + 1]))
    y0, y1, y2 = ac[p - 1], ac[p], ac[p + 1]
    d = y0 - 2 * y1 + y2
    delta = 0.5 * (y0 - y2) / d if abs(d) > 1e-12 else 0.0
    return float(SR / (p + np.clip(delta, -0.5, 0.5)))


def est_duty_from_harmonics(x: np.ndarray, f0: float) -> float:
    """Estimate pulse duty cycle d in (0, 0.5] from ratio of |H2| / |H1| = |cos(pi * d)|."""
    x = x.astype(np.float64) - np.mean(x)
    nfft = 1 << int(np.ceil(np.log2(len(x) * 4)))
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / SR)
    def harm(k):
        m = (freqs >= k * f0 * 0.92) & (freqs <= k * f0 * 1.08)
        return float(np.max(spec[m])) if np.any(m) else 0.0
    h1 = harm(1)
    h2 = harm(2)
    h3 = harm(3)
    if h1 < 1e-9:
        return 0.0
    # For ideal pulse of duty d: |H_k| proportional to |sin(pi*k*d)/k|.
    # |H2/H1| = |sin(2*pi*d)/(2*sin(pi*d))| = |cos(pi*d)|
    r21 = min(1.0, h2 / h1)
    d = float(np.arccos(r21) / np.pi)
    return round(d, 4)


def note_on(midi: WinMidiOut, ch: int, n: int, vel: int = 100) -> None:
    midi.send_bytes(bytes([0x90 | ((ch - 1) & 0xF), n & 0x7F, vel & 0x7F]))


def note_off(midi: WinMidiOut, ch: int, n: int) -> None:
    midi.send_bytes(bytes([0x80 | ((ch - 1) & 0xF), n & 0x7F, 0]))


def play_note_capture(midi: WinMidiOut, ch: int, notes: list[int], hold_s: float = 0.35, pre_s: float = 0.05) -> np.ndarray:
    chunks: list[np.ndarray] = []

    def cb(indata, frames, time_info, status):
        chunks.append(indata[:, CH_IDX].copy())

    with sd.InputStream(device=AUDIO_DEV, channels=2, samplerate=SR, dtype="float32", callback=cb):
        time.sleep(pre_s)
        for n in notes:
            note_on(midi, ch, n, 100)
        time.sleep(hold_s)
        for n in notes:
            note_off(midi, ch, n)
        time.sleep(0.08)
    y = np.concatenate(chunks)
    # return steady middle slice
    i0 = int((pre_s + 0.08) * SR)
    i1 = int((pre_s + hold_s - 0.03) * SR)
    return y[i0:i1]


def main() -> None:
    profile = load_profile(REPO / "profiles" / "sh01a.json")
    midi_info = resolve_midi_output(MIDI_PORT)
    ch = profile.midi_channel
    out: dict = {}

    with WinMidiOut(midi_info) as midi:
        # =====================================================================
        # 1. VCO POLARITIES & MIXING + SUB TYPES
        # =====================================================================
        print("=== 1. VCO Polarities & Mixer Sums (C4) ===")
        send_init(midi, profile)
        pol = {}
        configs = [
            ("saw",           {19: 0, 20: 127, 21: 0, 15: 0}),
            ("pulse_pw0",     {19: 127, 20: 0, 21: 0, 15: 0}),
            ("pulse_pw64",    {19: 127, 20: 0, 21: 0, 15: 64}),
            ("pulse_pw127",   {19: 127, 20: 0, 21: 0, 15: 127}),
            ("saw+pulse_pw0", {19: 127, 20: 127, 21: 0, 15: 0}),
            ("saw+pulse_pw64",{19: 127, 20: 127, 21: 0, 15: 64}),
            ("sub_1oct",      {19: 0, 20: 0, 21: 127, 22: 2}),
            ("sub_2oct",      {19: 0, 20: 0, 21: 127, 22: 1}),
            ("sub_2oct_pls",  {19: 0, 20: 0, 21: 127, 22: 0}),
            ("saw+sub_1oct",  {19: 0, 20: 127, 21: 127, 22: 2}),
            ("pls+sub_1oct",  {19: 127, 20: 0, 21: 127, 22: 2, 15: 0}),
            ("saw+sub_2oct",  {19: 0, 20: 127, 21: 127, 22: 1}),
        ]
        for name, ccs in configs:
            for cc, val in ccs.items():
                midi.send_cc(ch, cc, val)
                time.sleep(0.002)
            time.sleep(0.03)
            seg = play_note_capture(midi, ch, [60], hold_s=0.30)
            db = rms_db(seg)
            # fundamental and H2 magnitude at 261.63 Hz and 130.81 Hz
            nfft = 16384
            s = np.abs(np.fft.rfft((seg[:8192] - np.mean(seg[:8192])) * np.hanning(8192), n=nfft))
            fr = np.fft.rfftfreq(nfft, 1.0 / SR)
            def mag_at(f):
                m = (fr >= f * 0.94) & (fr <= f * 1.06)
                return float(20 * np.log10(max(np.max(s[m]), 1e-9)))
            info = {
                "rms_db": round(db, 2),
                "f_65_db": round(mag_at(65.4), 2),
                "f_131_db": round(mag_at(130.8), 2),
                "f_262_db": round(mag_at(261.6), 2),
                "f_523_db": round(mag_at(523.3), 2),
            }
            if "pulse" in name and "+" not in name:
                info["est_duty"] = est_duty_from_harmonics(seg, 261.63)
            if name == "sub_2oct_pls":
                info["est_duty"] = est_duty_from_harmonics(seg, 65.41)
            pol[name] = info
            print(f"  {name:<16s}: rms={info['rms_db']:6.2f} dB  H(65)={info['f_65_db']:6.1f}  H(131)={info['f_131_db']:6.1f}  H(262)={info['f_262_db']:6.1f}  H(523)={info['f_523_db']:6.1f}" + (f"  duty={info.get('est_duty')}" if "est_duty" in info else ""))
        out["polarities"] = pol

        # =====================================================================
        # 2. MIXER SLIDER TAPERS
        # =====================================================================
        print("\n=== 2. Mixer Slider Tapers (CC 8, 16, 32, 64, 96, 127) ===")
        tapers = {}
        for label, cc_num, extra in [
            ("saw", 20, {19: 0, 20: 0, 21: 0, 23: 0}),
            ("pulse", 19, {19: 0, 20: 0, 21: 0, 23: 0, 15: 0}),
            ("sub_1oct", 21, {19: 0, 20: 0, 21: 0, 23: 0, 22: 2}),
            ("noise_orig", 23, {19: 0, 20: 0, 21: 0, 23: 0, 78: 0}),
            ("noise_var", 23, {19: 0, 20: 0, 21: 0, 23: 0, 78: 1}),
        ]:
            send_init(midi, profile)
            for k, v in extra.items():
                midi.send_cc(ch, k, v)
                time.sleep(0.002)
            pts = {}
            for val in (8, 16, 32, 64, 96, 127):
                midi.send_cc(ch, cc_num, val)
                time.sleep(0.03)
                seg = play_note_capture(midi, ch, [60], hold_s=0.25)
                pts[str(val)] = round(rms_db(seg), 2)
            # normalize relative to 127
            ref = pts["127"]
            rel = {k: round(v - ref, 2) for k, v in pts.items()}
            tapers[label] = {"abs_db": pts, "rel_to_127_db": rel}
            print(f"  {label:<12s}: abs(127)={ref:6.2f} dB | rel: {rel}")
        out["mixer_tapers"] = tapers

        # =====================================================================
        # 3. ASSIGN MODES: MONO, UNISON (level & detune), POLY 1..4, CHORD
        # =====================================================================
        print("\n=== 3. Assign Modes (MONO / UNISON / POLY / CHORD) ===")
        send_init(midi, profile)
        asgn = {}
        # MONO 1 note
        midi.send_cc(ch, 80, 0)
        time.sleep(0.04)
        seg_mono = play_note_capture(midi, ch, [60], hold_s=0.45)
        asgn["mono_1"] = round(rms_db(seg_mono), 2)
        # UNISON 1 note (1.5s to inspect detune beating!)
        midi.send_cc(ch, 80, 1)
        time.sleep(0.04)
        seg_uni = play_note_capture(midi, ch, [60], hold_s=1.50)
        asgn["unison_1"] = round(rms_db(seg_uni), 2)
        asgn["unison_vs_mono_db"] = round(asgn["unison_1"] - asgn["mono_1"], 2)
        # Estimate unison detune spread from spectral width around 261.63 Hz and 1046.5 Hz (4th harm)
        nfft = 1 << 16
        s = np.abs(np.fft.rfft(seg_uni * np.hanning(len(seg_uni)), n=nfft))
        fr = np.fft.rfftfreq(nfft, 1.0 / SR)
        m4 = (fr >= 1010) & (fr <= 1080)
        pks, _ = signal.find_peaks(s[m4], height=np.max(s[m4]) * 0.2, distance=3)
        pk_freqs = [round(float(fr[m4][p]), 2) for p in pks]
        asgn["unison_h4_peaks_hz"] = pk_freqs
        if len(pk_freqs) >= 2:
            span_cents = 1200.0 * np.log2(max(pk_freqs) / min(pk_freqs))
            asgn["unison_detune_span_cents"] = round(float(span_cents), 2)
        # POLY 1, 2, 3, 4 notes
        midi.send_cc(ch, 80, 2)
        time.sleep(0.04)
        for label, notes in [("poly_1", [60]), ("poly_2", [60, 67]), ("poly_3", [60, 64, 67]), ("poly_4", [60, 64, 67, 71])]:
            seg = play_note_capture(midi, ch, notes, hold_s=0.40)
            asgn[label] = round(rms_db(seg), 2)
            asgn[f"{label}_vs_mono_db"] = round(asgn[label] - asgn["mono_1"], 2)
        # CHORD via presets 1-6 (2-voice) and 2-8 (4-voice): compare in CHORD vs forced MONO
        for pname, pgm in [("chord_p1_6_2v", 5), ("chord_p2_8_4v", 15)]:
            midi.send_bytes(bytes([0xC0 | ((ch - 1) & 0xF), pgm]))
            time.sleep(0.08)
            seg_c = play_note_capture(midi, ch, [60], hold_s=0.40)
            midi.send_cc(ch, 80, 0)  # force MONO on same patch
            time.sleep(0.04)
            seg_m = play_note_capture(midi, ch, [60], hold_s=0.40)
            asgn[pname] = {
                "chord_db": round(rms_db(seg_c), 2),
                "mono_db": round(rms_db(seg_m), 2),
                "chord_vs_mono_db": round(rms_db(seg_c) - rms_db(seg_m), 2),
            }
        print(" ", json.dumps(asgn, indent=2))
        out["assign_modes"] = asgn

        # =====================================================================
        # 4. BENDER VCO & BENDER VCF & VCO MOD & MOD WHEEL & VCF MOD
        # =====================================================================
        print("\n=== 4. Bender VCO, Bender VCF, VCO Mod, Mod Wheel, VCF Mod ===")
        send_init(midi, profile)
        bend_vco = {}
        for cc_v in (32, 64, 96, 127):
            midi.send_cc(ch, 18, cc_v)
            time.sleep(0.02)
            send_pb(midi, ch, 8192)
            f0 = est_f0_autocorr(play_note_capture(midi, ch, [60], hold_s=0.22), 50, 2000)
            send_pb(midi, ch, 16383)
            f_up = est_f0_autocorr(play_note_capture(midi, ch, [60], hold_s=0.22), 50, 3000)
            send_pb(midi, ch, 0)
            f_dn = est_f0_autocorr(play_note_capture(midi, ch, [60], hold_s=0.22), 40, 2000)
            send_pb(midi, ch, 8192)
            st_up = 12.0 * np.log2(f_up / f0) if f0 > 0 and f_up > 0 else 0.0
            st_dn = 12.0 * np.log2(f_dn / f0) if f0 > 0 and f_dn > 0 else 0.0
            bend_vco[str(cc_v)] = {"up_st": round(float(st_up), 2), "dn_st": round(float(st_dn), 2)}
        print("  bend_vco (semitones):", bend_vco)
        out["bend_vco"] = bend_vco

        # Bender VCF via self-oscillating VCF (no VCO, Res=127, Cutoff=64)
        send_init(midi, profile)
        midi.send_cc(ch, 20, 0)
        midi.send_cc(ch, 71, 127)
        midi.send_cc(ch, 74, 64)
        time.sleep(0.05)
        bend_vcf = {}
        for cc_v in (32, 64, 96, 127):
            midi.send_cc(ch, 27, cc_v)
            time.sleep(0.02)
            send_pb(midi, ch, 8192)
            f0 = dom_freq(play_note_capture(midi, ch, [60], hold_s=0.22), 20, 15000)
            send_pb(midi, ch, 16383)
            f_up = dom_freq(play_note_capture(midi, ch, [60], hold_s=0.22), 20, 18000)
            send_pb(midi, ch, 0)
            f_dn = dom_freq(play_note_capture(midi, ch, [60], hold_s=0.22), 15, 15000)
            send_pb(midi, ch, 8192)
            oct_up = np.log2(f_up / f0) if f0 > 0 and f_up > 0 else 0.0
            oct_dn = np.log2(f_dn / f0) if f0 > 0 and f_dn > 0 else 0.0
            bend_vcf[str(cc_v)] = {
                "f0_hz": round(f0, 1), "f_up_hz": round(f_up, 1), "f_dn_hz": round(f_dn, 1),
                "oct_up": round(float(oct_up), 3), "oct_dn": round(float(oct_dn), 3),
            }
        print("  bend_vcf (octaves):", bend_vcf)
        out["bend_vcf"] = bend_vcf

        # VCO Mod & Mod Wheel (Square LFO at slow rate ~2 Hz -> bimodal pitch)
        send_init(midi, profile)
        midi.send_cc(ch, 12, 3)   # Square LFO
        midi.send_cc(ch, 3, 45)   # ~2.5 Hz
        vco_mod = {}
        for cc_v in (32, 64, 96, 127):
            midi.send_cc(ch, 13, cc_v)
            time.sleep(0.02)
            seg = play_note_capture(midi, ch, [60], hold_s=0.80)
            # measure f0 in 30ms slices
            fs = [est_f0_autocorr(seg[i : i + 1323], 35, 3500) for i in range(0, len(seg) - 1323, 661)]
            fs = [f for f in fs if f > 35]
            if fs:
                hi_f, lo_f = float(np.percentile(fs, 90)), float(np.percentile(fs, 10))
                vco_mod[str(cc_v)] = {
                    "lo_hz": round(lo_f, 1), "hi_hz": round(hi_f, 1),
                    "half_span_st": round(float(6.0 * np.log2(hi_f / lo_f)), 2),
                }
        midi.send_cc(ch, 13, 0)
        print("  vco_mod (±semitones):", vco_mod)
        out["vco_mod"] = vco_mod

        mod_whl = {}
        midi.send_cc(ch, 1, 127)
        for cc_v in (32, 64, 96, 127):
            midi.send_cc(ch, 17, cc_v)
            time.sleep(0.02)
            seg = play_note_capture(midi, ch, [60], hold_s=0.80)
            fs = [est_f0_autocorr(seg[i : i + 1323], 35, 3500) for i in range(0, len(seg) - 1323, 661)]
            fs = [f for f in fs if f > 35]
            if fs:
                hi_f, lo_f = float(np.percentile(fs, 90)), float(np.percentile(fs, 10))
                mod_whl[str(cc_v)] = {
                    "lo_hz": round(lo_f, 1), "hi_hz": round(hi_f, 1),
                    "half_span_st": round(float(6.0 * np.log2(hi_f / lo_f)), 2),
                }
        midi.send_cc(ch, 1, 0)
        midi.send_cc(ch, 17, 0)
        print("  mod_wheel (±semitones):", mod_whl)
        out["mod_wheel"] = mod_whl

        # VCF Mod (self-oscillating VCF, Square LFO)
        send_init(midi, profile)
        midi.send_cc(ch, 20, 0)
        midi.send_cc(ch, 71, 127)
        midi.send_cc(ch, 74, 64)
        midi.send_cc(ch, 12, 3)
        midi.send_cc(ch, 3, 45)
        vcf_mod = {}
        for cc_v in (32, 64, 96, 127):
            midi.send_cc(ch, 25, cc_v)
            time.sleep(0.02)
            seg = play_note_capture(midi, ch, [60], hold_s=0.80)
            fs = [dom_freq(seg[i : i + 1323], 20, 16000) for i in range(0, len(seg) - 1323, 661)]
            fs = [f for f in fs if f > 20]
            if fs:
                hi_f, lo_f = float(np.percentile(fs, 90)), float(np.percentile(fs, 10))
                vcf_mod[str(cc_v)] = {
                    "lo_hz": round(lo_f, 1), "hi_hz": round(hi_f, 1),
                    "half_span_oct": round(float(0.5 * np.log2(hi_f / lo_f)), 3),
                }
        print("  vcf_mod (±octaves):", vcf_mod)
        out["vcf_mod"] = vcf_mod

        # =====================================================================
        # 5. PWM (LFO & ENV) + ADVANCED LFO RATE + PORTAMENTO + VCA GATE
        # =====================================================================
        print("\n=== 5. PWM (LFO/ENV), Advanced LFO, Portamento, VCA GATE ===")
        send_init(midi, profile)
        midi.send_cc(ch, 20, 0)
        midi.send_cc(ch, 19, 127)
        midi.send_cc(ch, 12, 3)  # Square LFO
        midi.send_cc(ch, 3, 45)  # ~2.5 Hz
        midi.send_cc(ch, 16, 2)  # PWM = LFO
        pwm_lfo = {}
        for pw_v in (64, 127):
            midi.send_cc(ch, 15, pw_v)
            time.sleep(0.02)
            seg = play_note_capture(midi, ch, [60], hold_s=0.80)
            ds = [est_duty_from_harmonics(seg[i : i + 2048], 261.63) for i in range(0, len(seg) - 2048, 1024)]
            pwm_lfo[str(pw_v)] = {"min_duty": round(float(np.min(ds)), 3), "max_duty": round(float(np.max(ds)), 3)}
        print("  pwm_lfo:", pwm_lfo)
        out["pwm_lfo"] = pwm_lfo

        # PWM = ENV (A=0, D=70, S=0 -> start vs end duty)
        midi.send_cc(ch, 16, 0)  # PWM = ENV
        midi.send_cc(ch, 28, 0)  # VCA = GATE so note stays audible when env decays to 0!
        midi.send_cc(ch, 73, 0)
        midi.send_cc(ch, 75, 45)
        midi.send_cc(ch, 30, 0)
        pwm_env = {}
        for pw_v in (64, 127):
            midi.send_cc(ch, 15, pw_v)
            time.sleep(0.02)
            seg = play_note_capture(midi, ch, [60], hold_s=0.70)
            d_start = est_duty_from_harmonics(seg[:2048], 261.63)
            d_end = est_duty_from_harmonics(seg[-4096:], 261.63)
            pwm_env[str(pw_v)] = {"at_env_1": d_start, "at_env_0": d_end}
        print("  pwm_env:", pwm_env)
        out["pwm_env"] = pwm_env

        # Advanced LFO Rate (using VCF self-osc FM or VCO FM -> count envelope/pitch oscillations)
        send_init(midi, profile)
        midi.send_cc(ch, 79, 1)  # LFO_MODE = ADVANCED
        midi.send_cc(ch, 12, 3)  # Square LFO
        midi.send_cc(ch, 20, 0)
        midi.send_cc(ch, 23, 127)
        midi.send_cc(ch, 78, 1)  # White noise
        midi.send_cc(ch, 74, 40) # Low cutoff
        midi.send_cc(ch, 25, 127)# Max VCF Mod -> AM/filter modulation of noise at LFO rate!
        lfo_adv = {}
        for rate in (0, 32, 64, 96, 112, 127):
            midi.send_cc(ch, 3, rate)
            time.sleep(0.04)
            seg = play_note_capture(midi, ch, [60], hold_s=1.0 if rate < 64 else 0.5)
            # envelope of rectified signal -> FFT peak gives exact LFO Hz!
            env = np.abs(seg.astype(np.float64))
            env = env - np.mean(env)
            f_lfo = dom_freq(env, 0.5, 400.0)
            lfo_adv[str(rate)] = round(f_lfo, 2)
        print("  lfo_adv_hz:", lfo_adv)
        out["lfo_adv_hz"] = lfo_adv

        # Portamento time (C3 -> C5 = 24 st, measure time to cross 63.2% of 24 st = +15.2 st = MIDI 63.2 = 314 Hz)
        send_init(midi, profile)
        midi.send_cc(ch, 31, 1)  # Porta ON
        porta = {}
        for pt in (16, 32, 64, 96, 127):
            midi.send_cc(ch, 5, pt)
            time.sleep(0.02)
            # First establish C3 (48)
            note_on(midi, ch, 48, 100)
            time.sleep(0.08)
            note_off(midi, ch, 48)
            time.sleep(0.05)
            chunks = []
            def cb_p(indata, frames, ti, st):
                chunks.append(indata[:, CH_IDX].copy())
            hold = 0.6 if pt <= 64 else 1.8
            with sd.InputStream(device=AUDIO_DEV, channels=2, samplerate=SR, dtype="float32", callback=cb_p):
                time.sleep(0.03)
                note_on(midi, ch, 72, 100)  # jump 48 -> 72
                time.sleep(hold)
                note_off(midi, ch, 72)
                time.sleep(0.05)
            y = np.concatenate(chunks)
            # track f0 every 10ms
            hop = int(0.010 * SR)
            win = int(0.025 * SR)
            t_cross_50 = None
            t_cross_80 = None
            t0_idx = int(0.03 * SR)
            f_start = 130.81
            for k in range(t0_idx, len(y) - win, hop):
                fk = est_f0_autocorr(y[k : k + win], 100, 700)
                if fk > 0:
                    st_now = 12.0 * np.log2(fk / f_start)
                    t_rel = (k - t0_idx) / SR
                    if t_cross_50 is None and st_now >= 12.0:
                        t_cross_50 = round(t_rel, 3)
                    if t_cross_80 is None and st_now >= 19.2:
                        t_cross_80 = round(t_rel, 3)
            porta[str(pt)] = {"t_half_oct_s": t_cross_50, "t_80pct_s": t_cross_80}
        print("  porta:", porta)
        out["porta"] = porta

        # VCA GATE vs ENV level & release
        send_init(midi, profile)
        midi.send_cc(ch, 72, 0)
        midi.send_cc(ch, 28, 1)  # ENV
        seg_env = play_note_capture(midi, ch, [60], hold_s=0.30)
        midi.send_cc(ch, 28, 0)  # GATE
        seg_gate = play_note_capture(midi, ch, [60], hold_s=0.30)
        out["vca_gate_vs_env_db"] = round(rms_db(seg_gate) - rms_db(seg_env), 2)
        print("  vca_gate_vs_env_db:", out["vca_gate_vs_env_db"])

        midi.all_notes_off(ch)

    save_p = REPO / "sessions" / "sh01a_sh01a_all64_full" / "hw" / "preset_dsp_measurements.json"
    save_p.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved measurements to: {save_p}")


if __name__ == "__main__":
    main()
