"""Extract quantitative Curtis V3340/V3320/LM13700 analog-physics laws from Pro-800 hardware captures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from scipy import signal

from openam_bench.diagnostics import _est_frame_f0_autocorr

REPO_ROOT = Path(__file__).resolve().parents[1]
SESSIONS_DIR = REPO_ROOT / "sessions"


def _load_mono(wav_path: Path, pre_roll_s: float = 0.15) -> tuple[np.ndarray, int]:
    data, sr = sf.read(wav_path, dtype="float64", always_2d=True)
    mono = data[:, 0]
    dc = float(np.mean(mono[: max(1, int(pre_roll_s * 0.7 * sr))]))
    return mono - dc, sr


def _db(x: float) -> float:
    return float(20.0 * np.log10(max(abs(x), 1e-12)))


def _parabolic_fft_f0_and_harmonics(seg: np.ndarray, sr: int, f_min: float = 80.0, f_max: float = 6000.0) -> dict[str, float]:
    nfft = max(65536, 1 << int(np.ceil(np.log2(len(seg) * 4))))
    win = np.hanning(len(seg))
    win_gain = float(np.sum(win) / 2.0)
    mag = np.abs(np.fft.rfft(seg * win, n=nfft)) / max(win_gain, 1e-12)
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    lo = int(np.searchsorted(freqs, f_min))
    hi = int(np.searchsorted(freqs, f_max))
    pk_rel = int(np.argmax(mag[lo:hi]))
    k = lo + pk_rel
    if 1 <= k < len(mag) - 1 and mag[k] > 1e-12:
        y0, y1, y2 = np.log(max(mag[k - 1], 1e-15)), np.log(max(mag[k], 1e-15)), np.log(max(mag[k + 1], 1e-15))
        denom = y0 - 2.0 * y1 + y2
        delta = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-12 else 0.0
        k_exact = k + float(np.clip(delta, -0.5, 0.5))
        amp1 = float(np.exp(y1 - 0.25 * (y0 - y2) * delta))
    else:
        k_exact = float(k)
        amp1 = float(mag[k])
    f0 = float(k_exact * sr / nfft)

    def harm_amp(mult: int) -> float:
        fh = f0 * mult
        if fh >= 0.48 * sr:
            return 1e-12
        kh = int(round(fh * nfft / sr))
        band = mag[max(0, kh - 4) : min(len(mag), kh + 5)]
        return float(np.max(band)) if len(band) else 1e-12

    h2 = harm_amp(2)
    h3 = harm_amp(3)
    h4 = harm_amp(4)
    return {
        "f0_hz": round(f0, 3),
        "h1_dbfs": round(_db(amp1 / np.sqrt(2.0)), 2),
        "h2_dbc": round(_db(h2) - _db(amp1), 2),
        "h3_dbc": round(_db(h3) - _db(amp1), 2),
        "h4_dbc": round(_db(h4) - _db(amp1), 2),
    }


def analyze_vcf_4pole(hw_dir: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"noise_transfer": {}, "self_osc": {}, "bass_droop": {}, "drive": {}}
    ref_wav = hw_dir / "cal_open_saw_c3.wav"
    if not ref_wav.exists():
        return out
    ref_x, sr = _load_mono(ref_wav)
    ref_seg = ref_x[int(0.28 * sr) : int(0.88 * sr)]
    saw_ref_rms_db = _db(float(np.sqrt(np.mean(ref_seg**2))))
    out["saw_1v_ref_rms_dbfs"] = round(saw_ref_rms_db, 2)

    nz_ref_wav = hw_dir / "noise_ref_open_cut127_res0.wav"
    if nz_ref_wav.exists():
        nz_x, _ = _load_mono(nz_ref_wav)
        nz_seg = nz_x[int(0.28 * sr) : int(2.10 * sr)]
        f_psd, p_ref = signal.welch(nz_seg, fs=sr, nperseg=4096, noverlap=3072)
        p_ref_db = 10.0 * np.log10(np.maximum(p_ref, 1e-18))

        for wav in sorted(hw_dir.glob("noise_cut*_res*.wav")):
            x, _ = _load_mono(wav)
            seg = x[int(0.28 * sr) : int(1.65 * sr)]
            _, p_cur = signal.welch(seg, fs=sr, nperseg=4096, noverlap=3072)
            tf_db = 10.0 * np.log10(np.maximum(p_cur, 1e-18)) - p_ref_db
            # Passband average (80..180 Hz for 1k/3k8, 55..110 Hz for 275 Hz)
            is_low = "cut44" in wav.stem
            pb_mask = (f_psd >= (55.0 if is_low else 80.0)) & (f_psd <= (110.0 if is_low else 180.0))
            pk_mask = (f_psd >= 140.0) & (f_psd <= 8000.0)
            pb_db = float(np.median(tf_db[pb_mask]))
            pk_idx = int(np.argmax(tf_db[pk_mask]))
            pk_db = float(tf_db[pk_mask][pk_idx])
            pk_hz = float(f_psd[pk_mask][pk_idx])
            out["noise_transfer"][wav.stem] = {
                "passband_db": round(pb_db, 2),
                "peak_db": round(pk_db, 2),
                "prominence_db": round(pk_db - pb_db, 2),
                "peak_hz": round(pk_hz, 1),
            }

    for wav in sorted(hw_dir.glob("selfosc_cut*_res*.wav")):
        x, _ = _load_mono(wav)
        seg = x[int(0.32 * sr) : int(0.92 * sr)]
        rms_db = _db(float(np.sqrt(np.mean(seg**2))))
        harms = _parabolic_fft_f0_and_harmonics(seg, sr, f_min=120.0, f_max=7000.0) if rms_db > -52.0 else {}
        out["self_osc"][wav.stem] = {
            "rms_dbfs": round(rms_db, 2),
            "rel_to_1saw_db": round(rms_db - saw_ref_rms_db, 2),
            **harms,
        }

    base_droop_h1: float | None = None
    for wav in sorted(hw_dir.glob("droop_1saw_c2_cut72_res*.wav")):
        x, _ = _load_mono(wav)
        seg = x[int(0.28 * sr) : int(0.85 * sr)]
        rms_db = _db(float(np.sqrt(np.mean(seg**2))))
        harms = _parabolic_fft_f0_and_harmonics(seg, sr, f_min=50.0, f_max=90.0)
        if base_droop_h1 is None:
            base_droop_h1 = harms["h1_dbfs"]
        out["bass_droop"][wav.stem] = {
            "rms_dbfs": round(rms_db, 2),
            "h1_dbfs": harms["h1_dbfs"],
            "h1_droop_db": round(harms["h1_dbfs"] - base_droop_h1, 2),
        }

    for wav in sorted(hw_dir.glob("drive_*_cut67_res*.wav")):
        x, _ = _load_mono(wav)
        seg = x[int(0.28 * sr) : int(0.90 * sr)]
        rms_db = _db(float(np.sqrt(np.mean(seg**2))))
        pk_db = _db(float(np.max(np.abs(seg))))
        harms = _parabolic_fft_f0_and_harmonics(seg, sr, f_min=100.0, f_max=180.0)
        out["drive"][wav.stem] = {
            "rms_dbfs": round(rms_db, 2),
            "peak_dbfs": round(pk_db, 2),
            "crest_db": round(pk_db - rms_db, 2),
            "h1_dbfs": harms["h1_dbfs"],
        }
    return out


def analyze_voice_tolerances(hw_dir: Path) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, period, dur, is_decay in [
        ("rr32_selfosc_cut64_res127", 0.27, 0.17, False),
        ("rr32_selfosc_cut80_res127", 0.27, 0.17, False),
        ("rr32_osca_saw_c4_open", 0.27, 0.17, False),
        ("rr32_osca_saw_c5_open", 0.27, 0.17, False),
        ("rr32_oscb_saw_c4_open", 0.27, 0.17, False),
        ("rr32_vca_perc_decay", 0.38, 0.28, True),
    ]:
        wav = hw_dir / f"{name}.wav"
        if not wav.exists():
            continue
        x, sr = _load_mono(wav)
        pre_s = 0.15
        t0 = 0.05
        f0s: list[float] = []
        levels_db: list[float] = []
        decay_ms_list: list[float] = []

        for i in range(32):
            note_start = pre_s + t0 + i * period
            if not is_decay:
                s0 = int((note_start + 0.035) * sr)
                s1 = int((note_start + dur - 0.015) * sr)
                seg = x[s0:s1]
                levels_db.append(_db(float(np.sqrt(np.mean(seg**2)))))
                h = _parabolic_fft_f0_and_harmonics(seg, sr, f_min=180.0, f_max=2500.0)
                f0s.append(h["f0_hz"])
            else:
                s0 = int((note_start + 0.005) * sr)
                s1 = int((note_start + dur - 0.01) * sr)
                seg = x[s0:s1]
                win = max(16, int(0.006 * sr))
                hop = max(4, win // 4)
                sq = np.convolve(seg**2, np.ones(win) / win, mode="valid")[::hop]
                env_db = 10.0 * np.log10(np.maximum(sq, 1e-14))
                pk_i = int(np.argmax(env_db[: max(1, int(0.04 * sr / hop))]))
                pk_v = float(env_db[pk_i])
                levels_db.append(pk_v)
                below = np.flatnonzero(env_db[pk_i:] <= pk_v - 20.0)
                t20_ms = float(below[0] * hop / sr * 1000.0) if len(below) else float((len(env_db) - pk_i) * hop / sr * 1000.0)
                decay_ms_list.append(t20_ms)

        lvl_mat = np.array(levels_db).reshape(4, 8)
        voice_lvl_mean = np.mean(lvl_mat, axis=0) - float(np.mean(lvl_mat))
        tot_var_lvl = float(np.var(lvl_mat))
        r2_lvl = float(np.var(voice_lvl_mean) / tot_var_lvl) if tot_var_lvl > 1e-12 else 0.0
        entry: dict[str, Any] = {
            "voice_level_offsets_db": [round(float(v), 3) for v in voice_lvl_mean],
            "voice_level_std_db": round(float(np.std(voice_lvl_mean)), 3),
            "voice_level_max_abs_db": round(float(np.max(np.abs(voice_lvl_mean))), 3),
            "level_mod8_r2": round(r2_lvl, 3),
        }
        if not is_decay:
            f_arr = np.array(f0s)
            f_ref = float(np.median(f_arr))
            cents_mat = (1200.0 * np.log2(f_arr / f_ref)).reshape(4, 8)
            voice_ct_mean = np.mean(cents_mat, axis=0) - float(np.mean(cents_mat))
            tot_var_ct = float(np.var(cents_mat))
            r2_ct = float(np.var(voice_ct_mean) / tot_var_ct) if tot_var_ct > 1e-12 else 0.0
            entry.update({
                "median_f0_hz": round(f_ref, 2),
                "voice_pitch_offsets_cents": [round(float(c), 2) for c in voice_ct_mean],
                "voice_pitch_std_cents": round(float(np.std(voice_ct_mean)), 2),
                "voice_pitch_max_abs_cents": round(float(np.max(np.abs(voice_ct_mean))), 2),
                " cycle_jitter_std_cents": round(float(np.sqrt(np.mean(np.var(cents_mat, axis=0)))), 2),
                "pitch_mod8_r2": round(r2_ct, 3),
            })
        else:
            d_mat = np.array(decay_ms_list).reshape(4, 8)
            d_med = float(np.mean(d_mat))
            voice_d_pct = (np.mean(d_mat, axis=0) - d_med) / max(d_med, 1e-6) * 100.0
            tot_var_d = float(np.var(d_mat))
            r2_d = float(np.var(np.mean(d_mat, axis=0)) / tot_var_d) if tot_var_d > 1e-12 else 0.0
            entry.update({
                "mean_t20_decay_ms": round(d_med, 2),
                "voice_decay_offsets_pct": [round(float(p), 2) for p in voice_d_pct],
                "voice_decay_std_pct": round(float(np.std(voice_d_pct)), 2),
                "voice_decay_max_abs_pct": round(float(np.max(np.abs(voice_d_pct))), 2),
                "decay_mod8_r2": round(r2_d, 3),
            })
        out[name] = entry
    return out


def analyze_vco_slop_drift(hw_dir: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"drift": {}, "waveshape": {}}
    for wav in sorted(hw_dir.glob("drift_35s_*.wav")):
        x, sr = _load_mono(wav)
        win = int(0.08 * sr)
        hop = int(0.04 * sr)
        seg_all = x[int(0.35 * sr) : int(34.8 * sr)]
        n_frames = (len(seg_all) - win) // hop
        cents_track: list[float] = []
        f0_track: list[float] = []
        for i in range(n_frames):
            fr = seg_all[i * hop : i * hop + win]
            h = _parabolic_fft_f0_and_harmonics(fr, sr, f_min=110.0, f_max=700.0)
            f0_track.append(h["f0_hz"])
        f_arr = np.array(f0_track, dtype=np.float64)
        f_med = float(np.median(f_arr))
        c_arr = 1200.0 * np.log2(f_arr / f_med)
        # Detrend linear warm-up slope to isolate stationary random wander + also record linear drift rate!
        t_arr = np.arange(len(c_arr)) * (hop / sr)
        slope_ct_per_min = float(np.polyfit(t_arr, c_arr, 1)[0] * 60.0)
        c_detrend = c_arr - np.polyval(np.polyfit(t_arr, c_arr, 1), t_arr)
        ac = np.correlate(c_detrend, c_detrend, mode="full")[len(c_detrend) - 1 :]
        ac /= max(ac[0], 1e-12)
        below_1e = np.flatnonzero(ac <= 1.0 / np.e)
        tau_s = float(below_1e[0] * (hop / sr)) if len(below_1e) else float(len(ac) * (hop / sr))
        out["drift"][wav.stem] = {
            "median_f0_hz": round(f_med, 3),
            "raw_rms_cents": round(float(np.std(c_arr)), 3),
            "raw_p2p_cents": round(float(np.percentile(c_arr, 99) - np.percentile(c_arr, 1)), 3),
            "detrended_rms_cents": round(float(np.std(c_detrend)), 3),
            "detrended_p2p_cents": round(float(np.percentile(c_detrend, 99) - np.percentile(c_detrend, 1)), 3),
            "linear_drift_cents_per_min": round(slope_ct_per_min, 3),
            "autocorr_tau_s": round(tau_s, 3),
        }

    for wav in sorted(hw_dir.glob("wave_*.wav")):
        x, sr = _load_mono(wav)
        seg = x[int(0.28 * sr) : int(1.10 * sr)]
        h = _parabolic_fft_f0_and_harmonics(seg, sr, f_min=55.0, f_max=400.0)
        out["waveshape"][wav.stem] = h
    return out


def analyze_unison_bus(hw_dir: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"vca": {}, "bus": {}, "unison": {}, "output_stage": {}}
    for wav in sorted(hw_dir.glob("vca_*.wav")):
        x, sr = _load_mono(wav)
        seg = x[int(0.28 * sr) : int(0.95 * sr)]
        rms_db = _db(float(np.sqrt(np.mean(seg**2))))
        pk_db = _db(float(np.max(np.abs(seg))))
        out["vca"][wav.stem] = {"rms_dbfs": round(rms_db, 2), "peak_dbfs": round(pk_db, 2), "crest_db": round(pk_db - rms_db, 2)}

    ref_1v_rms: float | None = None
    for tag, n_voices in [("1v", 1), ("2v", 2), ("4v", 4), ("6v", 6), ("8v", 8)]:
        wav = hw_dir / f"bus_poly_{tag}_1saw.wav"
        if not wav.exists():
            continue
        x, sr = _load_mono(wav)
        seg = x[int(0.28 * sr) : int(0.98 * sr)]
        rms = float(np.sqrt(np.mean(seg**2)))
        if ref_1v_rms is None:
            ref_1v_rms = rms
        ideal_db = 10.0 * np.log10(n_voices)
        meas_gain_db = _db(rms) - _db(ref_1v_rms)
        out["bus"][wav.stem] = {
            "rms_dbfs": round(_db(rms), 2),
            "peak_dbfs": round(_db(float(np.max(np.abs(seg)))), 2),
            "gain_vs_1v_db": round(meas_gain_db, 2),
            "compression_vs_sqrtN_db": round(meas_gain_db - ideal_db, 2),
        }
    hot_wav = hw_dir / "bus_poly_8v_2saws_hot.wav"
    if hot_wav.exists() and ref_1v_rms is not None:
        x, sr = _load_mono(hot_wav)
        seg = x[int(0.28 * sr) : int(1.05 * sr)]
        rms = float(np.sqrt(np.mean(seg**2)))
        out["bus"][hot_wav.stem] = {
            "rms_dbfs": round(_db(rms), 2),
            "peak_dbfs": round(_db(float(np.max(np.abs(seg)))), 2),
            "gain_vs_1v_1saw_db": round(_db(rms) - _db(ref_1v_rms), 2),
        }

    for wav in sorted(hw_dir.glob("unison_8v_det*_c3.wav")):
        x, sr = _load_mono(wav)
        seg = x[int(0.28 * sr) : int(2.30 * sr)]
        rms = float(np.sqrt(np.mean(seg**2)))
        pk = float(np.max(np.abs(seg)))
        out["unison"][wav.stem] = {
            "rms_dbfs": round(_db(rms), 2),
            "peak_dbfs": round(_db(pk), 2),
            "crest_db": round(_db(pk) - _db(rms), 2),
            "gain_vs_1v_db": round(_db(rms) - _db(ref_1v_rms), 2) if ref_1v_rms else 0.0,
        }

    # Output-stage AC-coupling HPF corner from 24.5 Hz square flat-top tilt
    sq_wav = hw_dir / "outstage_hpf_sq_24hz.wav"
    if sq_wav.exists():
        x, sr = _load_mono(sq_wav)
        seg = x[int(0.30 * sr) : int(1.10 * sr)]
        f0 = _est_frame_f0_autocorr(seg, sr, fmin=18.0, fmax=45.0) or 24.5
        half_T = 0.5 / f0
        # Measure positive half-cycle exponential decay exp(-t / tau) -> f_c = 1 / (2 * pi * tau)
        zc = np.flatnonzero((seg[:-1] < 0.0) & (seg[1:] >= 0.0))
        droops: list[float] = []
        for idx in zc[:12]:
            s_a = idx + int(0.08 * half_T * sr)
            s_b = idx + int(0.88 * half_T * sr)
            if s_b < len(seg) and seg[s_a] > 1e-4 and seg[s_b] > 1e-4:
                dt = (s_b - s_a) / sr
                tau = dt / max(np.log(seg[s_a] / seg[s_b]), 1e-6)
                fc = 1.0 / (2.0 * np.pi * tau)
                if 0.2 <= fc <= 60.0:
                    droops.append(fc)
        out["output_stage"]["hpf_24hz_sq"] = {
            "f0_hz": round(float(f0), 2),
            "estimated_hpf_corner_hz": round(float(np.median(droops)), 2) if droops else None,
        }

    # Output-stage HF rolloff from C6 (1046.5 Hz) Saw harmonics H1..H19 (compared against ideal 1/n -6.02*log2(n) saw)
    c6_wav = hw_dir / "outstage_lpf_saw_c6.wav"
    if c6_wav.exists():
        x, sr = _load_mono(c6_wav)
        seg = x[int(0.28 * sr) : int(1.10 * sr)]
        nfft = 131072
        mag = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n=nfft))
        freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
        h0 = _parabolic_fft_f0_and_harmonics(seg, sr, f_min=800.0, f_max=1300.0)["f0_hz"]
        excess_rolloff: dict[str, float] = {}
        a1 = 1.0
        for n in range(1, 20):
            fn = h0 * n
            if fn >= 20500.0:
                break
            kn = int(round(fn * nfft / sr))
            an = float(np.max(mag[max(0, kn - 8) : min(len(mag), kn + 9)]))
            if n == 1:
                a1 = max(an, 1e-12)
            ideal_rel_db = -20.0 * np.log10(n)
            meas_rel_db = _db(an) - _db(a1)
            excess_rolloff[f"H{n:02d}_{int(round(fn))}Hz_db"] = round(meas_rel_db - ideal_rel_db, 2)
        out["output_stage"]["saw_c6_hf_rolloff_vs_ideal_1_over_n"] = excess_rolloff
    return out


def main() -> None:
    report = {
        "vcf_4pole": analyze_vcf_4pole(SESSIONS_DIR / "p800_p800_vcf_4pole" / "hw"),
        "voice_tolerances": analyze_voice_tolerances(SESSIONS_DIR / "p800_p800_voice_tolerances" / "hw"),
        "vco_slop_drift": analyze_vco_slop_drift(SESSIONS_DIR / "p800_p800_vco_slop_drift" / "hw"),
        "unison_bus": analyze_unison_bus(SESSIONS_DIR / "p800_p800_unison_bus" / "hw"),
    }
    out_file = SESSIONS_DIR / "p800_physics_fit.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote physics fit report to {out_file}")


if __name__ == "__main__":
    main()
