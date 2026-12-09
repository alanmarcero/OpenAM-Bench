"""Specialized hardware-vs-VSTi DSP diagnostics for Portamento, Unison, and Preset-Bank cloning.

Reusable across all OpenAM-Bench synth profiles (SH-01A, Nord Lead 3, JP-08).
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

from .audio_analysis import AlignedPair, align_pair, compute_calibration_gain, _rms_envelope
from .schema import SynthProfile, TestCase, TestSuite


def _hz_to_midi(hz: float) -> float:
    return float(69.0 + 12.0 * np.log2(max(hz, 1.0) / 440.0))


def _midi_to_hz(midi: float) -> float:
    return float(440.0 * (2.0 ** ((midi - 69.0) / 12.0)))


def _est_frame_f0_autocorr(frame: np.ndarray, sr: int, fmin: float = 45.0, fmax: float = 1800.0) -> float | None:
    """Normalized autocorrelation f0 tracker with first-strong-peak selection to avoid subharmonic jumps."""
    x = frame.astype(np.float64) - np.mean(frame)
    rms = float(np.sqrt(np.mean(x * x)))
    if rms < 1e-4 or len(x) < 128:
        return None
    nfft = 1 << int(np.ceil(np.log2(len(x) * 2)))
    spec = np.fft.rfft(x * np.hanning(len(x)), n=nfft)
    ac = np.fft.irfft(np.abs(spec) ** 2, n=nfft)[: len(x)]
    if ac[0] <= 1e-12:
        return None
    ac /= ac[0]

    # Normalize by triangular window overlap so longer lags aren't attenuated
    norm = np.arange(len(x), 0, -1, dtype=np.float64) / len(x)
    ac = ac / np.maximum(norm, 0.25)

    lag_min = max(2, int(sr / fmax))
    lag_max = min(len(ac) - 2, int(sr / fmin))
    if lag_max <= lag_min:
        return None

    seg = ac[lag_min : lag_max + 1]
    peaks, props = signal.find_peaks(seg, height=0.35, distance=max(2, lag_min // 2))
    if len(peaks) == 0:
        p_rel = int(np.argmax(seg))
        if seg[p_rel] < 0.30:
            return None
        p = lag_min + p_rel
    else:
        max_h = float(np.max(props["peak_heights"]))
        # Pick the shortest lag (highest freq = true fundamental, not 2T subharmonic) within 92% of global max
        good = peaks[props["peak_heights"] >= max_h * 0.92]
        p = lag_min + int(good[0])

    if 1 <= p < len(ac) - 1:
        y0, y1, y2 = ac[p - 1], ac[p], ac[p + 1]
        denom = y0 - 2.0 * y1 + y2
        delta = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-12 else 0.0
        lag_exact = p + float(np.clip(delta, -0.5, 0.5))
    else:
        lag_exact = float(p)
    return float(sr / lag_exact)


def track_pitch_trajectory(
    mono: np.ndarray,
    sr: int,
    fmin: float = 45.0,
    fmax: float = 1800.0,
    win_ms: float = 28.0,
    hop_ms: float = 5.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Track frame-by-frame MIDI pitch over time; returns (times_s, midi_notes with NaN on silence)."""
    win = max(256, int(round(sr * win_ms / 1000.0)))
    hop = max(32, int(round(sr * hop_ms / 1000.0)))
    peak_rms = float(np.sqrt(np.mean(mono.astype(np.float64) ** 2)))
    if peak_rms < 1e-6 or len(mono) < win:
        return np.array([]), np.array([])

    # Compute local RMS threshold relative to max frame RMS
    n_frames = 1 + (len(mono) - win) // hop
    times = (np.arange(n_frames) * hop + win * 0.5) / sr
    frame_rms = np.empty(n_frames, dtype=np.float64)
    for i in range(n_frames):
        seg = mono[i * hop : i * hop + win].astype(np.float64)
        frame_rms[i] = np.sqrt(np.mean(seg * seg))
    thresh = max(float(np.max(frame_rms)) * 0.05, 1e-4)

    midi_track = np.full(n_frames, np.nan, dtype=np.float64)
    for i in range(n_frames):
        if frame_rms[i] < thresh:
            continue
        f0 = _est_frame_f0_autocorr(mono[i * hop : i * hop + win], sr, fmin=fmin, fmax=fmax)
        if f0 is not None and fmin <= f0 <= fmax:
            midi_track[i] = _hz_to_midi(f0)

    # Light 3-frame median filter to reject single-frame octave glitches
    valid = np.isfinite(midi_track)
    if np.sum(valid) >= 5:
        cleaned = midi_track.copy()
        for i in range(1, n_frames - 1):
            if np.isfinite(midi_track[i - 1]) and np.isfinite(midi_track[i]) and np.isfinite(midi_track[i + 1]):
                cleaned[i] = float(np.median([midi_track[i - 1], midi_track[i], midi_track[i + 1]]))
        midi_track = cleaned
    return times, midi_track


