"""Follow-up precision SH-01A hardware probe for the final 5 curves:
1. Noise VARIATION vs ORIGINAL spectrum & RMS at MixNoise = 16, 32, 64, 127 (vs Saw = 127)
2. VCO Mod depth curve on C5 (MIDI 72) at CC 13 = 16, 32, 48, 64, 80, 96, 127
3. Advanced LFO rate curve at CC 3 = 0, 16, 32, 48, 64, 80, 96, 112, 127 (via Square LFO -> VCA/VCF)
4. Portamento time curve legato 48 -> 72 at CC 5 = 16, 32, 48, 64, 96, 127
5. EnvSustain curve at CC 30 = 16, 32, 64, 96, 127 + UNISON note-on phase coherence check
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
from scipy import signal

from openam_bench.midi_io import WinMidiOut, resolve_midi_output
from openam_bench.schema import load_profile

REPO = Path(__file__).resolve().parents[1]
SR = 44100
MIDI_PORT = "Focusrite"
AUDIO_DEV = 18
CH_IDX = 1


def note_on(midi: WinMidiOut, ch: int, n: int, vel: int = 100) -> None:
    midi.send_bytes(bytes([0x90 | ((ch - 1) & 0xF), n & 0x7F, vel & 0x7F]))


def note_off(midi: WinMidiOut, ch: int, n: int) -> None:
    midi.send_bytes(bytes([0x80 | ((ch - 1) & 0xF), n & 0x7F, 0]))


def send_init(midi: WinMidiOut, profile) -> None:
    ch = profile.midi_channel
    midi.send_cc(ch, 72, 0)
    midi.all_notes_off(ch)
    midi.send_bytes(bytes([0xE0 | ((ch - 1) & 0xF), 0x00, 0x40]))
    midi.send_cc(ch, 1, 0)
    for s in profile.init_ccs:
        midi.send_cc(ch, s.cc, s.val)
        time.sleep(0.002)
    midi.send_cc(ch, 18, 0)
    midi.send_cc(ch, 27, 0)
    midi.send_cc(ch, 17, 0)
    time.sleep(0.06)


def capture_note(midi: WinMidiOut, ch: int, note: int, hold_s: float = 0.35, pre_s: float = 0.04) -> np.ndarray:
    chunks: list[np.ndarray] = []
    def cb(indata, frames, ti, st):
        chunks.append(indata[:, CH_IDX].copy())
    with sd.InputStream(device=AUDIO_DEV, channels=2, samplerate=SR, dtype="float32", callback=cb):
        time.sleep(pre_s)
        note_on(midi, ch, note, 100)
        time.sleep(hold_s)
        note_off(midi, ch, note)
        time.sleep(0.06)
    y = np.concatenate(chunks)
    return y[int((pre_s + 0.08) * SR) : int((pre_s + hold_s - 0.02) * SR)]


def rms_db(x: np.ndarray) -> float:
    x = x - np.mean(x)
    return float(20.0 * np.log10(max(np.sqrt(np.mean(x.astype(np.float64) ** 2)), 1e-9)))


def band_db(x: np.ndarray, flo: float, fhi: float) -> float:
    x = x.astype(np.float64) - np.mean(x)
    nfft = 1 << int(np.ceil(np.log2(len(x))))
    sp = np.abs(np.fft.rfft(x * np.hanning(len(x)), n=nfft))
    fr = np.fft.rfftfreq(nfft, 1.0 / SR)
    m = (fr >= flo) & (fr <= fhi)
    # normalized power spectral density per bin
    return float(20.0 * np.log10(max(np.sqrt(np.mean(sp[m] ** 2)) / len(x), 1e-12)))


def est_f0_fft_harm(x: np.ndarray, fmin: float = 50.0, fmax: float = 3500.0) -> float:
    """Robust fundamental estimation via autocorrelation."""
    x = x.astype(np.float64) - np.mean(x)
    if len(x) < 256 or np.sqrt(np.mean(x**2)) < 1e-4:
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


def main() -> None:
    profile = load_profile(REPO / "profiles" / "sh01a.json")
    midi_info = resolve_midi_output(MIDI_PORT)
    ch = profile.midi_channel
    out: dict = {}

    with WinMidiOut(midi_info) as midi:
        # 1. Noise VARIATION vs ORIGINAL spectrum across bands (relative to Saw @ 127)
        print("=== 1. Noise VARIATION vs ORIGINAL Band Spectrum (dB) ===")
        send_init(midi, profile)
        saw_seg = capture_note(midi, ch, 60, hold_s=0.35)
        saw_rms = rms_db(saw_seg)
        print(f"  ref saw(127): rms={saw_rms:.2f} dB")
        midi.send_cc(ch, 20, 0)
        nz_res = {}
        for mode_name, mode_val in [("orig", 0), ("var", 1)]:
            midi.send_cc(ch, 78, mode_val)
            nz_res[mode_name] = {}
            for val in (15, 32, 64, 127):
                midi.send_cc(ch, 23, val)
                time.sleep(0.03)
                seg = capture_note(midi, ch, 60, hold_s=0.45)
                bands = {
                    "rms_vs_saw": round(rms_db(seg) - saw_rms, 2),
                    "200_800": round(band_db(seg, 200, 800), 1),
                    "1k_3k": round(band_db(seg, 1000, 3000), 1),
                    "3k_8k": round(band_db(seg, 3000, 8000), 1),
                    "8k_14k": round(band_db(seg, 8000, 14000), 1),
                }
                nz_res[mode_name][str(val)] = bands
                print(f"  noise_{mode_name:<4s} CC23={val:3d}: rms_vs_saw={bands['rms_vs_saw']:+6.2f} dB | bands: {bands['200_800']:5.1f} / {bands['1k_3k']:5.1f} / {bands['3k_8k']:5.1f} / {bands['8k_14k']:5.1f}")
        out["noise_bands"] = nz_res

        # 2. VCO Mod depth on C5 (MIDI 72 = 523.25 Hz)
        print("\n=== 2. VCO Mod Depth on C5 (Square LFO) ===")
        send_init(midi, profile)
        midi.send_cc(ch, 12, 3)  # Square LFO
        midi.send_cc(ch, 3, 45)  # ~2.5 Hz
        vco_mod = {}
        for val in (16, 32, 48, 64, 80, 96, 112, 127):
            midi.send_cc(ch, 13, val)
            time.sleep(0.02)
            seg = capture_note(midi, ch, 72, hold_s=0.80)
            # Track pitch using FFT peak of fundamental via narrow windows (15 ms)
            fs = []
            for i in range(0, len(seg) - 1024, 512):
                f = est_f0_fft_harm(seg[i : i + 1024], 70.0, 4500.0)
                if f > 0:
                    fs.append(f)
            if fs:
                lo_f, hi_f = float(np.percentile(fs, 10)), float(np.percentile(fs, 90))
                up_st = 12.0 * np.log2(hi_f / 523.25)
                dn_st = 12.0 * np.log2(lo_f / 523.25)
                vco_mod[str(val)] = {"lo_hz": round(lo_f, 1), "hi_hz": round(hi_f, 1), "up_st": round(up_st, 2), "dn_st": round(dn_st, 2)}
                print(f"  CC13={val:3d}: lo={lo_f:6.1f} Hz ({dn_st:+6.2f} st), hi={hi_f:6.1f} Hz ({up_st:+6.2f} st)")
        out["vco_mod_c5"] = vco_mod

        # 3. Advanced LFO rate via Triangle LFO -> VCF Mod on DC/high-pitch pulse -> check envelope/sideband
        # Even cleaner: Triangle LFO -> VCF Cutoff on self-oscillating VCF? No, FM carrier at 1000 Hz has sidebands at 1000 ± f_lfo!
        # Or Square LFO -> Env Trigger = LFO on short percussive ping! Let's use VCF Mod on White Noise with highpass/envelope FFT up to 350 Hz, AND check VCO sidebands for high rates (>40 Hz)!
        print("\n=== 3. Advanced LFO Rate (CC 3 = 0..127) ===")
        send_init(midi, profile)
        midi.send_cc(ch, 79, 1)   # ADVANCED LFO
        midi.send_cc(ch, 12, 2)   # TRIANGLE LFO
        midi.send_cc(ch, 20, 0)
        midi.send_cc(ch, 71, 127) # Self-osc sine carrier!
        midi.send_cc(ch, 74, 85)  # ~1500 Hz carrier
        midi.send_cc(ch, 25, 20)  # Gentle VCF FM -> clean sidebands at f_c ± f_lfo!
        lfo_adv = {}
        for val in (0, 16, 32, 48, 64, 80, 96, 112, 120, 127):
            midi.send_cc(ch, 3, val)
            time.sleep(0.03)
            hold = 1.6 if val < 48 else 0.7
            seg = capture_note(midi, ch, 60, hold_s=hold)
            # Instantaneous frequency via analytic signal (Hilbert transform)!
            z = signal.hilbert(seg.astype(np.float64))
            inst_f = np.diff(np.unwrap(np.angle(z))) * SR / (2.0 * np.pi)
            inst_f = inst_f[500:-500]
            inst_f = inst_f - np.mean(inst_f)
            nfft = 1 << int(np.ceil(np.log2(len(inst_f) * 2)))
            sp = np.abs(np.fft.rfft(inst_f * np.hanning(len(inst_f)), n=nfft))
            fr = np.fft.rfftfreq(nfft, 1.0 / SR)
            m = (fr >= 0.3) & (fr <= 450.0)
            idx = np.flatnonzero(m)[int(np.argmax(sp[m]))]
            f_lfo = float(fr[idx])
            lfo_adv[str(val)] = round(f_lfo, 2)
            print(f"  LFO_ADV CC3={val:3d}: {f_lfo:7.2f} Hz")
        out["lfo_adv_hz"] = lfo_adv

        # 4. Portamento Time Curve (LEGATO C3=48 -> C5=72, using Hilbert inst freq on self-osc/filtered tone or clean square!)
        # Actually, pure sine-like tone: Saw with Cutoff=55, Kybd=127 -> clean fundamental!
        print("\n=== 4. Portamento Time Curve (Legato C3=48 -> C5=72) ===")
        send_init(midi, profile)
        midi.send_cc(ch, 31, 1)   # Porta ON
        midi.send_cc(ch, 74, 52)  # Lowpass so fundamental dominates cleanly
        midi.send_cc(ch, 26, 127) # Kybd=100% tracks pitch cleanly
        porta = {}
        for pt in (16, 32, 48, 64, 80, 96, 112, 127):
            midi.send_cc(ch, 5, pt)
            time.sleep(0.02)
            chunks = []
            def cb_p(indata, frames, ti, st):
                chunks.append(indata[:, CH_IDX].copy())
            hold = 0.6 if pt <= 64 else (1.5 if pt <= 96 else 3.0)
            with sd.InputStream(device=AUDIO_DEV, channels=2, samplerate=SR, dtype="float32", callback=cb_p):
                time.sleep(0.03)
                note_on(midi, ch, 48, 100)  # C3 = 130.81 Hz
                time.sleep(0.25)
                note_on(midi, ch, 72, 100)  # Legato jump to C5 = 523.25 Hz
                time.sleep(hold)
                note_off(midi, ch, 48)
                note_off(midi, ch, 72)
                time.sleep(0.05)
            y = np.concatenate(chunks)
            # Track pitch in 10ms hops starting from 0.25s
            t_jump = 0.28  # 0.03 + 0.25
            win = int(0.020 * SR)
            hop = int(0.005 * SR)
            # Find actual start of pitch rise (> +0.5 st above 130.81)
            t_start = None
            t_50 = None
            t_63 = None
            t_90 = None
            for k in range(int(0.20 * SR), len(y) - win, hop):
                fk = est_f0_fft_harm(y[k : k + win], 110.0, 600.0)
                if fk <= 0:
                    continue
                st_now = 12.0 * np.log2(fk / 130.81)
                tk = k / SR
                if t_start is None and st_now >= 0.8:
                    t_start = tk
                if t_start is not None:
                    dt = tk - t_start
                    if t_50 is None and st_now >= 12.0:
                        t_50 = round(dt, 3)
                    if t_63 is None and st_now >= 15.17:  # 1 - 1/e of 24 st
                        t_63 = round(dt, 3)
                    if t_90 is None and st_now >= 21.6:
                        t_90 = round(dt, 3)
            porta[str(pt)] = {"t50_s": t_50, "t63_s": t_63, "t90_s": t_90}
            print(f"  PORTA CC5={pt:3d}: t50={t_50}s  t63(tau)={t_63}s  t90={t_90}s")
        out["porta"] = porta

        # 5. EnvSustain Curve (CC 30 = 16, 32, 64, 96, 127) + UNISON consecutive note consistency
        print("\n=== 5. EnvSustain Curve & UNISON Note-On Consistency ===")
        send_init(midi, profile)
        midi.send_cc(ch, 75, 0)  # Instant decay so sustain is reached immediately
        sus = {}
        for sv in (16, 32, 64, 96, 127):
            midi.send_cc(ch, 30, sv)
            time.sleep(0.02)
            seg = capture_note(midi, ch, 60, hold_s=0.28)
            sus[str(sv)] = round(rms_db(seg), 2)
        ref_s = sus["127"]
        sus_rel = {k: round(v - ref_s, 2) for k, v in sus.items()}
        print(f"  EnvSustain rel to 127: {sus_rel}")
        out["env_sustain_rel_db"] = sus_rel

        # UNISON 4 consecutive C1 (MIDI 48, 32') notes on preset 3-1 to check phase reset vs free-run
        midi.send_bytes(bytes([0xC0 | ((ch - 1) & 0xF), 16]))  # 3-1
        time.sleep(0.08)
        uni_notes = []
        for rep in range(5):
            seg = capture_note(midi, ch, 48, hold_s=0.30)
            uni_notes.append(round(rms_db(seg), 2))
            time.sleep(0.11 * (rep + 1))  # varying gaps
        print(f"  UNISON 3-1 (C3 @ 32'=32.7Hz) 5 notes RMS dB: {uni_notes} (spread={max(uni_notes)-min(uni_notes):.2f} dB)")
        out["unison_3_1_notes_db"] = uni_notes

        midi.all_notes_off(ch)

    save_p = REPO / "sessions" / "sh01a_sh01a_all64_full" / "hw" / "preset_dsp_measurements_2.json"
    save_p.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved to: {save_p}")


if __name__ == "__main__":
    main()
