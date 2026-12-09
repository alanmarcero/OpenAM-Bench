"""Generate SH-01A 64-preset full comparison suite (all 64 presets x 5 variations = 321 cases)
with per-preset dynamic release tail room calculated from each patch's EnvRelease parameter."""

from __future__ import annotations

import json
from pathlib import Path

PATCH_DIR = Path(r"C:\Users\Alan\Development\OpenAM01\patches")
SUITES_DIR = Path(__file__).resolve().parents[1] / "suites"

ASSIGN_NAMES = {0: "MONO", 1: "UNISON", 2: "POLY", 3: "CHORD"}
VCA_NAMES = {0: "GATE", 1: "ENV"}
PWM_NAMES = {0: "ENV", 1: "MAN", 2: "LFO"}
PORTA_NAMES = {0: "OFF", 1: "ON", 2: "AUTO"}


def parse_prm(path: Path) -> dict[str, int]:
    kv: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip()
        if v.lstrip("-").isdigit():
            kv[k] = int(v)
    return kv


def release_room_s(kv: dict[str, int], max_room: float = 4.0) -> float:
    """Compute generous release-tail recording room (~3.5 * tau -> ~-30 dB decay) from SH-01A EnvRelease."""
    if kv.get("VcaEnvMode", 1) == 0:
        # GATE mode: immediate VCA release, short room is plenty
        return 0.55
    x = kv.get("EnvRelease", 0) / 255.0
    tau = 0.0025 + 0.28 * x + 1.42 * x * x
    return round(max(0.55, min(max_room, 3.5 * tau)), 2)


def feature_tags(kv: dict[str, int]) -> list[str]:
    tags = [
        f"assign:{ASSIGN_NAMES.get(kv.get('AsgnMode', 0), '?')}",
        f"vca:{VCA_NAMES.get(kv.get('VcaEnvMode', 1), '?')}",
        f"pwm:{PWM_NAMES.get(kv.get('VcoPwmSource', 1), '?')}",
        f"porta:{PORTA_NAMES.get(kv.get('PortamentoMode', 0), '?')}",
        f"lfo_mode:{'ADV' if kv.get('LfoMode', 0) else 'ORIG'}",
        f"noise_mode:{'VAR' if kv.get('NoiseMode', 0) else 'ORIG'}",
    ]
    if kv.get("VcoModDepth", 0) > 0:
        tags.append("has_vco_mod")
    if kv.get("VcfModDepth", 0) > 0:
        tags.append("has_vcf_mod")
    if kv.get("VcfKeyFollow", 0) > 0:
        tags.append("has_vcf_kybd")
    if kv.get("MixSubLevel", 0) > 0:
        tags.append("has_sub")
    if kv.get("MixNoiseLevel", 0) > 0:
        tags.append("has_noise")
    if kv.get("BendDepthVco", 0) > 0 or kv.get("BendDepthVcf", 0) > 0:
        tags.append("has_bender")
    if kv.get("EnvRelease", 0) >= 110:
        tags.append("long_release")
    return tags


def standard_phrase() -> list[dict]:
    """Legato jump (C3->G3) + 3-note chord (C3-E3-G3), ending note-off at t=1.48s."""
    return [
        {"type": "note_on",  "t": 0.02, "note": 48, "vel": 100},
        {"type": "note_on",  "t": 0.38, "note": 55, "vel": 100},
        {"type": "note_off", "t": 0.44, "note": 48, "vel": 0},
        {"type": "note_off", "t": 0.84, "note": 55, "vel": 0},
        {"type": "note_on",  "t": 0.98, "note": 48, "vel": 100},
        {"type": "note_on",  "t": 0.98, "note": 52, "vel": 100},
        {"type": "note_on",  "t": 0.98, "note": 55, "vel": 100},
        {"type": "note_off", "t": 1.48, "note": 48, "vel": 0},
        {"type": "note_off", "t": 1.48, "note": 52, "vel": 0},
        {"type": "note_off", "t": 1.48, "note": 55, "vel": 0},
    ]


