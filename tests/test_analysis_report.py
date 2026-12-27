"""End-to-end tests for latency alignment, gain calibration, differential metrics, and report generation."""

from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

from openam_bench.ab_reel import build_ab_reel
from openam_bench.audio_analysis import _build_hints
from openam_bench.report import compare_session
from openam_bench.schema import load_profile, load_suite


def _synth_saw(sr: int, dur_s: float, freq_hz: float, cutoff_hz: float, amp: float = 0.4, attack_s: float = 0.005) -> np.ndarray:
    n = int(round(dur_s * sr))
    t = np.arange(n, dtype=np.float64) / sr
    # Band-limited additive sawtooth up to 16 kHz
    y = np.zeros(n, dtype=np.float64)
    k = 1
    while k * freq_hz < min(16000.0, sr * 0.45):
        y += ((-1) ** (k + 1)) * np.sin(2.0 * np.pi * k * freq_hz * t) / k
        k += 1
    y *= 2.0 / np.pi

    if cutoff_hz < 18000.0:
        sos = signal.butter(4, cutoff_hz / (sr * 0.5), btype="low", output="sos")
        y = signal.sosfilt(sos, y)

    env = np.ones(n, dtype=np.float64)
    a_n = max(1, int(round(attack_s * sr)))
    env[:a_n] = np.linspace(0.0, 1.0, a_n)
    rel_start = int(round(0.70 * sr))
    if rel_start < n:
        env[rel_start:] = np.exp(-np.linspace(0.0, 8.0, n - rel_start))
    y = (y * env * amp).astype(np.float32)
    return np.stack([y, y], axis=1)