def _extract_note_transitions(case: TestCase) -> list[dict[str, Any]]:
    """Extract sequential note-to-note transitions from a test case's MIDI events."""
    note_ons = [ev for ev in case.events if ev.kind == "note_on" and ev.vel > 0]
    if len(note_ons) < 2:
        return []
    t_first = note_ons[0].t
    transitions: list[dict[str, Any]] = []
    for i in range(len(note_ons) - 1):
        n0 = note_ons[i].note
        n1 = note_ons[i + 1].note
        if n0 == n1:
            continue
        # Time relative to first note onset (+15 ms alignment margin)
        t_start = (note_ons[i + 1].t - t_first) + 0.015
        t_end = (note_ons[i + 2].t - t_first) + 0.015 if i + 2 < len(note_ons) else (case.duration_s - t_first)
        transitions.append({
            "index": i + 1,
            "from_note": int(n0),
            "to_note": int(n1),
            "interval_st": int(n1 - n0),
            "t_start_s": round(float(t_start), 4),
            "t_end_s": round(float(t_end), 4),
        })
    return transitions


def _measure_glide_metrics(times: np.ndarray, midi: np.ndarray, tr: dict[str, Any]) -> dict[str, float | None]:
    """Measure t10, t50, t63 (tau), t90, and shape ratio (t90/t50) for one transition."""
    n0 = float(tr["from_note"])
    n1 = float(tr["to_note"])
    span = n1 - n0
    if abs(span) < 0.5:
        return {}
    t0 = tr["t_start_s"]
    t1 = tr["t_end_s"]
    # Look in [t0 - 0.02, t1 - 0.02]
    mask = (times >= max(0.0, t0 - 0.02)) & (times <= t1 - 0.02) & np.isfinite(midi)
    if np.sum(mask) < 4:
        return {"t10_s": None, "t50_s": None, "t63_s": None, "t90_s": None, "ratio_90_50": None, "end_note": None}

    ts = times[mask]
    ms = midi[mask]
    frac = (ms - n0) / span  # 0.0 at start note -> 1.0 at target note

    # Detect actual glide onset as first sample leaving 3% of span (or t0 if instant)
    crossed_start = np.flatnonzero(frac >= 0.03)
    t_onset = float(ts[crossed_start[0]]) if len(crossed_start) > 0 else float(t0)
    # Clamp onset close to scheduled t0 (within ±35 ms)
    if abs(t_onset - t0) > 0.045:
        t_onset = float(t0)

    def cross_time(target_frac: float) -> float | None:
        above = (ts >= t_onset - 0.005) & (frac >= target_frac)
        # Require 2 consecutive frames (10 ms) when available to reject single-frame attack transients
        if len(above) >= 2:
            sustained = np.flatnonzero(above[:-1] & above[1:])
            idx = sustained if len(sustained) > 0 else np.flatnonzero(above)
        else:
            idx = np.flatnonzero(above)
        if len(idx) == 0:
            return None
        k = int(idx[0])
        if k > 0 and frac[k] > frac[k - 1] and frac[k - 1] < target_frac:
            alpha = (target_frac - frac[k - 1]) / (frac[k] - frac[k - 1])
            tk = ts[k - 1] + alpha * (ts[k] - ts[k - 1])
        else:
            tk = ts[k]
        return round(float(max(0.0, tk - t_onset)), 4)

    t10 = cross_time(0.10)
    t50 = cross_time(0.50)
    t63 = cross_time(0.6321)
    t90 = cross_time(0.90)
    ratio = round(t90 / t50, 3) if (t90 is not None and t50 is not None and t50 >= 0.015) else None
    end_note = round(float(np.median(ms[-min(5, len(ms)):])), 2)
    return {
        "t10_s": t10,
        "t50_s": t50,
        "t63_s": t63,
        "t90_s": t90,
        "ratio_90_50": ratio,
        "end_note": end_note,
    }