def build_all64_full() -> tuple[dict, dict[str, dict]]:
    cases: list[dict] = [
        {
            "id": "cal_init_saw_c4",
            "name": "Calibration: Open Saw C4",
            "category": "calibration",
            "description": "Open-filter sawtooth at C4 for single-scalar hardware gain calibration.",
            "is_calibration": True,
            "use_init_ccs": True,
            "duration_s": 1.0,
            "analysis_window": [0.05, 0.65],
            "events": [{"type": "note", "t": 0.02, "dur": 0.70, "note": 60, "vel": 100}],
        }
    ]
    meta_by_case: dict[str, dict] = {}

    for pc in range(64):
        bank = pc // 8 + 1
        slot = pc % 8 + 1
        kv = parse_prm(PATCH_DIR / f"SH01A_PATCH{bank}_{slot:02d}.PRM")
        tags = feature_tags(kv)
        assign = ASSIGN_NAMES.get(kv.get("AsgnMode", 0), "MONO")
        r_full = release_room_s(kv, max_room=4.0)
        r_var = release_room_s(kv, max_room=2.0)
        pid = f"p{bank}_{slot}"

        # 1. Base preset (full legato + chord + complete release tail)
        c_base = {
            "id": f"{pid}_base",
            "name": f"Preset {bank}-{slot} ({assign}) — Base",
            "category": "base",
            "description": f"Patch {bank}-{slot} untouched | rel_room={r_full:.2f}s | {', '.join(tags)}",
            "use_init_ccs": False,
            "program": pc,
            "duration_s": round(1.48 + r_full, 2),
            "vst_setup_params": {"voices": "4 VOICES"},
            "events": standard_phrase(),
        }
        cases.append(c_base)
        meta_by_case[c_base["id"]] = {"preset": f"{bank}-{slot}", "variation": "base", "tags": tags}

        # 2. Pitch Bend + Mod Wheel
        c_bend = {
            "id": f"{pid}_bend_mod",
            "name": f"Preset {bank}-{slot} — Bend & Mod",
            "category": "bend_mod",
            "description": f"Patch {bank}-{slot} with Pitch Bend (+100%/-100%) and Mod Wheel (CC1=127).",
            "use_init_ccs": False,
            "program": pc,
            "duration_s": round(1.32 + r_var, 2),
            "vst_setup_params": {"voices": "4 VOICES"},
            "events": [
                {"type": "note_on",    "t": 0.02, "note": 55, "vel": 100},
                {"type": "pitch_bend", "t": 0.22, "value": 16383},
                {"type": "pitch_bend", "t": 0.50, "value": 0},
                {"type": "pitch_bend", "t": 0.78, "value": 8192},
                {"type": "cc",         "t": 0.82, "cc": 1, "val": 127},
                {"type": "cc",         "t": 1.28, "cc": 1, "val": 0},
                {"type": "note_off",   "t": 1.32, "note": 55, "vel": 0},
            ],
        }
        cases.append(c_bend)
        meta_by_case[c_bend["id"]] = {"preset": f"{bank}-{slot}", "variation": "bend_mod", "tags": tags}

        # 3. Live Cutoff Sweep + Resonance=75 on top of preset
        c_filt = {
            "id": f"{pid}_filter_sweep",
            "name": f"Preset {bank}-{slot} — Cutoff Sweep",
            "category": "filter_sweep",
            "description": f"Patch {bank}-{slot} with live CC74 cutoff sweep (35->120) and CC71=75.",
            "use_init_ccs": False,
            "program": pc,
            "duration_s": round(1.22 + min(r_var, 1.5), 2),
            "vst_setup_params": {"voices": "4 VOICES"},
            "setup_ccs": [
                {"cc": 74, "val": 35, "name": "Cutoff = 35"},
                {"cc": 71, "val": 75, "name": "Res = 75"},
            ],
            "events": [
                {"type": "note", "t": 0.02, "dur": 1.20, "note": 48, "vel": 100},
                {"type": "cc_ramp", "t": 0.12, "t_end": 1.12, "cc": 74, "start": 35, "end": 120, "steps": 22},
            ],
        }
        cases.append(c_filt)
        meta_by_case[c_filt["id"]] = {"preset": f"{bank}-{slot}", "variation": "filter_sweep", "tags": tags}

        # 4. Wide Octave Range (C2 bass + C5 high)
        c_oct = {
            "id": f"{pid}_octaves",
            "name": f"Preset {bank}-{slot} — C2 & C5",
            "category": "octaves",
            "description": f"Patch {bank}-{slot} across low C2 (36) and high C5 (72).",
            "use_init_ccs": False,
            "program": pc,
            "duration_s": round(1.20 + min(r_var, 1.8), 2),
            "vst_setup_params": {"voices": "4 VOICES"},
            "events": [
                {"type": "note", "t": 0.02, "dur": 0.50, "note": 36, "vel": 100},
                {"type": "note", "t": 0.68, "dur": 0.52, "note": 72, "vel": 100},
            ],
        }
        cases.append(c_oct)
        meta_by_case[c_oct["id"]] = {"preset": f"{bank}-{slot}", "variation": "octaves", "tags": tags}

        # 5. Live Envelope + Cutoff Tweak (fixed medium-short release R=40 -> 0.85s tail room)
        c_env = {
            "id": f"{pid}_env_tweak",
            "name": f"Preset {bank}-{slot} — ADSR/VCF Tweak",
            "category": "env_tweak",
            "description": f"Patch {bank}-{slot} with live ADSR (A=0, D=45, S=30, R=40) and Cutoff=72.",
            "use_init_ccs": False,
            "program": pc,
            "duration_s": 1.85,
            "vst_setup_params": {"voices": "4 VOICES"},
            "setup_ccs": [
                {"cc": 73, "val": 0,  "name": "Attack = 0"},
                {"cc": 75, "val": 45, "name": "Decay = 45"},
                {"cc": 30, "val": 30, "name": "Sustain = 30"},
                {"cc": 72, "val": 40, "name": "Release = 40"},
                {"cc": 74, "val": 72, "name": "Cutoff = 72"},
            ],
            "events": [
                {"type": "note", "t": 0.02, "dur": 0.42, "note": 48, "vel": 100},
                {"type": "note", "t": 0.60, "dur": 0.40, "note": 55, "vel": 100},
            ],
        }
        cases.append(c_env)
        meta_by_case[c_env["id"]] = {"preset": f"{bank}-{slot}", "variation": "env_tweak", "tags": tags}

    suite = {
        "id": "sh01a_all64_full",
        "name": "Roland SH-01A Full 64-Preset x 5-Variation Suite (321 Cases)",
        "profile_id": "sh01a",
        "description": "Every Alan-M SH-01A preset (1-1..8-8) tested across 5 variations with per-preset dynamic release tail room.",
        "cases": cases,
    }
    return suite, meta_by_case


def main() -> None:
    suite, meta = build_all64_full()
    (SUITES_DIR / "sh01a_all64_full.json").write_text(json.dumps(suite, indent=2), encoding="utf-8")
    (SUITES_DIR / "sh01a_all64_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    total_dur_s = sum(c["duration_s"] + 0.65 for c in suite["cases"])
    print(f"Wrote sh01a_all64_full.json ({len(suite['cases'])} cases, est. capture {total_dur_s/60:.1f} min)")


if __name__ == "__main__":
    main()
