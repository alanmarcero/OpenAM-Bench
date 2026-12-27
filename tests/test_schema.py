"""Validate all shipped profiles and test suites."""

from pathlib import Path

import pytest

from openam_bench.schema import load_profile, load_suite
from openam_bench.vst_render import inspect_vst3, resolve_vst3_binary

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("pid", ["sh01a", "nl3", "jp08"])
def test_profile_and_suite_load_cleanly(pid: str) -> None:
    profile = load_profile(REPO_ROOT / "profiles" / f"{pid}.json")
    suite = load_suite(REPO_ROOT / "suites" / f"{pid}_core.json", default_channel=profile.midi_channel)

    assert profile.id == pid
    assert suite.profile_id == pid
    assert len(suite.cases) >= 12
    assert any(c.is_calibration for c in suite.cases)

    # Every event must encode cleanly to MIDI bytes
    for case in suite.cases:
        assert case.duration_s > 0
        assert len(case.events) >= 2
        for ev in case.events:
            raw = ev.to_bytes()
            assert len(raw) >= 2


@pytest.mark.parametrize("pid", ["sh01a", "nl3", "jp08"])
def test_profile_vst_params_exist_in_local_plugin(pid: str) -> None:
    profile = load_profile(REPO_ROOT / "profiles" / f"{pid}.json")
    vst_path = Path(profile.vst3_path)
    if not vst_path.exists():
        pytest.skip(f"Local VST3 not built at {vst_path}")

    binary = resolve_vst3_binary(vst_path)
    info = inspect_vst3(binary)
    available = set(info["parameters"].keys())

    for param_name in profile.vst_init_params:
        assert param_name in available, f"{pid}: vst_init_params key {param_name!r} missing from {binary}"

    for cc, mapping in profile.cc_to_vst_param.items():
        assert mapping.param in available, f"{pid}: CC {cc} maps to missing param {mapping.param!r}"

    # Prevent stale saved plugin session state from leaking global unison/voice/chorus settings into renders.
    mapped_params = {m.param for m in profile.cc_to_vst_param.values()} | set(profile.vst_init_params.keys())
    required_global = [
        p for p in available
        if (p.startswith("unison_") or p in ("voices", "chorus", "key_mode")) and p not in mapped_params
    ]
    assert not required_global, f"{pid}: unpinned global VST3 params risk saved-state leaks: {required_global}"