def analyze_portamento_case(
    pair: AlignedPair,
    case: TestCase,
    plot_path: Path | None = None,
) -> dict[str, Any]:
    """Compare HW vs VSTi pitch trajectories on a portamento test case."""
    t_hw, m_hw = track_pitch_trajectory(pair.hw_mono, pair.sr)
    t_vs, m_vs = track_pitch_trajectory(pair.vsti_mono, pair.sr)
    n = min(len(t_hw), len(t_vs))
    t = t_hw[:n]
    mh, mv = m_hw[:n], m_vs[:n]

    both = np.isfinite(mh) & np.isfinite(mv)
    if np.any(both):
        diff = mv[both] - mh[both]
        pitch_rmse_st = float(np.sqrt(np.mean(diff**2)))
        max_abs_err_st = float(np.max(np.abs(diff)))
        mean_err_st = float(np.mean(diff))
    else:
        pitch_rmse_st = float("nan")
        max_abs_err_st = float("nan")
        mean_err_st = float("nan")

    transitions_out = []
    for tr in _extract_note_transitions(case):
        hw_g = _measure_glide_metrics(t, mh, tr)
        vs_g = _measure_glide_metrics(t, mv, tr)
        transitions_out.append({**tr, "hw": hw_g, "vsti": vs_g})

    if plot_path is not None and n > 0:
        plot_path.parent.mkdir(parents=True, exist_ok=True)
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6.2), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
        ax1.plot(t, mh, label="Hardware", linewidth=1.8, color="#1f77b4")
        ax1.plot(t, mv, label="VSTi", linewidth=1.5, linestyle="--", color="#ff7f0e")
        for tr in transitions_out:
            ax1.axvline(tr["t_start_s"], color="gray", linestyle=":", alpha=0.5)
        ax1.set_ylabel("MIDI Pitch (semitones)")
        ax1.set_title(
            f"{case.id} — {case.name}  |  Pitch RMSE: {pitch_rmse_st:.2f} st  (Max err: {max_abs_err_st:.2f} st)",
            fontweight="bold",
        )
        ax1.grid(True, alpha=0.3)
        ax1.legend(loc="best")

        err = np.where(both, mv - mh, np.nan)
        ax2.plot(t, err, color="#d62728", linewidth=1.2)
        ax2.axhline(0.0, color="black", linewidth=0.8, alpha=0.6)
        ax2.set_xlabel("Time (s)")
        ax2.set_ylabel("VSTi - HW (st)")
        ax2.grid(True, alpha=0.3)
        fig.tight_layout()
        fig.savefig(plot_path, dpi=120)
        plt.close(fig)

    return {
        "case_id": case.id,
        "name": case.name,
        "pitch_rmse_st": round(pitch_rmse_st, 3) if np.isfinite(pitch_rmse_st) else None,
        "max_abs_err_st": round(max_abs_err_st, 3) if np.isfinite(max_abs_err_st) else None,
        "mean_err_st": round(mean_err_st, 3) if np.isfinite(mean_err_st) else None,
        "transitions": transitions_out,
    }


