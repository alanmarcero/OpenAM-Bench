"""Unit tests for specialized Portamento/Unison diagnostics and multi-synth suite builders."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from openam_bench.diagnostics import (
    _measure_glide_metrics,
    _resolve_unison_harmonic_cluster,
    track_pitch_trajectory,
)
from openam_bench.schema import load_suite
from openam_bench.suite_builders import (
    SUPPORTED_PROFILES,
    build_porta_unison_suite,
    build_preset_bank_suite,
    write_suites,
)


def _synth_saw_from_midi_trajectory(midi_fn: np.ndarray, sr: int) -> np.ndarray:
    """Synthesize a clean band-limited-ish 6-harmonic sawtooth following midi_fn(t)."""
    freqs = 440.0 * (2.0 ** ((midi_fn - 69.0) / 12.0))
    phase = 2.0 * np.pi * np.cumsum(freqs) / sr
    out = np.zeros_like(phase)
    for k in range(1, 7):
        out += np.sin(k * phase) / k
    return (out * 0.4).astype(np.float32)


def test_portamento_rc_exponential_tracking_and_metrics() -> None:
    sr = 44100
    dur = 2.2
    t = np.arange(int(sr * dur)) / sr
    tau_true = 0.200
    t_jump = 0.30
    midi = np.where(
        t < t_jump,
        48.0,
        72.0 - 24.0 * np.exp(-(t - t_jump) / tau_true),
    )
    audio = _synth_saw_from_midi_trajectory(midi, sr)

    times, tracked = track_pitch_trajectory(audio, sr)
    tr = {
        "index": 1,
        "from_note": 48,
        "to_note": 72,
        "interval_st": 24,
        "t_start_s": t_jump,
        "t_end_s": dur - 0.05,
    }
    m = _measure_glide_metrics(times, tracked, tr)

    assert m["t50_s"] is not None
    assert m["t63_s"] is not None
    assert m["t90_s"] is not None
    assert m["ratio_90_50"] is not None
    # Theoretical RC values: t50 = 0.1386s, t63 = 0.200s, t90 = 0.4605s, ratio = 3.322
    assert abs(m["t50_s"] - 0.139) < 0.020
    assert abs(m["t63_s"] - tau_true) < 0.020
    assert abs(m["t90_s"] - 0.461) < 0.030
    assert abs(m["ratio_90_50"] - 3.32) < 0.25


def test_unison_asymmetric_4_voice_detune_resolution() -> None:
    sr = 44100
    dur = 2.0
    t = np.arange(int(sr * dur)) / sr
    f0 = 261.6256  # C4
    target_cents = [-10.0, 0.4, 5.3, 9.7]
    rng = np.random.default_rng(42)
    sig = np.zeros_like(t)
    for c in target_cents:
        fv = f0 * (2.0 ** (c / 1200.0))
        ph0 = rng.uniform(0.0, 2.0 * np.pi)
        for k in range(1, 6):
            sig += np.sin(2.0 * np.pi * k * fv * t + k * ph0) / k

    cluster = _resolve_unison_harmonic_cluster(sig.astype(np.float32), sr, f0, harmonic=4, span_cents=40.0)
    peaks = cluster["peaks_cents"]
    assert len(peaks) == 4
    for got, want in zip(peaks, target_cents):
        assert abs(got - want) < 0.4, f"Expected peak near {want} ct, got {peaks}"
    assert abs(cluster["span_cents"] - 19.7) < 0.6


@pytest.mark.parametrize("profile_id", SUPPORTED_PROFILES)
def test_porta_unison_suite_builders_produce_valid_schema(profile_id: str, tmp_path: Path) -> None:
    written = write_suites(profile_selector=profile_id, kind="porta_unison", suites_dir=tmp_path)
    assert len(written) == 1
    suite = load_suite(written[0])
    assert suite.profile_id == profile_id
    assert len(suite.cases) >= 20
    # Calibration case present
    assert any(c.is_calibration for c in suite.cases)
    # Every portamento case must set anchor_note to prevent hardware cross-case bleed
    porta_cases = [c for c in suite.cases if c.category == "portamento"]
    assert len(porta_cases) >= 10
    for c in porta_cases:
        assert c.anchor_note is not None, f"{profile_id}/{c.id} missing anchor_note"
    # Custom-CC unison cases present with use_init_ccs=True
    uni_cases = [c for c in suite.cases if c.category == "unison"]
    assert len(uni_cases) >= 10
    for c in uni_cases:
        assert c.use_init_ccs is True
        assert len(c.setup_ccs) >= 1


@pytest.mark.parametrize("profile_id", SUPPORTED_PROFILES)
def test_preset_bank_builder_produces_valid_schema(profile_id: str, tmp_path: Path) -> None:
    written = write_suites(profile_selector=profile_id, kind="preset_bank", suites_dir=tmp_path, num_presets=4)
    assert len(written) == 2
    suite_path = [p for p in written if p.name.endswith("_full.json")][0]
    suite = load_suite(suite_path)
    assert suite.profile_id == profile_id
    # 1 calibration + 4 presets * 5 variations = 21 cases
    assert len(suite.cases) == 21
    assert build_porta_unison_suite(profile_id)["id"] == f"{profile_id}_porta_unison"
    raw_suite, meta = build_preset_bank_suite(profile_id, num_presets=2)
    assert len(raw_suite["cases"]) == 11
    assert len(meta) == 10
