"""Command-line interface for OpenAM-Bench."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .ab_reel import build_ab_reel
from .diagnostics import diagnose_session, summarize_preset_bank
from .hw_capture import capture_suite, level_check, list_audio_inputs
from .midi_io import list_midi_inputs, list_midi_outputs
from .report import compare_session
from .schema import load_profile, load_suite
from .suite_builders import SUPPORTED_PROFILES, write_suites
from .vst_render import inspect_vst3, render_suite

REPO_ROOT = Path(__file__).resolve().parents[2]


def _resolve_profile_path(name_or_path: str) -> Path:
    p = Path(name_or_path)
    if p.exists():
        return p
    cand = REPO_ROOT / "profiles" / f"{name_or_path}.json"
    if cand.exists():
        return cand
    raise FileNotFoundError(f"Profile not found: {name_or_path!r} (checked {p} and {cand})")


def _resolve_suite_path(name_or_path: str | None, profile_id: str) -> Path:
    if name_or_path is None:
        cand = REPO_ROOT / "suites" / f"{profile_id}_core.json"
        if cand.exists():
            return cand
        raise FileNotFoundError(f"Default suite not found for profile {profile_id!r}: {cand}")
    p = Path(name_or_path)
    if p.exists():
        return p
    cand = REPO_ROOT / "suites" / f"{name_or_path}.json"
    if cand.exists():
        return cand
    raise FileNotFoundError(f"Suite not found: {name_or_path!r} (checked {p} and {cand})")


def _parse_case_list(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    return [tok.strip() for tok in raw.split(",") if tok.strip()]


def cmd_devices(_: argparse.Namespace) -> int:
    print("=== MIDI Outputs (Windows winmm) ===")
    for p in list_midi_outputs():
        print(f"  [{p.index}] {p.name}")
    print("\n=== MIDI Inputs (Windows winmm) ===")
    for p in list_midi_inputs():
        print(f"  [{p.index}] {p.name}")
    print("\n=== Audio Inputs (sounddevice) ===")
    for d in list_audio_inputs():
        print(f"  [{d.index:2d}] {d.name}  (in={d.max_input_channels}, sr={d.default_samplerate:.0f} Hz, {d.hostapi})")
    return 0


def cmd_level_check(args: argparse.Namespace) -> int:
    profile = load_profile(_resolve_profile_path(args.profile))
    stats = level_check(
        profile=profile,
        midi_port=args.midi_out,
        audio_device=args.audio_in,
        channels=args.channels,
        sample_rate=args.sr,
        note=args.note,
    )
    print(f"Level check ({profile.name}):")
    print(f"  Peak       : {stats['peak_dbfs']:6.1f} dBFS  (target: -14 to -6 dBFS)")
    print(f"  RMS        : {stats['rms_dbfs']:6.1f} dBFS")
    print(f"  Noise floor: {stats['noise_floor_dbfs']:6.1f} dBFS")
    if stats["clipped"]:
        print("  WARNING: Signal clipped! Lower your interface preamp gain.")
    if not stats["clipped"] and stats["peak_dbfs"] < -30.0:
        print("  WARNING: Signal very quiet or silent. Check MIDI channel, port, and audio cable/channels.")
    if stats["noise_floor_dbfs"] > -80.0:
        print("  WARNING: Elevated idle noise floor (> -80 dBFS). Check hidden synth chorus and Windows 'Listen to this device'.")
    return 0


def cmd_capture(args: argparse.Namespace) -> int:
    profile = load_profile(_resolve_profile_path(args.profile))
    suite = load_suite(_resolve_suite_path(args.suite, profile.id), default_channel=profile.midi_channel)
    out = args.session or str(REPO_ROOT / "sessions" / f"{profile.id}_{suite.id}")
    hw_dir = capture_suite(
        profile=profile,
        suite=suite,
        out_dir=out,
        midi_port=args.midi_out,
        audio_device=args.audio_in,
        channels=args.channels,
        sample_rate=args.sr,
        case_ids=_parse_case_list(args.cases),
        cc_pace_ms=args.cc_pace_ms,
        resume=getattr(args, "resume", False),
    )
    print(f"\nSaved hardware captures to: {hw_dir}")
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    profile = load_profile(_resolve_profile_path(args.profile))
    suite = load_suite(_resolve_suite_path(args.suite, profile.id), default_channel=profile.midi_channel)
    out = args.session or str(REPO_ROOT / "sessions" / f"{profile.id}_{suite.id}")
    vsti_dir = render_suite(
        profile=profile,
        suite=suite,
        out_dir=out,
        vst3_path=args.vst3,
        sample_rate=args.sr,
        case_ids=_parse_case_list(args.cases),
    )
    print(f"\nSaved VSTi renders to: {vsti_dir}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    profile = load_profile(_resolve_profile_path(args.profile))
    suite = load_suite(_resolve_suite_path(args.suite, profile.id), default_channel=profile.midi_channel)
    session = args.session or str(REPO_ROOT / "sessions" / f"{profile.id}_{suite.id}")
    summary = compare_session(
        profile=profile,
        suite=suite,
        session_dir=session,
        case_ids=_parse_case_list(args.cases),
        make_plots=not args.no_plots,
        hw_dir_override=getattr(args, "hw_dir", None),
    )
    print(
        f"\nComparison complete ({summary['cases_compared']} cases, mean match: {summary['mean_match_score']:.1f}/100)\n"
        f"  Calibration : {summary['calibration_case_id']} (gain trim {summary['calibration_gain_trim_db']:+.2f} dB)\n"
        f"  Band bias   : {summary['suite_band_bias_db']}\n"
        f"  Report      : {Path(session) / 'report' / 'report.md'}\n"
        f"  JSON        : {Path(session) / 'report' / 'summary.json'}"
    )
    print("\nWorst 5 cases:")
    for c in summary["cases"][:5]:
        print(f"  {c['match_score']:5.1f}/100  {c['case_id']:<28s}  {c['hints'][0]}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    if not args.skip_capture:
        cmd_capture(args)
    cmd_render(args)
    return cmd_compare(args)


def cmd_inspect_vst(args: argparse.Namespace) -> int:
    info = inspect_vst3(args.vst3)
    print(json.dumps(info, indent=2))
    return 0


def cmd_diagnose(args: argparse.Namespace) -> int:
    profile = load_profile(_resolve_profile_path(args.profile))
    suite = load_suite(_resolve_suite_path(args.suite, profile.id), default_channel=profile.midi_channel)
    session = args.session or str(REPO_ROOT / "sessions" / f"{profile.id}_{suite.id}")
    res = diagnose_session(
        profile=profile,
        suite=suite,
        session_dir=session,
        make_plots=not args.no_plots,
    )
    diag_md = Path(session) / "report" / "diagnostics" / "diagnostics.md"
    print(diag_md.read_text(encoding="utf-8"))
    print(f"Diagnostics JSON : {Path(session) / 'report' / 'diagnostics' / 'diagnostics.json'}")
    print(f"Diagnostics MD   : {diag_md}")
    return 0


def cmd_preset_summary(args: argparse.Namespace) -> int:
    profile = load_profile(_resolve_profile_path(args.profile))
    suite_id = args.suite or f"{profile.id}_all64_full"
    session = args.session or str(REPO_ROOT / "sessions" / f"{profile.id}_{suite_id}")
    meta_path = Path(args.meta) if args.meta else (REPO_ROOT / "suites" / f"{suite_id.replace('_full', '')}_meta.json")
    if not meta_path.exists():
        cand = REPO_ROOT / "suites" / f"{profile.id}_all64_meta.json"
        if cand.exists():
            meta_path = cand
    print(summarize_preset_bank(session, meta_path))
    return 0


def cmd_ab_reel(args: argparse.Namespace) -> int:
    profile = load_profile(_resolve_profile_path(args.profile))
    suite = load_suite(_resolve_suite_path(args.suite, profile.id), default_channel=profile.midi_channel)
    session = args.session or str(REPO_ROOT / "sessions" / f"{profile.id}_{suite.id}")
    res = build_ab_reel(
        profile=profile,
        suite=suite,
        session_dir=session,
        out_dir=args.out_dir,
        case_ids=_parse_case_list(args.cases),
        target_rms_dbfs=args.target_rms,
        peak_ceiling_dbfs=args.peak_ceiling,
        cues_dir=args.cues_dir,
        encode_mp3=args.mp3,
        ffmpeg_path=args.ffmpeg,
        hw_dir_override=getattr(args, "hw_dir", None),
    )
    print(
        f"A/B reel complete ({res['cases_included']} cases, {res['duration_s']:.1f} s, "
        f"peak {res['overall_peak_dbfs']:.2f} dBFS, max |ΔRMS| {res['max_delta_rms_db']:.4f} dB)\n"
        f"  WAV       : {res['wav_path']}\n"
        f"  Tracklist : {res['tracklist_path']}"
    )
    if res["mp3_path"]:
        print(f"  MP3       : {res['mp3_path']}")
    return 0


def cmd_build_suites(args: argparse.Namespace) -> int:
    written = write_suites(
        profile_selector=args.profile,
        kind=args.kind,
        suites_dir=args.out_dir,
        num_presets=args.num_presets,
        bank_lsb=args.bank_lsb,
        patch_dir=args.patch_dir,
    )
    for p in written:
        print(f"Wrote: {p}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="openam-bench",
        description="Hardware-in-the-loop MIDI/audio differential test harness for OpenAM synthesizers.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_dev = sub.add_parser("devices", help="List available MIDI outputs and audio inputs.")
    p_dev.set_defaults(func=cmd_devices)

    p_lvl = sub.add_parser("level-check", help="Play one Init note on hardware to calibrate preamp gain.")
    p_lvl.add_argument("--profile", required=True, help="Profile name (sh01a, nl3, jp08) or JSON path.")
    p_lvl.add_argument("--midi-out", required=True, help="MIDI output index or substring (see `devices`).")
    p_lvl.add_argument("--audio-in", required=True, help="Audio input index or substring (see `devices`).")
    p_lvl.add_argument("--channels", default="1,2", help="1-based audio input channels, e.g. '1,2' or '3,4' or '1'.")
    p_lvl.add_argument("--sr", type=int, default=None, help="Override sample rate (Hz).")
    p_lvl.add_argument("--note", type=int, default=60, help="MIDI note number (default 60 = C4).")
    p_lvl.set_defaults(func=cmd_level_check)

    def add_common_suite_args(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--profile", required=True, help="Profile name (sh01a, nl3, jp08) or JSON path.")
        sp.add_argument("--suite", default=None, help="Suite name or JSON path (default: <profile>_core).")
        sp.add_argument("--session", default=None, help="Session directory (default: sessions/<profile>_<suite>).")
        sp.add_argument("--cases", default=None, help="Comma-separated subset of case IDs to process.")
        sp.add_argument("--sr", type=int, default=None, help="Override sample rate (Hz).")

    p_cap = sub.add_parser("capture", help="Play suite MIDI/CCs to physical hardware and record WAVs.")
    add_common_suite_args(p_cap)
    p_cap.add_argument("--midi-out", required=True, help="MIDI output index or substring.")
    p_cap.add_argument("--audio-in", required=True, help="Audio input index or substring.")
    p_cap.add_argument("--channels", default="1,2", help="1-based audio input channels, e.g. '1,2' or '1'.")
    p_cap.add_argument("--cc-pace-ms", type=float, default=2.0, help="Delay between setup CC messages (ms).")
    p_cap.add_argument("--resume", action="store_true", help="Skip cases whose hw/<case>.wav already exists.")
    p_cap.set_defaults(func=cmd_capture)

    p_ren = sub.add_parser("render", help="Render the suite offline through the VST3 plugin.")
    add_common_suite_args(p_ren)
    p_ren.add_argument("--vst3", default=None, help="Override path to .vst3 bundle or binary.")
    p_ren.set_defaults(func=cmd_render)

    p_cmp = sub.add_parser("compare", help="Compare captured hw/ WAVs against rendered vsti/ WAVs and write report.")
    add_common_suite_args(p_cmp)
    p_cmp.add_argument("--hw-dir", default=None, help="Optional shared hw/ WAV directory override.")
    p_cmp.add_argument("--no-plots", action="store_true", help="Skip generating PNG diagnostic plots.")
    p_cmp.set_defaults(func=cmd_compare)

    p_run = sub.add_parser("run", help="Run capture (unless --skip-capture) + render + compare end-to-end.")
    add_common_suite_args(p_run)
    p_run.add_argument("--skip-capture", action="store_true", help="Reuse existing hw/ captures; only re-render and compare.")
    p_run.add_argument("--hw-dir", default=None, help="Optional shared hw/ WAV directory override.")
    p_run.add_argument("--midi-out", default=None, help="MIDI output index or substring (required unless --skip-capture).")
    p_run.add_argument("--audio-in", default=None, help="Audio input index or substring (required unless --skip-capture).")
    p_run.add_argument("--channels", default="1,2", help="1-based audio input channels.")
    p_run.add_argument("--cc-pace-ms", type=float, default=2.0, help="Delay between setup CC messages (ms).")
    p_run.add_argument("--resume", action="store_true", help="Skip already-captured hardware WAVs.")
    p_run.add_argument("--vst3", default=None, help="Override path to .vst3 bundle or binary.")
    p_run.add_argument("--no-plots", action="store_true", help="Skip generating PNG diagnostic plots.")
    p_run.set_defaults(func=cmd_run)

    p_ins = sub.add_parser("inspect-vst", help="List all parameters exposed by a VST3 plugin.")
    p_ins.add_argument("vst3", help="Path to .vst3 bundle or binary.")
    p_ins.set_defaults(func=cmd_inspect_vst)

    p_diag = sub.add_parser("diagnose", help="Run specialized Portamento (f0 trajectory) & Unison (voice detune/gain) diagnostics.")
    add_common_suite_args(p_diag)
    p_diag.add_argument("--no-plots", action="store_true", help="Skip generating diagnostic PNG plots.")
    p_diag.set_defaults(func=cmd_diagnose)

    p_psum = sub.add_parser("preset-summary", help="Group a multi-preset comparison summary by variation, feature tag, and worst/best presets.")
    p_psum.add_argument("--profile", required=True, help="Profile name (sh01a, nl3, jp08) or JSON path.")
    p_psum.add_argument("--suite", default=None, help="Suite ID (default: <profile>_all64_full).")
    p_psum.add_argument("--session", default=None, help="Override session directory.")
    p_psum.add_argument("--meta", default=None, help="Override preset metadata JSON path.")
    p_psum.set_defaults(func=cmd_preset_summary)

    p_ab = sub.add_parser("ab-reel", help="Build a level-normalized 1:1 Hardware vs Plugin A/B WAV/MP3 reel.")
    add_common_suite_args(p_ab)
    p_ab.add_argument("--hw-dir", default=None, help="Optional shared hw/ WAV directory override.")
    p_ab.add_argument("--out-dir", default=None, help="Output directory (default: <session>/ab_comparison).")
    p_ab.add_argument("--target-rms", type=float, default=-18.0, help="Target integrated RMS in dBFS (default: -18.0).")
    p_ab.add_argument("--peak-ceiling", type=float, default=-1.0, help="Symmetric peak ceiling in dBFS (default: -1.0).")
    p_ab.add_argument("--cues-dir", default=None, help="Optional folder of spoken WAV cues (intro.wav, plugin.wav, <case_id>.wav).")
    p_ab.add_argument("--mp3", action="store_true", help="Also encode a 320 kbps chaptered MP3 via ffmpeg.")
    p_ab.add_argument("--ffmpeg", default=None, help="Optional path to ffmpeg executable.")
    p_ab.set_defaults(func=cmd_ab_reel)

    p_bld = sub.add_parser("build-suites", help="Generate reproducible Portamento/Unison and Preset-Bank suites for sh01a, nl3, jp08.")
    p_bld.add_argument("--profile", default="all", choices=[*SUPPORTED_PROFILES, "all"], help="Target synth profile or 'all'.")
    p_bld.add_argument("--kind", default="porta_unison", choices=["porta_unison", "preset_bank", "all"], help="Which suites to generate.")
    p_bld.add_argument("--out-dir", default=None, help="Output directory (default: suites/).")
    p_bld.add_argument("--num-presets", type=int, default=None, help="Override preset count for preset_bank suites.")
    p_bld.add_argument("--bank-lsb", type=int, default=None, help="Optional MIDI Bank Select LSB (CC 32) for preset_bank suites.")
    p_bld.add_argument("--patch-dir", default=None, help="Optional .PRM patch folder (for dynamic SH-01A release tail sizing).")
    p_bld.set_defaults(func=cmd_build_suites)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd == "run" and not args.skip_capture and (not args.midi_out or not args.audio_in):
        parser.error("`run` requires --midi-out and --audio-in unless --skip-capture is set.")
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