def _resolve_unison_harmonic_cluster(
    mono: np.ndarray,
    sr: int,
    f0_hz: float,
    harmonic: int = 4,
    span_cents: float = 45.0,
) -> dict[str, Any]:
    """Use ultra-high-res zero-padded FFT around a harmonic to resolve individual unison voice cents."""
    x = mono.astype(np.float64) - np.mean(mono)
    nfft = max(1 << 18, 1 << int(np.ceil(np.log2(len(x) * 4))))  # >= 262144 (~0.17 Hz @ 44.1k)
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)

    fc = f0_hz * harmonic
    flo = fc * (2.0 ** (-span_cents / 1200.0))
    fhi = fc * (2.0 ** (+span_cents / 1200.0))
    mask = (freqs >= flo) & (freqs <= fhi)
    if np.sum(mask) < 10:
        return {"peaks_cents": [], "span_cents": 0.0, "rms_spread_cents": 0.0}

    f_sub = freqs[mask]
    s_sub = spec[mask]
    cents_axis = 1200.0 * np.log2(f_sub / fc)
    s_max = float(np.max(s_sub))
    if s_max < 1e-9:
        return {"peaks_cents": [], "span_cents": 0.0, "rms_spread_cents": 0.0}

    # Spectral power-weighted centroid & RMS spread in cents around harmonic
    w = (s_sub / s_max) ** 2
    w_mask = w >= 0.01  # -20 dB below harmonic peak
    w_sel = w[w_mask]
    c_sel = cents_axis[w_mask]
    mean_c = float(np.sum(w_sel * c_sel) / np.sum(w_sel))
    rms_spread = float(np.sqrt(np.sum(w_sel * (c_sel - mean_c) ** 2) / np.sum(w_sel)))

    # Individual voice peaks (at least 1.5 cents apart and >= 18% of peak amplitude)
    df = freqs[1] - freqs[0]
    min_dist_bins = max(2, int(round((fc * (2.0 ** (1.5 / 1200.0) - 1.0)) / df)))
    pks, props = signal.find_peaks(s_sub, height=s_max * 0.18, distance=min_dist_bins, prominence=s_max * 0.05)
    # Keep top 6 peaks by height, then sort by cent offset
    if len(pks) > 6:
        top = np.argsort(props["peak_heights"])[-6:]
        pks = np.sort(pks[top])
    pk_cents = [round(float(cents_axis[p]), 2) for p in pks]
    pk_rel_db = [round(float(20.0 * np.log10(s_sub[p] / s_max + 1e-9)), 1) for p in pks]
    span = round(float(max(pk_cents) - min(pk_cents)), 2) if len(pk_cents) >= 2 else 0.0

    return {
        "harmonic": harmonic,
        "center_hz": round(fc, 2),
        "peaks_cents": pk_cents,
        "peaks_rel_db": pk_rel_db,
        "span_cents": span,
        "mean_offset_cents": round(mean_c, 2),
        "rms_spread_cents": round(rms_spread, 2),
        "_axis_cents": cents_axis,
        "_mag_db": 20.0 * np.log10(np.maximum(s_sub / s_max, 1e-4)),
    }


