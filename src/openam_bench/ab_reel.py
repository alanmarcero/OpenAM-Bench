"""Build level-normalized 1:1 Hardware-vs-Plugin A/B comparison WAV/MP3 reels."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

from .audio_analysis import align_pair
from .schema import SynthProfile, TestSuite, filter_cases


def _apply_fades(x: np.ndarray, sr: int, fade_in_ms: float = 3.0, fade_out_ms: float = 20.0) -> np.ndarray:
    y = x.copy()
    n = len(y)
    fi = min(n // 2, int(round(fade_in_ms * sr / 1000.0)))
    fo = min(n // 2, int(round(fade_out_ms * sr / 1000.0)))
    if fi > 1:
        y[:fi] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, fi, dtype=np.float64)))
    if fo > 1:
        y[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo, dtype=np.float64)))
    return y


def _fmt_time(sec: float) -> str:
    minutes = int(sec // 60)
    rem = sec - minutes * 60
    return f"{minutes:02d}:{rem:05.2f}"


def _load_cue_wav(path: Path, sr: int, target_rms_db: float = -22.0, ceiling_db: float = -6.0) -> np.ndarray:
    data, cue_sr = sf.read(path, dtype="float64", always_2d=True)
    if cue_sr != sr:
        raise ValueError(f"Cue sample rate {cue_sr} Hz does not match reel sample rate {sr} Hz: {path}")
    mono = np.mean(data, axis=1)
    peak = float(np.max(np.abs(mono)))
    if peak > 1e-6:
        idx = np.flatnonzero(np.abs(mono) >= peak * float(10.0 ** (-48.0 / 20.0)))
        if len(idx) > 0:
            pad = int(round(0.020 * sr))
            mono = mono[max(0, int(idx[0]) - pad) : min(len(mono), int(idx[-1]) + 1 + pad)]
    peak = float(np.max(np.abs(mono)))
    active = mono[np.abs(mono) >= peak * float(10.0 ** (-30.0 / 20.0))]
    rms_src = active if len(active) > 0 else mono
    lvl = float(np.sqrt(np.mean(rms_src.astype(np.float64) ** 2)))
    if lvl > 1e-8:
        mono = mono * (float(10.0 ** (target_rms_db / 20.0)) / lvl)
    peak_after = float(np.max(np.abs(mono)))
    ceil_lin = float(10.0 ** (ceiling_db / 20.0))
    if peak_after > ceil_lin:
        mono = mono * (ceil_lin / peak_after)
    return _apply_fades(mono, sr, fade_in_ms=4.0, fade_out_ms=8.0)


def build_ab_reel(
    profile: SynthProfile,
    suite: TestSuite,
    session_dir: str | Path,
    out_dir: str | Path | None = None,
    case_ids: list[str] | None = None,
    target_rms_dbfs: float = -18.0,
    peak_ceiling_dbfs: float = -1.0,
    cues_dir: str | Path | None = None,
    encode_mp3: bool = False,
    ffmpeg_path: str | Path | None = None,
    hw_dir_override: str | Path | None = None,
) -> dict[str, Any]:
    """Assemble onset-aligned, symmetric-RMS-matched 1:1 HW vs Plugin WAV (and optional MP3) + tracklist."""
    sdir = Path(session_dir)
    hw_dir = Path(hw_dir_override) if hw_dir_override else (sdir / "hw")
    vsti_dir = sdir / "vsti"
    dest_dir = Path(out_dir) if out_dir else (sdir / "ab_comparison")
    dest_dir.mkdir(parents=True, exist_ok=True)

    scores: dict[str, float] = {}
    summary_path = sdir / "report" / "summary.json"
    if summary_path.exists():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        for item in summary.get("cases", []):
            scores[item["case_id"]] = float(item["match_score"])

    selected = filter_cases(suite, case_ids)
    # Exclude pure calibration notes unless the caller explicitly listed them via --cases.
    if case_ids is None:
        selected = [c for c in selected if not c.is_calibration]
    available = [c for c in selected if (hw_dir / f"{c.id}.wav").exists() and (vsti_dir / f"{c.id}.wav").exists()]
    if not available:
        raise FileNotFoundError(f"No matching hw/ and vsti/ WAV pairs found in {sdir}")

    target_rms = float(10.0 ** (target_rms_dbfs / 20.0))
    peak_ceil = float(10.0 ** (peak_ceiling_dbfs / 20.0))
    cues_root = Path(cues_dir) if cues_dir else None

    sr = int(profile.sample_rate)
    segments: list[np.ndarray] = []
    chapters: list[tuple[int, int, str]] = []
    rows: list[dict[str, Any]] = []
    cursor_samples = 0

    for idx, case in enumerate(available):
        pair = align_pair(hw_dir / f"{case.id}.wav", vsti_dir / f"{case.id}.wav", case, profile, gain_trim_linear=1.0)
        if idx == 0:
            sr = pair.sr
            if cues_root and (cues_root / "intro.wav").exists():
                intro_cue = _load_cue_wav(cues_root / "intro.wav", sr)
                segments.extend([np.zeros(int(round(0.30 * sr))), intro_cue, np.zeros(int(round(0.50 * sr)))])
                cursor_samples = sum(len(s) for s in segments)

        hw = pair.hw_mono.astype(np.float64)
        vs = pair.vsti_mono.astype(np.float64)
        hw_raw_rms = float(np.sqrt(np.mean(hw * hw)))
        vs_raw_rms = float(np.sqrt(np.mean(vs * vs)))
        hw_n = hw * (target_rms / max(hw_raw_rms, 1e-12))
        vs_n = vs * (target_rms / max(vs_raw_rms, 1e-12))

        # Apply the same ceiling guard to both clips so HW and VSTi stay at 0.00 dB RMS delta.
        pair_peak = max(float(np.max(np.abs(hw_n))), float(np.max(np.abs(vs_n))))
        guard_db = 0.0
        if pair_peak > peak_ceil:
            scale = peak_ceil / pair_peak
            hw_n *= scale
            vs_n *= scale
            guard_db = float(20.0 * np.log10(max(scale, 1e-12)))

        hw_n = _apply_fades(hw_n, sr)
        vs_n = _apply_fades(vs_n, sr)

        marker_n = max(16, int(round(0.07 * sr)))
        marker_t = np.arange(marker_n, dtype=np.float64) / sr
        marker_amp = float(10.0 ** (-24.0 / 20.0))

        hw_cue = _apply_fades(np.sin(2.0 * np.pi * 660.0 * marker_t) * marker_amp, sr, 6.0, 12.0)
        if cues_root and (cues_root / f"{case.id}.wav").exists():
            hw_cue = _load_cue_wav(cues_root / f"{case.id}.wav", sr)

        vs_cue = _apply_fades(np.sin(2.0 * np.pi * 880.0 * marker_t) * marker_amp, sr, 6.0, 12.0)
        if cues_root and (cues_root / "plugin.wav").exists():
            vs_cue = _load_cue_wav(cues_root / "plugin.wav", sr)

        gap_cue = np.zeros(int(round(0.15 * sr)), dtype=np.float64)
        gap_mid = np.zeros(int(round(0.25 * sr)), dtype=np.float64)
        gap_end = np.zeros(int(round(0.65 * sr)), dtype=np.float64)

        chap_start_s = cursor_samples / sr
        hw_start_s = (cursor_samples + len(hw_cue) + len(gap_cue)) / sr
        vs_start_s = (
            cursor_samples + len(hw_cue) + len(gap_cue) + len(hw_n) + len(gap_mid) + len(vs_cue) + len(gap_cue)
        ) / sr

        for seg in (hw_cue, gap_cue, hw_n, gap_mid, vs_cue, gap_cue, vs_n, gap_end):
            segments.append(seg)
            cursor_samples += len(seg)

        chapters.append((int(round(chap_start_s * 1000)), int(round((cursor_samples / sr) * 1000)), case.name))
        hw_rms_db = float(20.0 * np.log10(max(float(np.sqrt(np.mean(hw_n * hw_n))), 1e-12)))
        vs_rms_db = float(20.0 * np.log10(max(float(np.sqrt(np.mean(vs_n * vs_n))), 1e-12)))
        rows.append({
            "case_id": case.id,
            "name": case.name,
            "score": scores.get(case.id),
            "start_s": chap_start_s,
            "hw_start_s": hw_start_s,
            "vs_start_s": vs_start_s,
            "hw_raw_rms_db": float(20.0 * np.log10(max(hw_raw_rms, 1e-12))),
            "vs_raw_rms_db": float(20.0 * np.log10(max(vs_raw_rms, 1e-12))),
            "guard_db": guard_db,
            "hw_rms_db": hw_rms_db,
            "vs_rms_db": vs_rms_db,
            "delta_rms_db": vs_rms_db - hw_rms_db,
            "hw_peak_db": float(20.0 * np.log10(max(float(np.max(np.abs(hw_n))), 1e-12))),
            "vs_peak_db": float(20.0 * np.log10(max(float(np.max(np.abs(vs_n))), 1e-12))),
        })

    segments.append(np.zeros(int(round(0.40 * sr)), dtype=np.float64))
    mono_out = np.concatenate(segments)
    overall_peak = float(np.max(np.abs(mono_out)))
    overall_peak_db = float(20.0 * np.log10(max(overall_peak, 1e-12)))
    stereo_out = np.column_stack([mono_out, mono_out])

    rng = np.random.default_rng(20261226)
    lsb = 1.0 / 32768.0
    dither = (rng.uniform(-1.0, 1.0, size=stereo_out.shape) + rng.uniform(-1.0, 1.0, size=stereo_out.shape)) * (0.5 * lsb)
    stereo_dithered = np.clip(stereo_out + dither, -1.0, 1.0 - lsb)

    stem = f"{profile.id}_{suite.id}_ab"
    wav_path = dest_dir / f"{stem}.wav"
    sf.write(wav_path, stereo_dithered, sr, subtype="PCM_16")

    mp3_path: Path | None = None
    if encode_mp3:
        ffmpeg_bin = str(ffmpeg_path) if ffmpeg_path else ""
        if not ffmpeg_bin:
            ffmpeg_bin = shutil.which("ffmpeg") or ""
        if not ffmpeg_bin:
            raise FileNotFoundError("ffmpeg not found on PATH; pass --ffmpeg <path> to encode MP3.")
        ffmeta_path = dest_dir / f"{stem}.ffmeta"
        meta_lines = [
            ";FFMETADATA1",
            f"title={profile.name} ({suite.id}) 1:1 A/B Comparison",
            f"album={profile.name}",
            "comment=Onset-aligned and per-case symmetric RMS-normalized Hardware vs Plugin A/B comparison.",
        ]
        for st_ms, en_ms, title in chapters:
            meta_lines.extend(["[CHAPTER]", "TIMEBASE=1/1000", f"START={st_ms}", f"END={en_ms}", f"title={title}"])
        ffmeta_path.write_text("\n".join(meta_lines) + "\n", encoding="utf-8")
        mp3_path = dest_dir / f"{stem}.mp3"
        proc = subprocess.run(
            [
                ffmpeg_bin, "-y", "-i", str(wav_path), "-i", str(ffmeta_path),
                "-map", "0:a", "-map_metadata", "1", "-map_chapters", "1",
                "-c:a", "libmp3lame", "-b:a", "320k", "-id3v2_version", "3", str(mp3_path),
            ],
            capture_output=True,
            text=True,
        )
        ffmeta_path.unlink(missing_ok=True)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed:\n{proc.stderr}")

    total_s = len(mono_out) / sr
    max_delta_db = max(abs(r["delta_rms_db"]) for r in rows)
    guarded = sum(1 for r in rows if r["guard_db"] < -0.01)
    md_lines = [
        f"# {profile.name} — 1:1 Hardware vs Plugin A/B Comparison (`{suite.id}`)",
        "",
        f"- **Cases:** {len(rows)} | **Length:** `{_fmt_time(total_s)}` ({total_s:.1f} s) @ {sr} Hz",
        f"- **Normalization:** `{target_rms_dbfs:.1f} dBFS` RMS target with symmetric `{peak_ceiling_dbfs:.1f} dBFS` peak guard ({guarded} guarded pairs)",
        f"- **Max |ΔRMS|:** `{max_delta_db:.3f} dB` | **Global peak:** `{overall_peak_db:.2f} dBFS`",
        "",
        "| Case | Start | HW | Plugin | Score | Raw HW | Raw VSTi | Final HW | Final VSTi | ΔRMS |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        sc = f"{r['score']:.1f}" if r["score"] is not None else "n/a"
        md_lines.append(
            f"| `{r['case_id']}` | `{_fmt_time(r['start_s'])}` | `{_fmt_time(r['hw_start_s'])}` | `{_fmt_time(r['vs_start_s'])}` "
            f"| {sc} | {r['hw_raw_rms_db']:.1f} dB | {r['vs_raw_rms_db']:.1f} dB "
            f"| {r['hw_rms_db']:.2f} dB | {r['vs_rms_db']:.2f} dB | {r['delta_rms_db']:+.3f} dB |"
        )
    tracklist_path = dest_dir / f"{stem}_tracklist.md"
    tracklist_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return {
        "wav_path": str(wav_path),
        "mp3_path": str(mp3_path) if mp3_path else None,
        "tracklist_path": str(tracklist_path),
        "cases_included": len(rows),
        "duration_s": round(total_s, 2),
        "overall_peak_dbfs": round(overall_peak_db, 2),
        "max_delta_rms_db": round(max_delta_db, 4),
    }
