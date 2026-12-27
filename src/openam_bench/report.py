"""Diagnostic plotting and Markdown/JSON report generation for hardware vs VSTi comparisons."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

from .audio_analysis import (
    FREQ_BANDS,
    AlignedPair,
    CaseComparison,
    _compute_spectra,
    _rms_envelope,
    _slice_analysis_window,
    compare_case,
    compute_calibration_gain,
)
from .schema import SynthProfile, TestCase, TestSuite, filter_cases


def _plot_case_figure(comp: CaseComparison, pair: AlignedPair, case: TestCase, out_png: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13, 8), dpi=120)
    fig.suptitle(
        f"{comp.case_id} — {comp.name}  |  Match: {comp.match_score:.1f}/100  "
        f"(Spec RMSE: {comp.avg_spectrum_rmse_db:.1f} dB, Env RMSE: {comp.env_rmse_db:.1f} dB, "
        f"Lvl: {comp.level_diff_db:+.1f} dB)",
        fontsize=11,
        fontweight="bold",
    )

    # Panel 1: Envelope overlay
    ax_env = axes[0, 0]
    t_hw, e_hw = _rms_envelope(pair.hw_mono, pair.sr, win_ms=10.0, hop_ms=2.5)
    t_vs, e_vs = _rms_envelope(pair.vsti_mono, pair.sr, win_ms=10.0, hop_ms=2.5)
    ax_env.plot(t_hw, 20.0 * np.log10(np.maximum(e_hw, 1e-5)), label="Hardware", color="#1f77b4", lw=1.6)
    ax_env.plot(t_vs, 20.0 * np.log10(np.maximum(e_vs, 1e-5)), label="VSTi", color="#ff7f0e", lw=1.4, ls="--")
    ax_env.set_title("RMS Envelope (Aligned & Gain-Calibrated)")
    ax_env.set_xlabel("Time (s)")
    ax_env.set_ylabel("Level (dBFS)")
    ax_env.set_ylim(-65, 3)
    ax_env.grid(True, alpha=0.3)
    ax_env.legend(loc="upper right")

    # Panel 2: Time-averaged spectrum
    ax_sp = axes[0, 1]
    hw_win, vs_win = _slice_analysis_window(pair.hw_mono, pair.vsti_mono, pair.sr, case.analysis_window)
    f_sel, avg_hw_db, avg_vs_db, _, _, _, _, _ = _compute_spectra(hw_win, vs_win, pair.sr)
    ax_sp.semilogx(f_sel, avg_hw_db, label="Hardware", color="#1f77b4", lw=1.5)
    ax_sp.semilogx(f_sel, avg_vs_db, label="VSTi", color="#ff7f0e", lw=1.3, alpha=0.9)
    ax_sp.set_title(
        f"Average Spectrum (HW cent {comp.hw_centroid_hz:.0f} Hz vs VSTi {comp.vsti_centroid_hz:.0f} Hz)"
    )
    ax_sp.set_xlabel("Frequency (Hz)")
    ax_sp.set_ylabel("Magnitude (dB)")
    ax_sp.set_xlim(50, 15000)
    ax_sp.grid(True, which="both", alpha=0.3)
    ax_sp.legend(loc="upper right")

    # Panel 3 & 4: Spectrograms (Hardware vs VSTi)
    nperseg = min(1024, max(256, len(pair.hw_mono) // 4))
    noverlap = nperseg * 3 // 4
    f_h, t_h, s_h = signal.spectrogram(pair.hw_mono, fs=pair.sr, nperseg=nperseg, noverlap=noverlap)
    f_v, t_v, s_v = signal.spectrogram(pair.vsti_mono, fs=pair.sr, nperseg=nperseg, noverlap=noverlap)
    db_h = 10.0 * np.log10(np.maximum(s_h, 1e-11))
    db_v = 10.0 * np.log10(np.maximum(s_v, 1e-11))
    vmax = float(max(np.max(db_h), np.max(db_v)))
    vmin = vmax - 70.0

    for ax, t_arr, f_arr, db_arr, title in [
        (axes[1, 0], t_h, f_h, db_h, "Hardware Spectrogram"),
        (axes[1, 1], t_v, f_v, db_v, "VSTi Spectrogram"),
    ]:
        ax.pcolormesh(t_arr, f_arr, db_arr, shading="auto", vmin=vmin, vmax=vmax, cmap="magma")
        ax.set_title(title)
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Frequency (Hz)")
        ax.set_ylim(0, 12000)

    fig.tight_layout(rect=[0, 0, 1, 0.95])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png)
    plt.close(fig)


def _plot_overview(results: list[CaseComparison], suite: TestSuite, out_png: Path) -> None:
    if not results:
        return
    ordered = sorted(results, key=lambda r: r.match_score)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, max(4.5, 0.42 * len(ordered) + 1.5)), dpi=120)
    fig.suptitle(f"{suite.name} — Hardware vs VSTi Match Overview", fontsize=12, fontweight="bold")

    labels = [r.case_id for r in ordered]
    scores = [r.match_score for r in ordered]
    colors = ["#d62728" if s < 65 else ("#ff7f0e" if s < 82 else "#2ca02c") for s in scores]
    y = np.arange(len(ordered))
    ax1.barh(y, scores, color=colors)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=9)
    ax1.set_xlim(0, 105)
    ax1.set_xlabel("Match Score (0–100)")
    ax1.set_title("Cases Ranked Worst → Best")
    ax1.grid(True, axis="x", alpha=0.3)
    for idx, sc in enumerate(scores):
        ax1.text(sc + 1.2, idx, f"{sc:.1f}", va="center", fontsize=8)

    band_names = [b[0] for b in FREQ_BANDS]
    band_means = [float(np.mean([r.band_diff_db[b] for r in results])) for b in band_names]
    b_colors = ["#ff7f0e" if v >= 0 else "#1f77b4" for v in band_means]
    ax2.bar(band_names, band_means, color=b_colors)
    ax2.axhline(0.0, color="black", lw=1.0)
    max_abs = max(1.0, max(abs(v) for v in band_means))
    ax2.set_ylim(-max_abs * 1.3, max_abs * 1.3)
    ax2.set_ylabel("Mean Difference: VSTi − Hardware (dB)")
    ax2.set_title("Suite-Wide Spectral Band Bias")
    ax2.grid(True, axis="y", alpha=0.3)
    for idx, val in enumerate(band_means):
        va = "bottom" if val >= 0 else "top"
        offset = max_abs * 0.05 * (1 if val >= 0 else -1)
        ax2.text(idx, val + offset, f"{val:+.1f} dB", ha="center", va=va, fontsize=9)

    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png)
    plt.close(fig)


def compare_session(
    profile: SynthProfile,
    suite: TestSuite,
    session_dir: str | Path,
    case_ids: list[str] | None = None,
    make_plots: bool = True,
    hw_dir_override: str | Path | None = None,
) -> dict:
    sdir = Path(session_dir)
    hw_dir = Path(hw_dir_override) if hw_dir_override else (sdir / "hw")
    vsti_dir = sdir / "vsti"
    report_dir = sdir / "report"
    plots_dir = report_dir / "plots"
    report_dir.mkdir(parents=True, exist_ok=True)

    cases = filter_cases(suite, case_ids)
    gain_trim_linear, cal_case_id = compute_calibration_gain(hw_dir, vsti_dir, suite, profile)
    gain_trim_db = round(20.0 * float(np.log10(max(gain_trim_linear, 1e-9))), 2)

    results: list[CaseComparison] = []
    skipped: list[str] = []

    for case in cases:
        hw_p = hw_dir / f"{case.id}.wav"
        vs_p = vsti_dir / f"{case.id}.wav"
        if not (hw_p.exists() and vs_p.exists()):
            skipped.append(case.id)
            continue
        comp, pair = compare_case(hw_p, vs_p, case, profile, gain_trim_linear=gain_trim_linear)
        results.append(comp)
        if make_plots:
            _plot_case_figure(comp, pair, case, plots_dir / f"{case.id}.png")

    if not results:
        raise FileNotFoundError(
            f"No matching hw/<case>.wav and vsti/<case>.wav pairs found in {sdir}. "
            f"Run `capture` and `render` first."
        )

    if make_plots:
        _plot_overview(results, suite, plots_dir / "overview.png")

    ordered = sorted(results, key=lambda r: r.match_score)
    mean_score = round(float(np.mean([r.match_score for r in results])), 2)
    band_bias = {
        b[0]: round(float(np.mean([r.band_diff_db[b[0]] for r in results])), 2) for b in FREQ_BANDS
    }

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "profile_id": profile.id,
        "profile_name": profile.name,
        "suite_id": suite.id,
        "suite_name": suite.name,
        "calibration_case_id": cal_case_id,
        "calibration_gain_trim_db": gain_trim_db,
        "cases_compared": len(results),
        "cases_skipped": skipped,
        "mean_match_score": mean_score,
        "suite_band_bias_db": band_bias,
        "cases": [asdict(r) for r in ordered],
    }

    (report_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Build Markdown report
    lines = [
        f"# OpenAM-Bench Report: {profile.name}",
        "",
        f"- **Suite:** `{suite.id}` ({suite.name})",
        f"- **Cases compared:** {len(results)}" + (f" (skipped: {', '.join(skipped)})" if skipped else ""),
        f"- **Calibration case:** `{cal_case_id}` (HW gain trim applied: `{gain_trim_db:+.2f} dB`)",
        f"- **Mean Match Score:** **{mean_score:.1f} / 100**",
        "",
        "## Suite-Wide Spectral Band Bias (VSTi − Hardware)",
        "",
        "| Sub (30–120 Hz) | Low (120–400 Hz) | Mid (400–1.6k Hz) | High-Mid (1.6k–5k Hz) | Air (5k–15k Hz) |",
        "|---:|---:|---:|---:|---:|",
        "| " + " | ".join(f"{band_bias[b[0]]:+.1f} dB" for b in FREQ_BANDS) + " |",
        "",
    ]
    if make_plots:
        lines += ["![Overview](plots/overview.png)", ""]

    lines += [
        "## Ranked Cases (Worst Mismatch First)",
        "",
        "| Case | Category | Score | Spec RMSE | STFT LSD | Env RMSE | Level Diff | Centroid Diff | Pitch Diff | Top Diagnostic |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in ordered:
        pitch_str = f"{r.f0_diff_cents:+.1f} ct" if r.f0_diff_cents is not None else "n/a"
        top_hint = r.hints[0] if r.hints else ""
        lines.append(
            f"| `{r.case_id}` | {r.category} | **{r.match_score:.1f}** | {r.avg_spectrum_rmse_db:.1f} dB | "
            f"{r.stft_lsd_db:.1f} dB | {r.env_rmse_db:.1f} dB | {r.level_diff_db:+.1f} dB | "
            f"{r.centroid_diff_oct:+.2f} oct | {pitch_str} | {top_hint} |"
        )

    lines += ["", "## Detailed Findings (Top 5 Worst Cases)", ""]
    for r in ordered[:5]:
        lines.append(f"### `{r.case_id}` — {r.name} ({r.match_score:.1f}/100)")
        lines.append("")
        for h in r.hints:
            lines.append(f"- {h}")
        bands_str = ", ".join(f"{k}: `{v:+.1f} dB`" for k, v in r.band_diff_db.items())
        lines.append(f"- Band diffs (VSTi − HW): {bands_str}")
        if make_plots:
            lines.append(f"- Plot: `plots/{r.case_id}.png`")
        lines.append("")

    (report_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return summary