def analyze_unison_case(
    pair: AlignedPair,
    case: TestCase,
    mono_ref_hw_rms: float | None = None,
    mono_ref_vs_rms: float | None = None,
    plot_path: Path | None = None,
) -> dict[str, Any]:
    """Compare HW vs VSTi unison level, crest factor, beating depth, and individual voice detune."""
    sr = pair.sr
    if case.analysis_window is not None:
        i0 = max(0, int(round((case.analysis_window[0] + 0.015) * sr)))
        i1 = min(len(pair.hw_mono), len(pair.vsti_mono), int(round((case.analysis_window[1] + 0.015) * sr)))
        hw = pair.hw_mono[i0:i1]
        vs = pair.vsti_mono[i0:i1]
    else:
        hw = pair.hw_mono
        vs = pair.vsti_mono

    def basic_stats(x: np.ndarray, mono_ref: float | None) -> dict[str, float]:
        rms = float(np.sqrt(np.mean(x.astype(np.float64) ** 2)))
        pk = float(np.max(np.abs(x)))
        rms_db = 20.0 * float(np.log10(max(rms, 1e-9)))
        pk_db = 20.0 * float(np.log10(max(pk, 1e-9)))
        _, env = _rms_envelope(x, sr, win_ms=15.0, hop_ms=4.0)
        act = env[env >= float(np.max(env)) * 0.2] if len(env) and np.max(env) > 0 else env
        beat_std_db = float(np.std(20.0 * np.log10(np.maximum(act, 1e-6)))) if len(act) > 4 else 0.0
        out = {
            "rms_dbfs": round(rms_db, 2),
            "peak_dbfs": round(pk_db, 2),
            "crest_db": round(pk_db - rms_db, 2),
            "beating_std_db": round(beat_std_db, 2),
        }
        if mono_ref is not None and mono_ref > 1e-9:
            out["vs_mono_db"] = round(20.0 * float(np.log10(max(rms, 1e-9) / mono_ref)), 2)
        return out

    hw_st = basic_stats(hw, mono_ref_hw_rms)
    vs_st = basic_stats(vs, mono_ref_vs_rms)
    lvl_diff_db = round(vs_st["rms_dbfs"] - hw_st["rms_dbfs"], 2)

    result: dict[str, Any] = {
        "case_id": case.id,
        "name": case.name,
        "level_diff_db": lvl_diff_db,
        "hw": hw_st,
        "vsti": vs_st,
    }

    if case.expected_midi_note is not None:
        f0 = _midi_to_hz(case.expected_midi_note)
        # Pick harmonic around ~1–3 kHz for clearest cent resolution without noise
        harm = 8 if case.expected_midi_note <= 42 else (4 if case.expected_midi_note <= 66 else 3)
        c_hw = _resolve_unison_harmonic_cluster(hw, sr, f0, harmonic=harm, span_cents=40.0)
        c_vs = _resolve_unison_harmonic_cluster(vs, sr, f0, harmonic=harm, span_cents=40.0)
        c_hw_h1 = _resolve_unison_harmonic_cluster(hw, sr, f0, harmonic=1, span_cents=40.0)
        c_vs_h1 = _resolve_unison_harmonic_cluster(vs, sr, f0, harmonic=1, span_cents=40.0)

        if plot_path is not None and "_axis_cents" in c_hw and "_axis_cents" in c_vs:
            plot_path.parent.mkdir(parents=True, exist_ok=True)
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6.2))
            ax1.plot(c_hw["_axis_cents"], c_hw["_mag_db"], label=f"HW H{harm} (peaks: {c_hw['peaks_cents']})", linewidth=1.6)
            ax1.plot(c_vs["_axis_cents"], c_vs["_mag_db"], label=f"VSTi H{harm} (peaks: {c_vs['peaks_cents']})", linewidth=1.3, linestyle="--")
            ax1.set_xlim(-35, 35)
            ax1.set_ylim(-35, 2)
            ax1.set_xlabel(f"Offset from ideal H{harm} ({f0*harm:.1f} Hz) [cents]")
            ax1.set_ylabel("Magnitude (dB rel peak)")
            ax1.set_title(
                f"{case.id} — Unison Detune Cluster (Lvl diff: {lvl_diff_db:+.2f} dB, "
                f"HW spread {c_hw['rms_spread_cents']:.1f}c vs VSTi {c_vs['rms_spread_cents']:.1f}c)",
                fontweight="bold",
            )
            ax1.grid(True, alpha=0.3)
            ax1.legend(loc="lower center", fontsize=8.5)

            t_e, e_hw = _rms_envelope(hw, sr, win_ms=15.0, hop_ms=4.0)
            _, e_vs = _rms_envelope(vs, sr, win_ms=15.0, hop_ms=4.0)
            m = min(len(e_hw), len(e_vs))
            ax2.plot(t_e[:m], 20.0 * np.log10(np.maximum(e_hw[:m], 1e-6)), label=f"HW RMS (std {hw_st['beating_std_db']:.2f} dB)", linewidth=1.5)
            ax2.plot(t_e[:m], 20.0 * np.log10(np.maximum(e_vs[:m], 1e-6)), label=f"VSTi RMS (std {vs_st['beating_std_db']:.2f} dB)", linewidth=1.3, linestyle="--")
            ax2.set_xlabel("Time in sustained window (s)")
            ax2.set_ylabel("Level (dBFS)")
            ax2.grid(True, alpha=0.3)
            ax2.legend(loc="best")
            fig.tight_layout()
            fig.savefig(plot_path, dpi=120)
            plt.close(fig)

        for d in (c_hw, c_vs, c_hw_h1, c_vs_h1):
            d.pop("_axis_cents", None)
            d.pop("_mag_db", None)
        result["detune_high_harm"] = {"hw": c_hw, "vsti": c_vs}
        result["detune_h1"] = {"hw": c_hw_h1, "vsti": c_vs_h1}

    return result


