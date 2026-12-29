"""Integration tests verifying real VST3 offline rendering and CC modulation across all 3 synths."""

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from openam_bench.schema import load_profile, load_suite
from openam_bench.vst_render import _apply_vst_param_value, render_suite

REPO_ROOT = Path(__file__).resolve().parents[1]


def _spectral_centroid(wav_path: Path, t0: float = 0.08, t1: float = 0.55) -> float:
    data, sr = sf.read(wav_path, dtype="float32", always_2d=True)
    mono = np.mean(data, axis=1)
    seg = mono[int(t0 * sr) : int(t1 * sr)]
    win = np.hanning(len(seg))
    mag = np.abs(np.fft.rfft(seg * win))
    freqs = np.fft.rfftfreq(len(seg), 1.0 / sr)
    return float(np.sum(freqs * mag) / (np.sum(mag) + 1e-12))


@pytest.mark.parametrize(
    ("pid", "open_case", "filtered_case", "sweep_case"),
    [
        ("sh01a", "cal_init_saw_c4", "vcf_cutoff_low_cc55", "vcf_cutoff_sweep"),
        ("nl3",   "cal_init_saw_c4", "flt_lp24_mid_res0",   "flt_cutoff_sweep"),
        ("jp08",  "cal_init_saw_c4", "vcf_24db_mid_res0",   "vcf_cutoff_sweep"),
        ("p800",  "cal_init_saw_c4", "vcf_24db_mid_res0",   "vcf_cutoff_sweep"),
    ],
)
def test_vst3_render_and_filter_response(
    tmp_path: Path,
    pid: str,
    open_case: str,
    filtered_case: str,
    sweep_case: str,
) -> None:
    profile = load_profile(REPO_ROOT / "profiles" / f"{pid}.json")
    if not Path(profile.vst3_path).exists():
        pytest.skip(f"Local VST3 not built at {profile.vst3_path}")

    suite = load_suite(REPO_ROOT / "suites" / f"{pid}_core.json", default_channel=profile.midi_channel)
    vsti_dir = render_suite(
        profile=profile,
        suite=suite,
        out_dir=tmp_path,
        case_ids=[open_case, filtered_case, sweep_case],
    )

    open_wav = vsti_dir / f"{open_case}.wav"
    filt_wav = vsti_dir / f"{filtered_case}.wav"
    sweep_wav = vsti_dir / f"{sweep_case}.wav"
    assert open_wav.exists() and filt_wav.exists() and sweep_wav.exists()

    # Open saw must be substantially brighter than mid/low cutoff filtered saw
    c_open = _spectral_centroid(open_wav)
    c_filt = _spectral_centroid(filt_wav)
    assert c_open > c_filt * 1.4, f"{pid}: expected open ({c_open:.1f} Hz) >> filtered ({c_filt:.1f} Hz)"

    # Mid-note cutoff sweep must get brighter from start to end (proves continuous CC ramp works)
    c_early = _spectral_centroid(sweep_wav, t0=0.10, t1=0.35)
    c_late = _spectral_centroid(sweep_wav, t0=1.00, t1=1.30)
    assert c_late > c_early * 1.5, f"{pid}: sweep did not brighten (early={c_early:.1f} Hz, late={c_late:.1f} Hz)"


def test_apply_vst_param_value_rejects_numeric_on_string_choice() -> None:
    class _FakeChoiceParam:
        range = (None, None, None)
        valid_values = ("0 CT", "1 CT", "2 CT")
        raw_value = 0.0

    class _FakePlugin:
        def __init__(self) -> None:
            self.parameters = {"unison_detune": _FakeChoiceParam()}
            self.unison_detune = "0 CT"

    plugin = _FakePlugin()
    _apply_vst_param_value(plugin, "unison_detune", "1 CT")
    assert plugin.unison_detune == "1 CT"

    _apply_vst_param_value(plugin, "unison_detune", 0.5)
    assert plugin.parameters["unison_detune"].raw_value == 0.5

    with pytest.raises(ValueError, match="requires a choice string"):
        _apply_vst_param_value(plugin, "unison_detune", 1)

    with pytest.raises(ValueError, match="Invalid choice"):
        _apply_vst_param_value(plugin, "unison_detune", "99 CT")


def test_vst_param_mode_forwards_standard_performance_ccs() -> None:
    profile = load_profile(REPO_ROOT / "profiles" / "p800.json")
    if not Path(profile.vst3_path).exists():
        pytest.skip(f"Local VST3 not built at {profile.vst3_path}")

    suite = load_suite(REPO_ROOT / "suites" / "p800_wave8_final_ab_verification.json", default_channel=profile.midi_channel)
    sustain_cases = [c for c in suite.cases if c.id == "w8_poly_sustain_pedal_10note_arp_release"]
    assert len(sustain_cases) == 1
