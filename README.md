# OpenAM-Bench

Hardware-in-the-loop (HIL) MIDI/audio differential test harness and cloning toolkit for matching the **OpenAM** VST3 synthesizers against physical hardware:

| Profile | Hardware Synth | Local VST3 | CC Routing | Built-In Suites |
|---|---|---|---|---|
| `sh01a` | Roland SH-01A | `OpenAM-01.vst3` | Official SH-01A CCs → HW MIDI + VST3 param mirror (`vst_param`) | `sh01a_core`, `sh01a_porta_unison`, `sh01a_all64_full` |
| `nl3` | Clavia Nord Lead 3 | `OpenAM-NL3.vst3` | Native NL3 hardware CCs (`native`) | `nl3_core`, `nl3_porta_unison` (+ `build-suites --kind preset_bank`) |
| `jp08` | Roland JP-08 | `OpenAM-08.vst3` | Native JP-08 hardware CCs (`native`) | `jp08_core`, `jp08_porta_unison` (+ `build-suites --kind preset_bank`) |

## Repeatable 4-Stage Hardware-Cloning Playbook

Record each hardware suite **once**, then iterate your C++ DSP offline in seconds via `--skip-capture`.

### Stage 0 — Generate / Refresh Suites (any synth)
```powershell
uv run openam-bench build-suites --profile all --kind porta_unison
# Optional: generate a multi-variation preset-bank suite for a synth
uv run openam-bench build-suites --profile jp08 --kind preset_bank --num-presets 64
```
Every portamento case includes an `anchor_note` field that silently latches the starting pitch **before** portamento is enabled on both hardware and VST3, preventing cross-case glide bleed.

### Stage 1 — Discover Devices & Calibrate Headroom
```powershell
uv run openam-bench devices
uv run openam-bench level-check --profile sh01a --midi-out "Focusrite" --audio-in 18 --channels 2 --sr 44100
```
Target `-14` to `-6 dBFS` on the Init Saw note (zero clipping; leave ~10 dB headroom for 4-voice Unison & high resonance).

### Stage 2 — Core DSP Calibration (`<profile>_core`)
```powershell
# Capture hardware once (~25 s)
uv run openam-bench capture --profile sh01a --suite sh01a_core --midi-out "Focusrite" --audio-in 18 --channels 2 --sr 44100

# Offline DSP edit -> rebuild -> compare loop (~3 s)
uv run openam-bench run --profile sh01a --suite sh01a_core --skip-capture --sr 44100
```

### Stage 3 — Focused Portamento & Custom-CC Unison Cloning (`<profile>_porta_unison`)
Uses pure MIDI CCs (`use_init_ccs: true` + `setup_ccs`) to construct identical custom Portamento & Unison patches on both hardware and VSTi without touching stored presets:
```powershell
# Capture hardware once (~75 s)
uv run openam-bench capture --profile sh01a --suite sh01a_porta_unison --midi-out "Focusrite" --audio-in 18 --channels 2 --sr 44100

# Offline VST3 render + general score + specialized Portamento/Unison diagnostics
uv run openam-bench run --profile sh01a --suite sh01a_porta_unison --skip-capture --sr 44100
uv run openam-bench diagnose --profile sh01a --suite sh01a_porta_unison
```
`diagnose` produces `report/diagnostics/diagnostics.md`, `diagnostics.json`, and diagnostic plots:
- **Portamento (`*_pitch.png`)**: tracks `f0(t)` in semitones every 5 ms and measures `t10`, `t50`, `t63 (tau)`, `t90`, curve shape ratio `t90/t50` (RC exponential ≈ `3.32`), and pitch RMSE vs hardware.
- **Unison (`*_unison.png`)**: runs a 262,144-pt zero-padded FFT around high harmonics to resolve individual stacked voice cent offsets, RMS detune spread, UNISON-vs-MONO gain, crest factor, and beating depth.

### Stage 4 — Full Preset-Bank Regression Sweep (`<profile>_all64_full`)
```powershell
# Capture all presets x 5 variations with --resume support
uv run openam-bench capture --profile sh01a --suite sh01a_all64_full --midi-out "Focusrite" --audio-in 18 --channels 2 --sr 44100 --resume

# Offline re-render + grouped variation / feature-tag / worst-preset breakdown
uv run openam-bench run --profile sh01a --suite sh01a_all64_full --skip-capture --sr 44100 --no-plots
uv run openam-bench preset-summary --profile sh01a --suite sh01a_all64_full
```

## Commands

| Command | Purpose |
|---|---|
| `openam-bench devices` | List Windows MIDI outputs (`winmm.dll`) and `sounddevice` audio inputs |
| `openam-bench level-check` | Play a 1-second Init Saw note on hardware and report Peak / RMS / Noise floor |
| `openam-bench build-suites` | Generate reproducible `porta_unison` and `preset_bank` suites for `sh01a`, `nl3`, `jp08` |
| `openam-bench capture` | Run MIDI/CC suite into physical hardware and record 24-bit WAVs (supports `--cases`, `--resume`) |
| `openam-bench render` | Render the exact same MIDI/CC suite offline through the `.vst3` |
| `openam-bench compare` | Align, calibrate, score, and generate `report.md`, `summary.json`, and PNG plots |
| `openam-bench run` | End-to-end `capture` (optional via `--skip-capture`) → `render` → `compare` |
| `openam-bench diagnose` | Run specialized Portamento (`f0(t)`, `t50/t63/t90`) & Unison (voice detune/gain/beating) diagnostics |
| `openam-bench preset-summary` | Group a multi-preset comparison summary by variation, feature tag, and worst/best presets |
| `openam-bench inspect-vst <path>` | Print all parameters exposed by a `.vst3` plugin |

## Hardware Setup Notes

- **SH-01A**: Firmware v1.10+ is required for full MIDI CC reception. Mono hardware output (`--channels 2` or `--channels 1` on Focusrite, `--sr 44100`). Set MIDI Rx channel to `1`.
- **Nord Lead 3**: Select Slot A on MIDI Channel `1`, initialize the slot (clear Morphs), and disable Local Control if looping through a DAW/interface. Stereo capture (`--channels 1,2`).
- **JP-08**: Set Key Mode to `WHOLE` on MIDI Channel `1` with Chorus off (unless running a chorus case). Stereo capture (`--channels 1,2`).

## Development & Tests

```powershell
uv run --extra dev pytest
```