def diagnose_session(
    profile: SynthProfile,
    suite: TestSuite,
    session_dir: str | Path,
    make_plots: bool = True,
) -> dict[str, Any]:
    """Run specialized Portamento & Unison diagnostics across all matching cases in a session."""
    sdir = Path(session_dir)
    hw_dir = sdir / "hw"
    vsti_dir = sdir / "vsti"
    diag_dir = sdir / "report" / "diagnostics"
    diag_dir.mkdir(parents=True, exist_ok=True)

    gain_trim, cal_id = compute_calibration_gain(hw_dir, vsti_dir, suite, profile)

    # Extract MONO calibration reference RMS (after calibration gain trim) for UNISON-vs-MONO gain reporting
    mono_hw_rms: float | None = None
    mono_vs_rms: float | None = None
    for c in suite.cases:
        if c.id == cal_id:
            hp, vp = hw_dir / f"{c.id}.wav", vsti_dir / f"{c.id}.wav"
            if hp.exists() and vp.exists():
                cal_pair = align_pair(hp, vp, c, profile, gain_trim_linear=gain_trim)
                i0 = max(0, int(round(((c.analysis_window[0] if c.analysis_window else 0.1) + 0.015) * cal_pair.sr)))
                i1 = min(len(cal_pair.hw_mono), int(round(((c.analysis_window[1] if c.analysis_window else 0.8) + 0.015) * cal_pair.sr)))
                mono_hw_rms = float(np.sqrt(np.mean(cal_pair.hw_mono[i0:i1].astype(np.float64) ** 2)))
                mono_vs_rms = float(np.sqrt(np.mean(cal_pair.vsti_mono[i0:i1].astype(np.float64) ** 2)))
            break

    porta_results: list[dict[str, Any]] = []
    unison_results: list[dict[str, Any]] = []

    for case in suite.cases:
        hp = hw_dir / f"{case.id}.wav"
        vp = vsti_dir / f"{case.id}.wav"
        if not (hp.exists() and vp.exists()):
            continue
        is_porta = case.category == "portamento" or "porta" in case.id
        is_unison = case.category == "unison" or case.id.startswith("uni_")
        if not (is_porta or is_unison):
            continue
        pair = align_pair(hp, vp, case, profile, gain_trim_linear=gain_trim)
        if is_porta:
            p_plot = (diag_dir / f"{case.id}_pitch.png") if make_plots else None
            porta_results.append(analyze_portamento_case(pair, case, plot_path=p_plot))
        if is_unison:
            u_plot = (diag_dir / f"{case.id}_unison.png") if (make_plots and case.expected_midi_note is not None) else None
            unison_results.append(
                analyze_unison_case(pair, case, mono_ref_hw_rms=mono_hw_rms, mono_ref_vs_rms=mono_vs_rms, plot_path=u_plot)
            )

    out = {
        "profile_id": profile.id,
        "suite_id": suite.id,
        "calibration_case_id": cal_id,
        "calibration_gain_trim_db": round(20.0 * float(np.log10(max(gain_trim, 1e-9))), 2),
        "portamento": porta_results,
        "unison": unison_results,
    }
    (diag_dir / "diagnostics.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    # Write concise Markdown diagnostic report
    md = [
        f"# Specialized Diagnostics: {profile.name} (`{suite.id}`)",
        "",
        f"- **Calibration:** `{cal_id}` (gain trim `{out['calibration_gain_trim_db']:+.2f} dB`)",
        "",
    ]
    if porta_results:
        md.extend([
            "## Portamento Pitch Trajectory Comparison",
            "",
            "| Case | Pitch RMSE | Max Err | Glide 1 HW (t50 / t63 / t90 / r) | Glide 1 VSTi (t50 / t63 / t90 / r) | Glide 2 HW t63 vs VSTi t63 |",
            "|---|---:|---:|---|---|---|",
        ])
        for r in porta_results:
            trs = r["transitions"]
            def fmt_g(g: dict) -> str:
                if not g:
                    return "-"
                f = lambda v: f"{v:.3f}s" if v is not None else "-"
                rr = f"{g['ratio_90_50']:.2f}" if g.get("ratio_90_50") is not None else "-"
                return f"{f(g.get('t50_s'))} / {f(g.get('t63_s'))} / {f(g.get('t90_s'))} / {rr}"
            g1_hw = fmt_g(trs[0]["hw"]) if len(trs) >= 1 else "-"
            g1_vs = fmt_g(trs[0]["vsti"]) if len(trs) >= 1 else "-"
            g2 = "-"
            if len(trs) >= 2:
                h2 = trs[1]["hw"].get("t63_s")
                v2 = trs[1]["vsti"].get("t63_s")
                g2 = f"{h2 if h2 is not None else '-'}s vs {v2 if v2 is not None else '-'}s"
            md.append(
                f"| `{r['case_id']}` | {r['pitch_rmse_st']:.2f} st | {r['max_abs_err_st']:.2f} st | {g1_hw} | {g1_vs} | {g2} |"
            )
        md.append("")

    if unison_results:
        md.extend([
            "## Unison Gain, Beating & Voice Detune Comparison",
            "",
            "| Case | Lvl Diff (VS-HW) | HW vs MONO | VSTi vs MONO | HW Crest / Beat | VSTi Crest / Beat | Detune Span (HW vs VSTi) |",
            "|---|---:|---:|---:|---|---|---|",
        ])
        for r in unison_results:
            hw_m = f"{r['hw']['vs_mono_db']:+.2f} dB" if "vs_mono_db" in r["hw"] else "-"
            vs_m = f"{r['vsti']['vs_mono_db']:+.2f} dB" if "vs_mono_db" in r["vsti"] else "-"
            det = "-"
            if "detune_high_harm" in r:
                dh = r["detune_high_harm"]["hw"]
                dv = r["detune_high_harm"]["vsti"]
                det = f"{dh['span_cents']:.1f}c (rms {dh['rms_spread_cents']:.1f}c) vs {dv['span_cents']:.1f}c (rms {dv['rms_spread_cents']:.1f}c)"
            md.append(
                f"| `{r['case_id']}` | {r['level_diff_db']:+.2f} dB | {hw_m} | {vs_m} | "
                f"{r['hw']['crest_db']:.1f} / {r['hw']['beating_std_db']:.2f} dB | "
                f"{r['vsti']['crest_db']:.1f} / {r['vsti']['beating_std_db']:.2f} dB | {det} |"
            )
        md.append("")

    (diag_dir / "diagnostics.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return out


def summarize_preset_bank(session_dir: str | Path, meta_path: str | Path) -> str:
    """Group a multi-preset session summary.json by variation, feature tag, and worst/best presets."""
    sdir = Path(session_dir)
    summary = json.loads((sdir / "report" / "summary.json").read_text(encoding="utf-8"))
    meta = json.loads(Path(meta_path).read_text(encoding="utf-8"))
    hw_meta_p = sdir / "hw" / "capture_meta.json"
    hw_meta = json.loads(hw_meta_p.read_text(encoding="utf-8")) if hw_meta_p.exists() else {"cases": {}}

    cases = summary["cases"]
    clipped = [cid for cid, info in hw_meta.get("cases", {}).items() if info.get("clipped")]

    lines = [
        f"=== Preset-Bank Summary ({summary['suite_id']}) ===",
        f"Cases compared : {summary['cases_compared']}  (HW clipped: {len(clipped)} {clipped[:8]})",
        f"Calibration    : {summary['calibration_case_id']} (gain trim {summary['calibration_gain_trim_db']:+.2f} dB)",
        f"Overall Mean   : {summary['mean_match_score']:.1f} / 100",
        f"Band Bias (dB) : {summary['suite_band_bias_db']}",
        "",
    ]

    by_var: dict[str, list[dict]] = defaultdict(list)
    by_tag: dict[str, list[dict]] = defaultdict(list)
    by_preset: dict[str, list[dict]] = defaultdict(list)

    for c in cases:
        m = meta.get(c["case_id"])
        if not m:
            continue
        by_var[m["variation"]].append(c)
        by_preset[m["preset"]].append(c)
        for t in m["tags"]:
            by_tag[t].append(c)

    def row_stats(items: list[dict]) -> str:
        sc = float(np.mean([x["match_score"] for x in items]))
        sp = float(np.mean([x["avg_spectrum_rmse_db"] for x in items]))
        en = float(np.mean([x["env_rmse_db"] for x in items]))
        lv = float(np.mean([x["level_diff_db"] for x in items]))
        ct = float(np.mean([x["centroid_diff_oct"] for x in items]))
        return f"n={len(items):3d} | score={sc:5.1f} | spec={sp:4.1f} dB | env={en:4.1f} dB | lvl={lv:+5.1f} dB | cent={ct:+5.2f} oct"

    lines.append("--- By Variation ---")
    for v in ("base", "bend_mod", "filter_sweep", "octaves", "env_tweak"):
        if v in by_var:
            lines.append(f"  {v:<14s} : {row_stats(by_var[v])}")

    lines.append("\n--- By Feature Tag (All Variations) ---")
    for tag, items in sorted(by_tag.items(), key=lambda kv: float(np.mean([x["match_score"] for x in kv[1]]))):
        lines.append(f"  {tag:<16s} : {row_stats(items)}")

    lines.append("\n--- Worst 15 Presets ---")
    preset_rows = sorted(by_preset.items(), key=lambda kv: float(np.mean([x["match_score"] for x in kv[1]])))
    for pname, items in preset_rows[:15]:
        tags = [t for t in meta[items[0]["case_id"]]["tags"] if not t.endswith(":OFF") and not t.endswith(":ORIG")]
        lines.append(f"  {pname:<5s} : {row_stats(items)} | {', '.join(tags[:5])}")

    lines.append("\n--- Best 10 Presets ---")
    for pname, items in preset_rows[-10:][::-1]:
        lines.append(f"  {pname:<5s} : {row_stats(items)}")

    return "\n".join(lines)
