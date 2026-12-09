"""Feature-grouped & variation-grouped analysis for the 321-case SH-01A preset comparison."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]


def summarize(session_dir: Path) -> None:
    summary = json.loads((session_dir / "report" / "summary.json").read_text(encoding="utf-8"))
    meta = json.loads((REPO_ROOT / "suites" / "sh01a_all64_meta.json").read_text(encoding="utf-8"))
    hw_meta_p = session_dir / "hw" / "capture_meta.json"
    hw_meta = json.loads(hw_meta_p.read_text(encoding="utf-8")) if hw_meta_p.exists() else {"cases": {}}

    cases = summary["cases"]
    clipped = [cid for cid, info in hw_meta.get("cases", {}).items() if info.get("clipped")]

    print(f"=== SH-01A 64-Preset x 5-Variation Summary ===")
    print(f"Cases compared : {summary['cases_compared']}  (HW clipped: {len(clipped)} {clipped[:8]})")
    print(f"Calibration    : {summary['calibration_case_id']} (gain trim {summary['calibration_gain_trim_db']:+.2f} dB)")
    print(f"Overall Mean   : {summary['mean_match_score']:.1f} / 100")
    print(f"Band Bias (dB) : {summary['suite_band_bias_db']}\n")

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

    print("--- By Variation ---")
    for v in ("base", "bend_mod", "filter_sweep", "octaves", "env_tweak"):
        if v in by_var:
            print(f"  {v:<14s} : {row_stats(by_var[v])}")

    print("\n--- By Feature Tag (Base + Variations) ---")
    tag_rows = sorted(by_tag.items(), key=lambda kv: float(np.mean([x["match_score"] for x in kv[1]])))
    for tag, items in tag_rows:
        print(f"  {tag:<16s} : {row_stats(items)}")

    print("\n--- By Feature Tag (BASE ONLY) ---")
    by_tag_base: dict[str, list[dict]] = defaultdict(list)
    for c in by_var.get("base", []):
        for t in meta[c["case_id"]]["tags"]:
            by_tag_base[t].append(c)
    for tag, items in sorted(by_tag_base.items(), key=lambda kv: float(np.mean([x["match_score"] for x in kv[1]]))):
        print(f"  {tag:<16s} : {row_stats(items)}")

    print("\n--- Worst 15 Presets (Mean Across 5 Variations) ---")
    preset_rows = sorted(by_preset.items(), key=lambda kv: float(np.mean([x["match_score"] for x in kv[1]])))
    for pname, items in preset_rows[:15]:
        tags = [t for t in meta[items[0]["case_id"]]["tags"] if not t.endswith(":OFF") and not t.endswith(":ORIG") and not t.endswith(":ENV") and not t.endswith(":MAN")]
        print(f"  {pname:<5s} : {row_stats(items)} | {', '.join(tags[:5])}")

    print("\n--- Best 10 Presets (Mean Across 5 Variations) ---")
    for pname, items in preset_rows[-10:][::-1]:
        print(f"  {pname:<5s} : {row_stats(items)}")


if __name__ == "__main__":
    sdir = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "sessions" / "sh01a_sh01a_all64_full"
    summarize(sdir)
