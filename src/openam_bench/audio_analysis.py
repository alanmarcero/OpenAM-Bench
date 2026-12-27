"""Audio alignment, calibration gain normalization, and perceptual/DSP differential analysis."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

from .schema import SynthProfile, TestCase, TestSuite

FREQ_BANDS: tuple[tuple[str, float, float], ...] = (
    ("sub", 30.0, 120.0),
    ("low", 120.0, 400.0),
    ("mid", 400.0, 1600.0),
    ("high_mid", 1600.0, 5000.0),
    ("air", 5000.0, 15000.0),
)


@dataclass
class AlignedPair:
    sr: int
    hw_stereo: np.ndarray    # (N, 2) gain-trimmed & onset-aligned
    vsti_stereo: np.ndarray  # (N, 2) onset-aligned
    hw_mono: np.ndarray      # (N,)
    vsti_mono: np.ndarray    # (N,)
    hw_onset_s: float
    vsti_onset_s: float
    latency_ms: float
    gain_trim_db: float


@dataclass
class CaseComparison:
    case_id: str
    name: str
    category: str
    is_calibration: bool
    match_score: float            # 0..100 (100 = identical)
    stft_lsd_db: float            # Log-spectral distance over active STFT frames (dB)
    avg_spectrum_rmse_db: float   # Time-averaged spectrum RMSE (50 Hz..15 kHz, dB)
    level_diff_db: float          # VSTi - HW RMS level diff after calibration trim (dB)
    env_rmse_db: float            # 10 ms RMS envelope RMSE over active frames (dB)
    env_corr: float               # Envelope Pearson correlation (-1..1)
    hw_centroid_hz: float
    vsti_centroid_hz: float
    centroid_diff_oct: float      # log2(vsti_centroid / hw_centroid)
    hw_f0_hz: float | None
    vsti_f0_hz: float | None
    f0_diff_cents: float | None
    hw_stereo_width_db: float
    vsti_stereo_width_db: float
    stereo_width_diff_db: float
    latency_ms: float
    band_diff_db: dict[str, float] = field(default_factory=dict)  # VSTi - HW per band
    hints: list[str] = field(default_factory=list)


def _load_stereo(path: Path, target_sr: int | None = None) -> tuple[np.ndarray, int]:
    data, sr = sf.read(path, dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    if target_sr is not None and sr != target_sr:
        gcd = int(np.gcd(sr, target_sr))
        data = signal.resample_poly(data, target_sr // gcd, sr // gcd, axis=0).astype(np.float32)
        sr = target_sr
    return data, sr


def _remove_dc(stereo: np.ndarray, noise_samples: int) -> np.ndarray:
    n = max(1, min(noise_samples, stereo.shape[0]))
    dc = np.mean(stereo[:n], axis=0, keepdims=True)
    return stereo - dc


def _rms_envelope(mono: np.ndarray, sr: int, win_ms: float = 10.0, hop_ms: float = 2.5) -> tuple[np.ndarray, np.ndarray]:
    win = max(8, int(round(sr * win_ms / 1000.0)))
    hop = max(4, int(round(sr * hop_ms / 1000.0)))
    if len(mono) < win:
        rms = np.array([float(np.sqrt(np.mean(mono**2)))], dtype=np.float64)
        return np.array([0.0]), rms
    sq = mono.astype(np.float64) ** 2
    kernel = np.ones(win, dtype=np.float64) / win
    ma = np.convolve(sq, kernel, mode="valid")
    rms = np.sqrt(np.maximum(ma[::hop], 0.0))
    times = np.arange(len(rms), dtype=np.float64) * (hop / sr)
    return times, rms


def _detect_onset_sample(mono: np.ndarray, sr: int, pre_noise_s: float = 0.08) -> int:
    win = max(16, int(round(sr * 0.002)))  # 2 ms window
    hop = max(4, win // 4)
    sq = mono.astype(np.float64) ** 2
    if len(sq) < win * 2:
        return 0
    ma = np.sqrt(np.maximum(np.convolve(sq, np.ones(win) / win, mode="valid"), 0.0))
    env = ma[::hop]

    noise_frames = max(1, min(len(env) // 4, int(pre_noise_s * sr / hop)))
    noise_floor = float(np.percentile(env[:noise_frames], 95)) if noise_frames > 0 else 0.0
    peak = float(np.max(env))
    if peak < 1e-6:
        return 0

    thresh = max(noise_floor * 5.0, peak * 0.025, 1e-5)
    above = np.flatnonzero(env >= thresh)
    if len(above) == 0:
        return 0
    return int(above[0] * hop)


def _refine_lag_via_envelope(hw_mono: np.ndarray, vsti_mono: np.ndarray, sr: int, max_lag_ms: float = 40.0) -> int:
    hop_ms = 0.25
    _, env_hw = _rms_envelope(hw_mono, sr, win_ms=4.0, hop_ms=hop_ms)
    _, env_vs = _rms_envelope(vsti_mono, sr, win_ms=4.0, hop_ms=hop_ms)
    n = min(len(env_hw), len(env_vs))
    if n < 20:
        return 0
    a = env_hw[:n] - np.mean(env_hw[:n])
    b = env_vs[:n] - np.mean(env_vs[:n])
    if np.linalg.norm(a) < 1e-9 or np.linalg.norm(b) < 1e-9:
        return 0
    corr = signal.correlate(a, b, mode="full")
    lags = signal.correlation_lags(n, n, mode="full")
    max_lag_frames = int(round(max_lag_ms / hop_ms))
    mask = np.abs(lags) <= max_lag_frames
    best_lag_frames = int(lags[mask][int(np.argmax(corr[mask]))])
    return int(round(best_lag_frames * (hop_ms / 1000.0) * sr))


def align_pair(
    hw_path: Path,
    vsti_path: Path,
    case: TestCase,
    profile: SynthProfile,
    gain_trim_linear: float = 1.0,
) -> AlignedPair:
    vsti_raw, sr = _load_stereo(vsti_path)
    if profile.vsti_channel_mode == "left":
        vsti_raw = np.repeat(vsti_raw[:, 0:1], 2, axis=1)
    elif profile.vsti_channel_mode == "right":
        vsti_raw = np.repeat(vsti_raw[:, 1:2], 2, axis=1)
    hw_raw, _ = _load_stereo(hw_path, target_sr=sr)

    # Remove small DC bias from hardware ADC using pre-roll noise window
    hw_raw = _remove_dc(hw_raw, int(profile.pre_roll_s * 0.7 * sr))

    hw_mono_raw = np.mean(hw_raw, axis=1)
    vs_mono_raw = np.mean(vsti_raw, axis=1)

    hw_onset = _detect_onset_sample(hw_mono_raw, sr, pre_noise_s=max(0.03, profile.pre_roll_s * 0.7))
    vs_onset = _detect_onset_sample(vs_mono_raw, sr, pre_noise_s=0.02)

    # Keep 15 ms pre-onset margin so attack transient is intact
    margin = int(round(0.015 * sr))
    hw_start = max(0, hw_onset - margin)
    vs_start = max(0, vs_onset - margin)

    hw_s = hw_raw[hw_start:]
    vs_s = vsti_raw[vs_start:]

    # Fine-align envelopes (handles slow-attack pads where threshold crossing varies slightly)
    lag = _refine_lag_via_envelope(np.mean(hw_s, axis=1), np.mean(vs_s, axis=1), sr, max_lag_ms=35.0)
    if lag > 0 and lag < len(hw_s) - int(0.1 * sr):
        hw_s = hw_s[lag:]
        hw_onset += lag
    elif lag < 0 and (-lag) < len(vs_s) - int(0.1 * sr):
        vs_s = vs_s[-lag:]
        vs_onset += -lag

    max_samples = int(round((case.duration_s + 0.1) * sr))
    n = min(len(hw_s), len(vs_s), max_samples)
    hw_aligned = (hw_s[:n] * gain_trim_linear).astype(np.float32)
    vs_aligned = vs_s[:n].astype(np.float32)

    expected_pre = profile.pre_roll_s
    latency_ms = ((hw_onset / sr) - expected_pre - (vs_onset / sr)) * 1000.0
    gain_trim_db = 20.0 * float(np.log10(max(gain_trim_linear, 1e-9)))

    return AlignedPair(
        sr=sr,
        hw_stereo=hw_aligned,
        vsti_stereo=vs_aligned,
        hw_mono=np.mean(hw_aligned, axis=1),
        vsti_mono=np.mean(vs_aligned, axis=1),
        hw_onset_s=hw_onset / sr,
        vsti_onset_s=vs_onset / sr,
        latency_ms=latency_ms,
        gain_trim_db=gain_trim_db,
    )


def compute_calibration_gain(
    hw_dir: Path,
    vsti_dir: Path,
    suite: TestSuite,
    profile: SynthProfile,
) -> tuple[float, str | None]:
    """Compute a single linear gain multiplier to align hardware preamp level to VSTi output."""
    cal_cases = [c for c in suite.cases if c.is_calibration]
    if not cal_cases:
        cal_cases = list(suite.cases[:1])

    for case in cal_cases:
        hw_p = hw_dir / f"{case.id}.wav"
        vs_p = vsti_dir / f"{case.id}.wav"
        if not (hw_p.exists() and vs_p.exists()):
            continue
        pair = align_pair(hw_p, vs_p, case, profile, gain_trim_linear=1.0)
        hw_m, vs_m = _slice_analysis_window(pair.hw_mono, pair.vsti_mono, pair.sr, case.analysis_window)
        hw_rms = float(np.sqrt(np.mean(hw_m.astype(np.float64) ** 2)))
        vs_rms = float(np.sqrt(np.mean(vs_m.astype(np.float64) ** 2)))
        if hw_rms > 1e-6 and vs_rms > 1e-6:
            return vs_rms / hw_rms, case.id
    return 1.0, None


def _slice_analysis_window(
    a: np.ndarray,
    b: np.ndarray,
    sr: int,
    window: tuple[float, float] | None,
) -> tuple[np.ndarray, np.ndarray]:
    if window is None:
        return a, b
    # Window is relative to onset; aligned signals include 15 ms pre-onset margin
    offset_s = 0.015
    i0 = max(0, int(round((window[0] + offset_s) * sr)))
    i1 = min(len(a), len(b), int(round((window[1] + offset_s) * sr)))
    if i1 - i0 < max(64, int(0.02 * sr)):
        return a, b
    return a[i0:i1], b[i0:i1]


def _estimate_f0_hz(mono: np.ndarray, sr: int, expected_midi_note: int | None) -> float | None:
    if len(mono) < 2048:
        return None
    # Use a steady interior segment if long enough
    start = int(len(mono) * 0.15)
    end = min(len(mono), start + int(0.35 * sr))
    seg = mono[start:end].astype(np.float64)
    if np.sqrt(np.mean(seg**2)) < 1e-4:
        return None

    seg = seg - np.mean(seg)
    nfft = 1 << int(np.ceil(np.log2(len(seg) * 2)))
    spec = np.fft.rfft(seg * np.hanning(len(seg)), n=nfft)
    ac = np.fft.irfft(np.abs(spec) ** 2, n=nfft)[: len(seg)]
    if ac[0] <= 1e-12:
        return None
    ac /= ac[0]

    if expected_midi_note is not None:
        f_exp = 440.0 * (2.0 ** ((expected_midi_note - 69) / 12.0))
        f_min = max(25.0, f_exp / 1.6)
        f_max = min(sr / 4.0, f_exp * 1.6)
    else:
        f_min, f_max = 35.0, 2000.0

    lag_min = max(2, int(sr / f_max))
    lag_max = min(len(ac) - 2, int(sr / f_min))
    if lag_max <= lag_min:
        return None

    peak_idx = lag_min + int(np.argmax(ac[lag_min : lag_max + 1]))
    if ac[peak_idx] < 0.25:
        return None

    # Parabolic interpolation around peak
    y0, y1, y2 = ac[peak_idx - 1], ac[peak_idx], ac[peak_idx + 1]
    denom = y0 - 2.0 * y1 + y2
    delta = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-12 else 0.0
    lag_exact = peak_idx + np.clip(delta, -0.5, 0.5)
    return float(sr / lag_exact)


def _stereo_width_db(stereo: np.ndarray) -> float:
    mid = 0.5 * (stereo[:, 0] + stereo[:, 1])
    side = 0.5 * (stereo[:, 0] - stereo[:, 1])
    mid_rms = float(np.sqrt(np.mean(mid.astype(np.float64) ** 2)))
    side_rms = float(np.sqrt(np.mean(side.astype(np.float64) ** 2)))
    if mid_rms < 1e-7:
        return -60.0
    return float(20.0 * np.log10(max(side_rms / mid_rms, 1e-3)))


def _compute_spectra(
    hw_mono: np.ndarray,
    vsti_mono: np.ndarray,
    sr: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, float, float, float, dict[str, float]]:
    nperseg = min(2048, max(256, len(hw_mono) // 2))
    noverlap = nperseg * 3 // 4
    stft_kw = {"fs": sr, "nperseg": nperseg, "noverlap": noverlap, "window": "hann", "boundary": None, "padded": False}
    freqs, _, z_hw = signal.stft(hw_mono, **stft_kw)
    _, _, z_vs = signal.stft(vsti_mono, **stft_kw)

    mag_hw = np.abs(z_hw)
    mag_vs = np.abs(z_vs)

    # Focus on audible synth range 50 Hz .. 15 kHz
    fmask = (freqs >= 50.0) & (freqs <= 15000.0)
    f_sel = freqs[fmask]
    m_hw = mag_hw[fmask]
    m_vs = mag_vs[fmask]

    # Select active time frames (within 35 dB of peak frame energy)
    frame_energy = np.maximum(np.mean(m_hw**2, axis=0), np.mean(m_vs**2, axis=0))
    peak_e = float(np.max(frame_energy)) if len(frame_energy) else 0.0
    active = frame_energy >= (peak_e * (10.0 ** (-3.5))) if peak_e > 0 else np.ones(len(frame_energy), dtype=bool)
    if not np.any(active):
        active = np.ones(len(frame_energy), dtype=bool)

    # Perceptual floor at -45 dB below spectral peak avoids noise/sidelobe dominance between harmonics
    spec_peak = max(float(np.max(m_hw[:, active])), float(np.max(m_vs[:, active])), 1e-6)
    floor = max(1e-6, spec_peak * (10.0 ** (-45.0 / 20.0)))
    db_hw = 20.0 * np.log10(np.maximum(m_hw[:, active], floor))
    db_vs = 20.0 * np.log10(np.maximum(m_vs[:, active], floor))
    stft_lsd_db = float(np.sqrt(np.mean((db_vs - db_hw) ** 2)))

    # Time-averaged power spectrum over active frames
    pow_hw = np.sqrt(np.mean(m_hw[:, active] ** 2, axis=1))
    pow_vs = np.sqrt(np.mean(m_vs[:, active] ** 2, axis=1))
    avg_hw_db = 20.0 * np.log10(np.maximum(pow_hw, floor))
    avg_vs_db = 20.0 * np.log10(np.maximum(pow_vs, floor))

    # 1/6-octave log-spaced perceptual spectral RMSE (50 Hz .. 15 kHz)
    band_edges = np.geomspace(50.0, 15000.0, 49)
    oct_diffs: list[float] = []
    for lo, hi in zip(band_edges[:-1], band_edges[1:]):
        bm = (f_sel >= lo) & (f_sel < hi)
        if not np.any(bm):
            continue
        eh = float(np.sqrt(np.mean(pow_hw[bm] ** 2)))
        ev = float(np.sqrt(np.mean(pow_vs[bm] ** 2)))
        if max(eh, ev) <= floor * 1.15:
            continue
        oct_diffs.append(20.0 * float(np.log10(max(ev, floor) / max(eh, floor))))
    avg_spec_rmse_db = float(np.sqrt(np.mean(np.square(oct_diffs)))) if oct_diffs else 0.0

    # Compute spectral centroid strictly above perceptual floor so sub-floor ADC hiss/clicks don't skew high frequencies
    c_hw = np.where(pow_hw > floor * 1.15, pow_hw, 0.0)
    c_vs = np.where(pow_vs > floor * 1.15, pow_vs, 0.0)
    hw_cent = float(np.sum(f_sel * c_hw) / (np.sum(c_hw) + 1e-12)) if np.sum(c_hw) > 0 else float(np.sum(f_sel * pow_hw) / (np.sum(pow_hw) + 1e-12))
    vs_cent = float(np.sum(f_sel * c_vs) / (np.sum(c_vs) + 1e-12)) if np.sum(c_vs) > 0 else float(np.sum(f_sel * pow_vs) / (np.sum(pow_vs) + 1e-12))

    # Per-band RMS power differences (VSTi - HW, dB); ignore empty bands below perceptual floor
    band_diff: dict[str, float] = {}
    for bname, flo, fhi in FREQ_BANDS:
        bm = (freqs >= flo) & (freqs < fhi)
        if not np.any(bm):
            band_diff[bname] = 0.0
            continue
        bh = float(np.sqrt(np.mean(mag_hw[bm][:, active] ** 2)))
        bv = float(np.sqrt(np.mean(mag_vs[bm][:, active] ** 2)))
        if max(bh, bv) <= floor * 1.25:
            band_diff[bname] = 0.0
        else:
            band_diff[bname] = float(20.0 * np.log10(max(bv, floor) / max(bh, floor)))

    return f_sel, avg_hw_db, avg_vs_db, stft_lsd_db, avg_spec_rmse_db, hw_cent, vs_cent, band_diff


def _build_hints(
    level_diff_db: float,
    env_rmse_db: float,
    env_corr: float,
    centroid_diff_oct: float,
    f0_diff_cents: float | None,
    band_diff: dict[str, float],
    stereo_width_diff_db: float,
    mono_hardware: bool,
) -> list[str]:
    hints: list[str] = []
    if abs(level_diff_db) >= 2.0:
        direction = "louder" if level_diff_db > 0 else "quieter"
        hints.append(f"Relative output is {level_diff_db:+.1f} dB ({direction}) vs calibration baseline.")
    if f0_diff_cents is not None and abs(f0_diff_cents) >= 8.0:
        hints.append(f"Pitch offset {f0_diff_cents:+.1f} cents vs hardware (check oscillator/transpose/FM scaling).")
    if env_rmse_db >= 3.5 or env_corr < 0.92:
        hints.append(f"Amplitude envelope diverges (RMSE {env_rmse_db:.1f} dB, corr {env_corr:.2f}); check ADSR curves/times.")
    if abs(centroid_diff_oct) >= 0.25:
        bright = "brighter" if centroid_diff_oct > 0 else "darker"
        hints.append(f"VSTi is {bright} by {abs(centroid_diff_oct):.2f} octaves (check cutoff curve or harmonic roll-off).")
    if abs(band_diff.get("air", 0.0)) >= 4.0:
        hints.append(f"5–15 kHz air band differs by {band_diff['air']:+.1f} dB (check DAC/output LPF or anti-aliasing).")
    if abs(band_diff.get("sub", 0.0)) >= 3.5:
        hints.append(f"30–120 Hz sub band differs by {band_diff['sub']:+.1f} dB (check HPF, resonance bass drop, or sub-osc level).")
    if (
        abs(level_diff_db) >= 2.0
        and abs(band_diff.get("sub", 0.0)) >= 4.0
        and abs(band_diff.get("mid", 0.0)) < 1.5
        and abs(band_diff.get("high_mid", 0.0)) < 1.5
    ):
        hints.append(
            "Fundamental/sub diverges while mid/high bands match — likely single-take dual-VCO phase cancellation; verify with multi-take average or single-VCO isolation."
        )
    if not mono_hardware and abs(stereo_width_diff_db) >= 4.0:
        hints.append(f"Stereo width differs by {stereo_width_diff_db:+.1f} dB (check chorus/delay/unison stereo spread).")
    if not hints:
        hints.append("Close match across level, envelope, pitch, and spectrum.")
    return hints


def compare_case(
    hw_path: Path,
    vsti_path: Path,
    case: TestCase,
    profile: SynthProfile,
    gain_trim_linear: float,
) -> tuple[CaseComparison, AlignedPair]:
    pair = align_pair(hw_path, vsti_path, case, profile, gain_trim_linear=gain_trim_linear)
    hw_win, vs_win = _slice_analysis_window(pair.hw_mono, pair.vsti_mono, pair.sr, case.analysis_window)

    # Relative RMS level diff over analysis window (-62 dBFS floor treats ADC noise vs digital silence as mutual mute)
    silence_floor = 8e-4
    hw_rms = float(np.sqrt(np.mean(hw_win.astype(np.float64) ** 2)))
    vs_rms = float(np.sqrt(np.mean(vs_win.astype(np.float64) ** 2)))
    both_win_silent = max(hw_rms, vs_rms) < silence_floor
    level_diff_db = 0.0 if both_win_silent else float(20.0 * np.log10(max(vs_rms, silence_floor) / max(hw_rms, silence_floor)))

    # Envelope comparison over full aligned duration
    _, env_hw = _rms_envelope(pair.hw_mono, pair.sr, win_ms=10.0, hop_ms=2.5)
    _, env_vs = _rms_envelope(pair.vsti_mono, pair.sr, win_ms=10.0, hop_ms=2.5)
    m = min(len(env_hw), len(env_vs))
    env_hw, env_vs = env_hw[:m], env_vs[:m]
    e_peak = max(float(np.max(env_hw)), float(np.max(env_vs)), 1e-6)
    e_active = np.maximum(env_hw, env_vs) >= max(e_peak * 0.02, silence_floor)
    if not np.any(e_active):
        e_active = np.ones(m, dtype=bool)
    e_floor = max(e_peak * 1e-3, silence_floor)
    env_rmse_db = float(
        np.sqrt(
            np.mean(
                (20.0 * np.log10(np.maximum(env_vs[e_active], e_floor))
                 - 20.0 * np.log10(np.maximum(env_hw[e_active], e_floor))) ** 2
            )
        )
    )
    env_corr = 1.0
    if e_peak >= silence_floor and np.std(env_hw) > 1e-9 and np.std(env_vs) > 1e-9:
        env_corr = float(np.corrcoef(env_hw, env_vs)[0, 1])

    # Spectral metrics over analysis window
    stft_lsd_db, avg_spec_rmse_db, hw_cent, vs_cent, centroid_diff_oct = 0.0, 0.0, 0.0, 0.0, 0.0
    band_diff = {bname: 0.0 for bname, _, _ in FREQ_BANDS}
    if not both_win_silent:
        _, _, _, stft_lsd_db, avg_spec_rmse_db, hw_cent, vs_cent, band_diff = _compute_spectra(hw_win, vs_win, pair.sr)
        centroid_diff_oct = float(np.log2(max(vs_cent, 1.0) / max(hw_cent, 1.0)))

    # Pitch comparison
    hw_f0 = _estimate_f0_hz(hw_win, pair.sr, case.expected_midi_note)
    vs_f0 = _estimate_f0_hz(vs_win, pair.sr, case.expected_midi_note)
    f0_diff_cents: float | None = None
    if hw_f0 is not None and vs_f0 is not None and hw_f0 > 0 and vs_f0 > 0:
        f0_diff_cents = float(1200.0 * np.log2(vs_f0 / hw_f0))

    # Stereo width comparison
    hw_sw = _stereo_width_db(pair.hw_stereo)
    vs_sw = _stereo_width_db(pair.vsti_stereo)
    sw_diff = vs_sw - hw_sw

    # Composite similarity score (0..100): smooth penalty combining spectral, envelope, level, and pitch error
    penalty = (
        avg_spec_rmse_db * 3.0
        + stft_lsd_db * 1.5
        + env_rmse_db * 2.5
        + abs(level_diff_db) * 2.0
        + abs(centroid_diff_oct) * 18.0
        + (min(abs(f0_diff_cents), 100.0) * 0.25 if f0_diff_cents is not None else 0.0)
    )
    match_score = float(np.clip(100.0 * np.exp(-penalty / 45.0), 0.0, 100.0))

    hints = _build_hints(
        level_diff_db=level_diff_db,
        env_rmse_db=env_rmse_db,
        env_corr=env_corr,
        centroid_diff_oct=centroid_diff_oct,
        f0_diff_cents=f0_diff_cents,
        band_diff=band_diff,
        stereo_width_diff_db=sw_diff,
        mono_hardware=profile.mono_hardware,
    )

    comp = CaseComparison(
        case_id=case.id,
        name=case.name,
        category=case.category,
        is_calibration=case.is_calibration,
        match_score=round(match_score, 2),
        stft_lsd_db=round(stft_lsd_db, 2),
        avg_spectrum_rmse_db=round(avg_spec_rmse_db, 2),
        level_diff_db=round(level_diff_db, 2),
        env_rmse_db=round(env_rmse_db, 2),
        env_corr=round(env_corr, 4),
        hw_centroid_hz=round(hw_cent, 1),
        vsti_centroid_hz=round(vs_cent, 1),
        centroid_diff_oct=round(centroid_diff_oct, 3),
        hw_f0_hz=round(hw_f0, 2) if hw_f0 is not None else None,
        vsti_f0_hz=round(vs_f0, 2) if vs_f0 is not None else None,
        f0_diff_cents=round(f0_diff_cents, 2) if f0_diff_cents is not None else None,
        hw_stereo_width_db=round(hw_sw, 2),
        vsti_stereo_width_db=round(vs_sw, 2),
        stereo_width_diff_db=round(sw_diff, 2),
        latency_ms=round(pair.latency_ms, 2),
        band_diff_db={k: round(v, 2) for k, v in band_diff.items()},
        hints=hints,
    )
    return comp, pair
