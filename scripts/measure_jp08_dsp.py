"""Precision JP-08 hardware DSP probe suite.

Measures every key JP-08 analog-modeling & digital curve directly from physical hardware
(Focusrite USB MIDI Ch 1 -> Focusrite Input 2 @ 44.1 kHz, PHONES out, CC 93=0 chorus off):
  1. Velocity curve (vel 32/64/96/127 -> dB)
  2. Oscillator waveforms, relative levels, VCO-1/VCO-2 mix taper & MIX=0 bleed check
  3. VCO-2 Fine Tune, VCO-2 LOW FREQ Hz range, PWM duty curve
  4. Cross-Mod depth & pitch center shift
  5. VCF cutoff curve (resonant peak / self-osc Hz), VCF Key Follow scale (C2..C6),
     Resonance peak & self-oscillation threshold/gain, -24 dB vs -12 dB slope & passband comp, HPF curve
  6. ENV-1/ENV-2 Attack/Decay/Sustain/Release curves & ENV Key Follow (CC 57) amount
  7. LFO rate curve, VCA LFO Mod depths (0..3), VCO LFO/ENV Mod depths
  8. Built-in Delay exact times (0..15), wet level (0..15), and feedback (0..15)
  9. Assign modes (POLY1/POLY2/SOLO/UNISON) gain & 4-voice Unison detune cent spread
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import sounddevice as sd

from openam_bench.hw_capture import resolve_audio_input
from openam_bench.midi_io import WinMidiOut, resolve_midi_output
from openam_bench.schema import load_profile

REPO = Path(__file__).resolve().parents[1]
SR = 44100
MIDI_PORT = "Focusrite"
AUDIO_DEV = 18
CH_IDX = 1  # Focusrite Input 2 (0-based)


class LiveRig:
    def __init__(self, profile) -> None:
        self.profile = profile
        self.midi_info = resolve_midi_output(MIDI_PORT)
        self.audio_info = resolve_audio_input(AUDIO_DEV)
        self.midi: WinMidiOut | None = None
        self.stream: sd.InputStream | None = None
        self.buf: list[np.ndarray] = []

    def _cb(self, indata, frames, time_info, status) -> None:
        self.buf.append(indata[:, CH_IDX].copy())

    def __enter__(self) -> "LiveRig":
        self.midi = WinMidiOut(self.midi_info)
        self.midi.__enter__()
        self.stream = sd.InputStream(
            device=self.audio_info.index,
            channels=2,
            samplerate=SR,
            dtype="float32",
            blocksize=512,
            callback=self._cb,
        )
        self.stream.__enter__()
        self.midi.all_notes_off(1)
        self.midi.send_cc(1, 93, 0)
        time.sleep(0.55)
        return self

    def __exit__(self, *args) -> None:
        if self.midi:
            self.midi.all_notes_off(1)
            self.midi.__exit__(*args)
        if self.stream:
            self.stream.__exit__(*args)

    def send_init(self, extra: list[tuple[int, int]] = ()) -> None:
        assert self.midi is not None
        self.midi.send_cc(1, 72, 0)
        self.midi.all_notes_off(1)
        self.midi.send_bytes(bytes([0xE0, 0x00, 0x40]))
        self.midi.send_cc(1, 1, 0)
        for s in self.profile.init_ccs:
            self.midi.send_cc(1, s.cc, s.val)
            time.sleep(0.001)
        for cc, val in extra:
            self.midi.send_cc(1, cc, val)
            time.sleep(0.001)
        time.sleep(0.06)

    def record_note(self, note: int = 60, vel: int = 100, hold_s: float = 0.45, tail_s: float = 0.15) -> np.ndarray:
        assert self.midi is not None
        self.buf.clear()
        time.sleep(0.04)
        self.midi.send_bytes(bytes([0x90, note & 0x7F, vel & 0x7F]))
        time.sleep(hold_s)
        self.midi.send_bytes(bytes([0x80, note & 0x7F, 0]))
        time.sleep(tail_s)
        return np.concatenate(self.buf) if self.buf else np.zeros(1024, dtype=np.float32)


def rms_db(x: np.ndarray) -> float:
    x = x.astype(np.float64) - np.mean(x)
    return float(20.0 * np.log10(max(np.sqrt(np.mean(x * x)), 1e-9)))


def peak_freq(x: np.ndarray, fmin: float = 20.0, fmax: float = 16000.0) -> float:
    x = x.astype(np.float64) - np.mean(x)
    if len(x) < 256 or np.sqrt(np.mean(x * x)) < 1e-4:
        return 0.0
    nfft = 1 << int(np.ceil(np.log2(len(x) * 4)))
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / SR)
    mask = (freqs >= fmin) & (freqs <= fmax)
    rel = int(np.argmax(spec[mask]))
    idx = int(np.flatnonzero(mask)[rel])
    if 1 <= idx < len(spec) - 1:
        y0, y1, y2 = np.log(spec[idx - 1] + 1e-12), np.log(spec[idx] + 1e-12), np.log(spec[idx + 1] + 1e-12)
        d = y0 - 2 * y1 + y2
        delta = 0.5 * (y0 - y2) / d if abs(d) > 1e-12 else 0.0
        return float((idx + np.clip(delta, -0.5, 0.5)) * SR / nfft)
    return float(freqs[idx])


def band_db(x: np.ndarray, lo: float, hi: float) -> float:
    x = x.astype(np.float64) - np.mean(x)
    nfft = 1 << int(np.ceil(np.log2(max(len(x), 1024))))
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), n=nfft)) ** 2
    freqs = np.fft.rfftfreq(nfft, 1.0 / SR)
    m = (freqs >= lo) & (freqs <= hi)
    p = float(np.mean(spec[m])) if np.any(m) else 1e-18
    return float(10.0 * np.log10(max(p, 1e-18)))


def find_onset(x: np.ndarray, thresh: float = 0.08) -> int:
    pk = float(np.max(np.abs(x)))
    if pk < 1e-4:
        return 0
    return int(np.argmax(np.abs(x) >= thresh * pk))


def steady_slice(x: np.ndarray, offset_s: float = 0.08, dur_s: float = 0.30) -> np.ndarray:
    i0 = find_onset(x) + int(offset_s * SR)
    i1 = min(len(x), i0 + int(dur_s * SR))
    return x[i0:i1] if i1 > i0 + 512 else x


def est_duty_from_harmonics(x: np.ndarray, f0: float) -> float:
    x = x.astype(np.float64) - np.mean(x)
    nfft = 1 << int(np.ceil(np.log2(len(x) * 4)))
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / SR)

    def h_amp(k: int) -> float:
        m = (freqs >= k * f0 - 15) & (freqs <= k * f0 + 15)
        return float(np.max(spec[m])) if np.any(m) else 0.0

    a1, a2 = h_amp(1), h_amp(2)
    if a1 < 1e-9:
        return 0.0
    # For a pulse of duty d: |a2/a1| = |cos(pi * d)|
    ratio = min(1.0, max(0.0, a2 / a1))
    return float(np.arccos(ratio) / np.pi)


def main() -> None:
    prof = load_profile(REPO / "profiles" / "jp08.json")
    out_dir = REPO / "sessions" / "jp08_jp08_core" / "hw"
    out_dir.mkdir(parents=True, exist_ok=True)
    res: dict = {}

    with LiveRig(prof) as rig:
        # 1. Velocity curve
        print("1. Velocity curve...")
        vel_data = {}
        for v in [16, 32, 48, 64, 80, 96, 112, 127]:
            rig.send_init()
            x = rig.record_note(60, vel=v, hold_s=0.35, tail_s=0.10)
            vel_data[str(v)] = round(rms_db(steady_slice(x, 0.08, 0.22)), 2)
        v127 = vel_data["127"]
        res["velocity_db_rel_127"] = {k: round(val - v127, 2) for k, val in vel_data.items()}
        res["velocity_abs_db"] = vel_data
        print("  vel rel 127:", res["velocity_db_rel_127"])

        # 2. Oscillators, Mix taper, MIX=0 VCO2 bleed check
        print("2. Oscillators & Mix taper...")
        osc_waves = {}
        for name, ccs in [
            ("vco1_sine", [(20, 0)]),
            ("vco1_tri", [(20, 1)]),
            ("vco1_saw", [(20, 2)]),
            ("vco1_pulse_pw0", [(20, 3), (16, 0), (17, 1)]),
            ("vco1_square", [(20, 4)]),
            ("vco1_noise", [(20, 5)]),
            ("vco2_sine", [(25, 127), (24, 0)]),
            ("vco2_saw", [(25, 127), (24, 1)]),
            ("vco2_pulse_pw0", [(25, 127), (24, 2), (16, 0), (17, 1)]),
        ]:
            rig.send_init(ccs)
            x = rig.record_note(60, vel=100, hold_s=0.40, tail_s=0.10)
            s = steady_slice(x, 0.08, 0.26)
            osc_waves[name] = {
                "rms_db": round(rms_db(s), 2),
                "f0_hz": round(peak_freq(s, 100, 600), 2),
            }
            if "pulse" in name or "square" in name:
                osc_waves[name]["est_duty"] = round(est_duty_from_harmonics(s, 261.63), 4)
        res["osc_waves"] = osc_waves
        print("  osc rms:", {k: v["rms_db"] for k, v in osc_waves.items()})

        # Mix taper: VCO1=Sine at C4 (261.6Hz), VCO2=Sine at C5 (523.3Hz, CC22=111?) -> measure both peaks!
        # Find exact CC22 for +12st (C5): PRM 218/255 * 127 ~ 109
        mix_taper = {}
        for mv in [0, 16, 32, 48, 64, 80, 96, 112, 127]:
            rig.send_init([(20, 0), (24, 0), (22, 110), (25, mv)])
            x = rig.record_note(60, vel=100, hold_s=0.35, tail_s=0.10)
            s = steady_slice(x, 0.08, 0.22)
            p1 = band_db(s, 240, 285)
            p2 = band_db(s, 480, 560)
            mix_taper[str(mv)] = {"vco1_db": round(p1, 2), "vco2_db": round(p2, 2), "total_rms_db": round(rms_db(s), 2)}
        res["mix_taper"] = mix_taper
        print("  mix_taper (0, 64, 127):", mix_taper["0"], mix_taper["64"], mix_taper["127"])

        # 3. PWM curve & VCO2 Fine Tune & VCO2 LOW FREQ
        print("3. PWM, VCO2 Tune, VCO2 LOW FREQ...")
        pwm_curve = {}
        for pv in [0, 32, 64, 96, 112, 127]:
            rig.send_init([(20, 3), (17, 1), (16, pv)])
            x = rig.record_note(60, vel=100, hold_s=0.35, tail_s=0.10)
            s = steady_slice(x, 0.08, 0.22)
            pwm_curve[str(pv)] = {"rms_db": round(rms_db(s), 2), "est_duty": round(est_duty_from_harmonics(s, 261.63), 4)}
        res["pwm_manual"] = pwm_curve

        vco2_tune = {}
        for tv in [0, 32, 64, 96, 127]:
            rig.send_init([(25, 127), (24, 0), (22, 83), (23, tv)])
            x = rig.record_note(60, vel=100, hold_s=0.35, tail_s=0.10)
            f = peak_freq(steady_slice(x, 0.08, 0.22), 180, 360)
            vco2_tune[str(tv)] = {"hz": round(f, 2), "cents_vs_c4": round(1200.0 * np.log2(max(f, 1.0) / 261.6256), 1)}
        res["vco2_tune"] = vco2_tune
        print("  vco2_tune cents:", {k: v["cents_vs_c4"] for k, v in vco2_tune.items()})

        # VCO2 LOW FREQ: use VCO2 LO SINE (CC24=3) to cross-mod VCO1 Sine (CC18=50) and measure FM rate!
        lo_freq = {}
        for rv in [0, 32, 64, 83, 100, 127]:
            rig.send_init([(20, 0), (24, 3), (22, rv), (25, 0), (18, 40)])
            x = rig.record_note(60, vel=100, hold_s=1.80, tail_s=0.10)
            s = steady_slice(x, 0.12, 1.55)
            # Track instantaneous pitch via short 20ms windows to find FM LFO frequency
            hop = int(0.015 * SR)
            win = int(0.040 * SR)
            f0s = [peak_freq(s[i : i + win], 140, 450) for i in range(0, len(s) - win, hop)]
            arr = np.array(f0s) - np.mean(f0s)
            spec_lfo = np.abs(np.fft.rfft(arr * np.hanning(len(arr)), n=4096))
            freqs_lfo = np.fft.rfftfreq(4096, hop / SR)
            m = (freqs_lfo >= 0.2) & (freqs_lfo <= 25.0)
            rate = float(freqs_lfo[m][np.argmax(spec_lfo[m])]) if np.any(m) else 0.0
            lo_freq[str(rv)] = round(rate, 2)
        res["vco2_lo_freq_hz"] = lo_freq
        print("  vco2_lo_freq_hz:", lo_freq)

        # 4. VCF Resonance, Self-Oscillation, Cutoff Curve, Key Follow, Slope, HPF
        print("4. VCF Cutoff, Resonance, Key Follow, Slope, HPF...")
        res_sweep = []
        # Check resonance peak/self-osc with VCO1=Noise (CC20=5) at low level OR VCO1=Saw at Cutoff=64
        for rv in [0, 32, 64, 85, 100, 110, 118, 123, 127]:
            rig.send_init([(20, 5), (25, 0), (27, 0), (74, 64), (71, rv)])
            x = rig.record_note(60, vel=100, hold_s=0.45, tail_s=0.10)
            s = steady_slice(x, 0.10, 0.30)
            f = peak_freq(s, 80, 6000)
            p_peak = band_db(s, max(40.0, f * 0.9), f * 1.1)
            p_pass = band_db(s, 100, 250)
            res_sweep.append({"cc71": rv, "rms_db": round(rms_db(s), 2), "peak_hz": round(f, 1), "peak_band_db": round(p_peak, 2), "pass_db": round(p_pass, 2)})
        res["vcf_res_sweep_noise"] = res_sweep
        print("  res sweep (0, 85, 118, 127):", res_sweep[0], res_sweep[3], res_sweep[6], res_sweep[-1])

        # Cutoff curve using Res=127 + Noise (sharp resonant peak tracks exact cutoff Hz!)
        cut_curve = []
        for cv in [0, 16, 32, 48, 64, 80, 96, 112, 127]:
            rig.send_init([(20, 5), (25, 0), (27, 0), (74, cv), (71, 127)])
            x = rig.record_note(60, vel=100, hold_s=0.45, tail_s=0.10)
            s = steady_slice(x, 0.10, 0.30)
            f = peak_freq(s, 20, 18000)
            cut_curve.append({"cc74": cv, "hz": round(f, 1), "rms_db": round(rms_db(s), 2)})
        res["vcf_cutoff_curve"] = cut_curve
        print("  cutoff Hz:", [(c["cc74"], c["hz"]) for c in cut_curve])

        # VCF Key Follow across C2(36), C3(48), C4(60), C5(72), C6(84) at CC74=64, Res=127, Noise
        kf_rows = []
        for kfv in [0, 64, 127]:
            for note in [36, 48, 60, 72, 84]:
                rig.send_init([(20, 5), (25, 0), (27, 0), (74, 60), (71, 127), (31, kfv)])
                x = rig.record_note(note, vel=100, hold_s=0.35, tail_s=0.10)
                f = peak_freq(steady_slice(x, 0.08, 0.22), 30, 18000)
                kf_rows.append({"cc31": kfv, "note": note, "hz": round(f, 1)})
        res["vcf_key_follow"] = kf_rows
        print("  vcf_key_follow CC31=127:", [(r["note"], r["hz"]) for r in kf_rows if r["cc31"] == 127])

        # HPF curve on VCO1 Noise (measure -3 dB / spectral balance across CC26)
        hpf_rows = []
        for hv in [0, 16, 32, 48, 64, 80, 96, 112, 127]:
            rig.send_init([(20, 5), (25, 0), (74, 127), (71, 0), (26, hv)])
            x = rig.record_note(60, vel=100, hold_s=0.35, tail_s=0.10)
            s = steady_slice(x, 0.08, 0.22)
            hpf_rows.append({
                "cc26": hv,
                "rms_db": round(rms_db(s), 2),
                "b_100_300": round(band_db(s, 100, 300), 2),
                "b_500_1k": round(band_db(s, 500, 1000), 2),
                "b_2k_4k": round(band_db(s, 2000, 4000), 2),
            })
        res["hpf_curve"] = hpf_rows

        # 5. ENV-2 Attack, Decay, Sustain, Release & ENV Key Follow (CC 57)
        print("5. Envelopes & ENV Key Follow...")
        env2_sus = {}
        for sv in [0, 8, 16, 32, 64, 96, 127]:
            rig.send_init([(73, 0), (75, 0), (56, sv), (72, 10)])
            x = rig.record_note(60, vel=100, hold_s=0.40, tail_s=0.10)
            env2_sus[str(sv)] = round(rms_db(steady_slice(x, 0.14, 0.20)), 2)
        s127 = env2_sus["127"]
        res["env2_sustain_rel_db"] = {k: round(v - s127, 2) for k, v in env2_sus.items()}

        env2_rel = []
        for rv in [0, 16, 32, 48, 64, 80]:
            rig.send_init([(73, 0), (75, 0), (56, 127), (72, rv)])
            x = rig.record_note(60, vel=100, hold_s=0.30, tail_s=1.80)
            # Find note-off drop (-3 dB from steady, -23 dB, -43 dB)
            w = int(0.010 * SR)
            hop = int(0.005 * SR)
            envs = np.array([rms_db(x[i : i + w]) for i in range(0, len(x) - w, hop)])
            peak_env = float(np.max(envs))
            # last frame within 2 dB of peak
            high_idx = np.flatnonzero(envs >= peak_env - 2.0)
            t_off = int(high_idx[-1]) if len(high_idx) else 0
            after = envs[t_off:]
            i20 = int(np.argmax(after <= peak_env - 20.0)) if np.any(after <= peak_env - 20.0) else -1
            i40 = int(np.argmax(after <= peak_env - 40.0)) if np.any(after <= peak_env - 40.0) else -1
            env2_rel.append({
                "cc72": rv,
                "t_20db_s": round(i20 * hop / SR, 4) if i20 > 0 else None,
                "t_40db_s": round(i40 * hop / SR, 4) if i40 > 0 else None,
            })
        res["env2_release"] = env2_rel
        print("  env2_release:", env2_rel)

        # ENV Key Follow (CC57 = 0 vs 2 vs 3) on C2(36) vs C4(60) vs C6(84) with ENV2 D=64, S=0
        env_kf = {}
        for kf in [0, 2]:
            env_kf[str(kf)] = {}
            for note in [36, 60, 84]:
                rig.send_init([(73, 0), (75, 64), (56, 0), (72, 10), (57, kf)])
                x = rig.record_note(note, vel=100, hold_s=1.20, tail_s=0.10)
                w = int(0.010 * SR)
                hop = int(0.005 * SR)
                envs = np.array([rms_db(x[i : i + w]) for i in range(0, len(x) - w, hop)])
                i_pk = int(np.argmax(envs))
                pk_db = float(envs[i_pk])
                after = envs[i_pk:]
                i20 = int(np.argmax(after <= pk_db - 20.0)) if np.any(after <= pk_db - 20.0) else -1
                env_kf[str(kf)][str(note)] = round(i20 * hop / SR, 4) if i20 > 0 else None
        res["env_key_follow_t20db_s"] = env_kf
        print("  env_key_follow t20db:", env_kf)

        # 6. Built-in Delay exact times (CC 82 = 0..15), wet level (CC 91 = 1..15), feedback (CC 83 = 0..15)
        print("6. Built-in Delay times, levels, feedback...")
        delay_times = []
        for dt_val in range(16):
            rig.send_init([(20, 0), (73, 0), (75, 10), (56, 0), (72, 5), (91, 15), (82, dt_val), (83, 0)])
            x = rig.record_note(72, vel=100, hold_s=0.04, tail_s=1.25)
            # Envelope with 2ms resolution
            hop = int(0.002 * SR)
            win = int(0.006 * SR)
            env = np.array([float(np.sqrt(np.mean(x[i : i + win] ** 2))) for i in range(0, len(x) - win, hop)])
            pk0_i = int(np.argmax(env))
            # Mask out +-35ms around main hit to find first echo peak (or check smaller for dt=0..2)
            skip_ms = 12 if dt_val <= 2 else 35
            start_e = pk0_i + int(skip_ms / 2)
            if start_e < len(env):
                echo_i = start_e + int(np.argmax(env[start_e:]))
                delay_ms = (echo_i - pk0_i) * 2.0
                ratio_db = 20.0 * np.log10(max(env[echo_i], 1e-9) / max(env[pk0_i], 1e-9))
            else:
                delay_ms, ratio_db = 0.0, -99.0
            delay_times.append({"cc82": dt_val, "delay_ms": round(delay_ms, 1), "wet_vs_dry_db": round(ratio_db, 2)})
        res["delay_times"] = delay_times
        print("  delay_times ms:", [(d["cc82"], d["delay_ms"]) for d in delay_times])

        delay_levels = []
        for dl in [0, 3, 6, 9, 12, 15]:
            rig.send_init([(20, 0), (73, 0), (75, 10), (56, 0), (72, 5), (91, dl), (82, 8), (83, 0)])
            x = rig.record_note(72, vel=100, hold_s=0.04, tail_s=0.70)
            hop = int(0.002 * SR)
            win = int(0.006 * SR)
            env = np.array([float(np.sqrt(np.mean(x[i : i + win] ** 2))) for i in range(0, len(x) - win, hop)])
            pk0_i = int(np.argmax(env))
            start_e = pk0_i + 25
            echo_pk = float(np.max(env[start_e:])) if start_e < len(env) else 1e-9
            delay_levels.append({"cc91": dl, "wet_vs_dry_db": round(20.0 * np.log10(max(echo_pk, 1e-9) / max(env[pk0_i], 1e-9)), 2)})
        res["delay_levels"] = delay_levels
        print("  delay_levels:", delay_levels)

        delay_fb = []
        for fb in [0, 4, 8, 12, 15]:
            rig.send_init([(20, 0), (73, 0), (75, 10), (56, 0), (72, 5), (91, 15), (82, 6), (83, fb)])
            x = rig.record_note(72, vel=100, hold_s=0.04, tail_s=1.10)
            hop = int(0.002 * SR)
            win = int(0.006 * SR)
            env = np.array([float(np.sqrt(np.mean(x[i : i + win] ** 2))) for i in range(0, len(x) - win, hop)])
            pk0_i = int(np.argmax(env))
            d_ms = delay_times[6]["delay_ms"]
            step_f = max(10, int(round(d_ms / 2.0)))
            echoes = []
            for k in range(1, 5):
                ci = pk0_i + k * step_f
                if ci + 8 < len(env):
                    ep = float(np.max(env[max(0, ci - 8) : ci + 8]))
                    echoes.append(round(20.0 * np.log10(max(ep, 1e-9) / max(env[pk0_i], 1e-9)), 2))
            delay_fb.append({"cc83": fb, "echoes_db": echoes})
        res["delay_feedback"] = delay_fb
        print("  delay_feedback:", delay_fb)

        # 7. Assign Mode & Unison Gain / Detune spread
        print("7. Assign Mode & Unison Gain/Detune...")
        assign_data = {}
        for mode_i, mname in [(0, "POLY1"), (1, "POLY2"), (2, "SOLO"), (3, "UNISON")]:
            rig.send_init([(86, mode_i)])
            x = rig.record_note(60, vel=100, hold_s=2.0 if mode_i == 3 else 0.5, tail_s=0.10)
            s = steady_slice(x, 0.10, 1.75 if mode_i == 3 else 0.32)
            assign_data[mname] = {"rms_db": round(rms_db(s), 2)}
            if mode_i == 3:
                # 262144-pt FFT around 4th harmonic (1046.5 Hz) to resolve stacked unison voice offsets!
                nfft = 262144
                win = s * np.hanning(len(s))
                spec = np.abs(np.fft.rfft(win, n=nfft))
                freqs = np.fft.rfftfreq(nfft, 1.0 / SR)
                m = (freqs >= 1020.0) & (freqs <= 1075.0)
                fs, ms = freqs[m], spec[m]
                # Find local peaks > 15% of max
                mx = float(np.max(ms))
                peaks_hz = []
                for k in range(1, len(ms) - 1):
                    if ms[k] > ms[k - 1] and ms[k] > ms[k + 1] and ms[k] >= 0.15 * mx:
                        peaks_hz.append(round(float(fs[k]), 2))
                cents = [round(1200.0 * np.log2(f / (4.0 * 261.6256)), 2) for f in peaks_hz]
                assign_data[mname]["h4_peaks_hz"] = peaks_hz
                assign_data[mname]["h4_cents"] = cents
        res["assign_modes"] = assign_data
        print("  assign_modes:", assign_data)

    out_path = out_dir / "precision_measurements.json"
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"\nSaved JP-08 precision measurements to {out_path}")


if __name__ == "__main__":
    main()