def test_compare_session_aligns_calibrates_and_ranks_mismatches(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    profile = load_profile(repo_root / "profiles" / "sh01a.json")
    suite = load_suite(repo_root / "suites" / "sh01a_core.json")

    hw_dir = tmp_path / "hw"
    vsti_dir = tmp_path / "vsti"
    hw_dir.mkdir()
    vsti_dir.mkdir()
    sr = 48000

    # Simulated hardware has 0.15s pre-roll + 0.02s note_on offset + 18 ms audio/MIDI round-trip latency + -6 dB preamp scaling
    hw_delay = int(round((profile.pre_roll_s + 0.02 + 0.018) * sr))
    hw_gain = 0.5

    def write_pair(cid: str, hw_sig: np.ndarray, vs_sig: np.ndarray) -> None:
        hw_padded = np.concatenate([np.zeros((hw_delay, 2), dtype=np.float32), hw_sig * hw_gain], axis=0)
        vs_padded = np.concatenate([np.zeros((int(0.02 * sr), 2), dtype=np.float32), vs_sig], axis=0)
        sf.write(hw_dir / f"{cid}.wav", hw_padded, sr, subtype="PCM_24")
        sf.write(vsti_dir / f"{cid}.wav", vs_padded, sr, subtype="PCM_24")

    # 1. Calibration case: identical timbre (only latency + -6 dB gain difference -> should score very high!)
    sig_cal = _synth_saw(sr, 1.0, 261.63, cutoff_hz=15000.0)
    write_pair("cal_init_saw_c4", sig_cal, sig_cal)

    # 2. Mismatched filter cutoff case: HW at 600 Hz, VSTi way too bright at 3500 Hz -> should rank worst!
    hw_filt = _synth_saw(sr, 1.0, 130.81, cutoff_hz=600.0)
    vs_filt = _synth_saw(sr, 1.0, 130.81, cutoff_hz=3500.0)
    write_pair("vcf_cutoff_mid_cc80", hw_filt, vs_filt)

    # 3. Pitch mismatch case: VSTi sharp by +35 cents
    hw_pitch = _synth_saw(sr, 1.0, 65.41, cutoff_hz=12000.0)
    vs_pitch = _synth_saw(sr, 1.0, 65.41 * (2.0 ** (35.0 / 1200.0)), cutoff_hz=12000.0)
    write_pair("osc_saw_c2_bass", hw_pitch, vs_pitch)

    summary = compare_session(
        profile=profile,
        suite=suite,
        session_dir=tmp_path,
        case_ids=["cal_init_saw_c4", "vcf_cutoff_mid_cc80", "osc_saw_c2_bass"],
        make_plots=True,
    )

    assert summary["cases_compared"] == 3
    assert summary["calibration_case_id"] == "cal_init_saw_c4"
    # Hardware was 0.5x (-6.02 dB), so calibration gain trim should be ~+6.0 dB
    assert abs(summary["calibration_gain_trim_db"] - 6.02) < 0.3

    by_id = {c["case_id"]: c for c in summary["cases"]}
    assert by_id["cal_init_saw_c4"]["match_score"] > 95.0
    assert abs(by_id["cal_init_saw_c4"]["latency_ms"] - 18.0) < 2.0
    assert by_id["vcf_cutoff_mid_cc80"]["match_score"] < 55.0
    assert by_id["vcf_cutoff_mid_cc80"]["centroid_diff_oct"] > 0.5
    assert by_id["osc_saw_c2_bass"]["f0_diff_cents"] is not None
    assert abs(by_id["osc_saw_c2_bass"]["f0_diff_cents"] - 35.0) < 3.0

    # Ranked worst first
    assert summary["cases"][0]["case_id"] == "vcf_cutoff_mid_cc80"

    # Artifacts written
    assert (tmp_path / "report" / "summary.json").exists()
    assert (tmp_path / "report" / "report.md").exists()
    assert (tmp_path / "report" / "plots" / "overview.png").exists()
    assert (tmp_path / "report" / "plots" / "vcf_cutoff_mid_cc80.png").exists()

    # Level-normalized 1:1 A/B reel matches HW/VSTi RMS symmetrically without clipping
    reel = build_ab_reel(
        profile=profile,
        suite=suite,
        session_dir=tmp_path,
        case_ids=["vcf_cutoff_mid_cc80", "osc_saw_c2_bass"],
    )
    assert reel["cases_included"] == 2
    assert reel["max_delta_rms_db"] < 0.01
    assert reel["overall_peak_dbfs"] <= -0.95
    assert Path(reel["wav_path"]).exists()
    assert Path(reel["tracklist_path"]).exists()


def test_build_hints_flags_dual_vco_phase_cancellation() -> None:
    hints = _build_hints(
        level_diff_db=4.2,
        env_rmse_db=2.0,
        env_corr=0.96,
        centroid_diff_oct=-0.20,
        f0_diff_cents=0.5,
        band_diff={"sub": 7.5, "low": -0.5, "mid": 0.2, "high_mid": 0.1, "air": 0.0},
        stereo_width_diff_db=0.0,
        mono_hardware=True,
    )
    assert any("dual-VCO phase cancellation" in h for h in hints)


def test_mutual_silence_scores_clean_match(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    profile = load_profile(repo_root / "profiles" / "nl3.json")
    suite = load_suite(repo_root / "suites" / "nl3_osc_waves.json")
    sr = 44100
    hw_dir = tmp_path / "hw"
    vsti_dir = tmp_path / "vsti"
    hw_dir.mkdir()
    vsti_dir.mkdir()

    # Low-level hardware ADC noise floor (-82 dBFS) vs digital VST3 silence (0.0)
    rng = np.random.default_rng(42)
    hw_noise = (rng.standard_normal((sr, 2)) * 8e-5).astype(np.float32)
    vs_zero = np.zeros((sr, 2), dtype=np.float32)
    sf.write(hw_dir / "o1_tri_clip_127.wav", hw_noise, sr, subtype="PCM_24")
    sf.write(vsti_dir / "o1_tri_clip_127.wav", vs_zero, sr, subtype="PCM_24")

    summary = compare_session(
        profile=profile,
        suite=suite,
        session_dir=tmp_path,
        case_ids=["o1_tri_clip_127"],
        make_plots=False,
    )
    case_res = summary["cases"][0]
    assert case_res["level_diff_db"] == 0.0
    assert case_res["env_rmse_db"] == 0.0
    assert case_res["match_score"] >= 99.0
