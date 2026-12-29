# OpenAM-Bench

Hardware-in-the-loop (HIL) MIDI/audio differential test harness and cloning toolkit for matching the **OpenAM** VST3 synthesizers against physical hardware:

| Profile | Hardware Synth | Local VST3 | CC Routing | Built-In Suites |
|---|---|---|---|---|
| `sh01a` | SH-01A | `OpenAM-01.vst3` | Official SH-01A CCs → HW MIDI + VST3 param mirror (`vst_param`) | `sh01a_core`, `sh01a_porta_unison`, `sh01a_all64_full` |
| `nl3` | Lead 3 | `OpenAM-NL3.vst3` | Native NL3 hardware CCs (`native`) | `nl3_core`, `nl3_porta_unison` (+ `build-suites --kind preset_bank`) |
| `jp08` | JP-08 | `OpenAM-08.vst3` | Hardware-verified raw JP-08 CCs + VST3 param mirror (`vst_param`) + `CC 93 = 0` chorus clear | `jp08_core`, `jp08_porta_unison`, `jp08_all64_full` |
| `p800` | Pro-800 | `OpenAM-R2.vst3` | Hardware-verified Pro-800 USB MIDI CCs + VST3 param mirror (`vst_param`, `forward_unmapped_ccs: false`) | `p800_core`, `p800_vcf_4pole`, `p800_voice_tolerances`, `p800_vco_slop_drift`, `p800_unison_bus`, `r2_alanm_128` |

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
| `openam-bench ab-reel` | Assemble a level-normalized 1:1 Hardware vs Plugin A/B comparison WAV/MP3 + tracklist |
| `openam-bench inspect-vst <path>` | Print all parameters exposed by a `.vst3` plugin |

## Hardware Setup Notes

- **SH-01A**: Firmware v1.10+ is required for full MIDI CC reception. Mono hardware output (`--channels 2` or `--channels 1` on Focusrite, `--sr 44100`). Set MIDI Rx channel to `1`.
- **Lead 3**: Select Slot A on MIDI Channel `1`, initialize the slot (clear Morphs), and disable Local Control if looping through a DAW/interface. Stereo capture (`--channels 1,2`).
- **JP-08**: Set Key Mode to `WHOLE` on MIDI Channel `1` (`--sr 44100`). Discrete switch CCs (`12/15/17/19/20/21/24/27/29/46/55/57/82/83/86/87/91/93`) use raw `0..N-1` values while `CC 65` Portamento uses MIDI boolean (`0`/`127`). `post_pc_ccs` sends `CC 93 = 0` (`settle_ms = 550`) after every Program Change to clear hidden per-patch chorus.
- **Pro-800**: Connect dedicated USB MIDI (`PRO 800`, Channel `1`) and mono audio output (`--channels 2`, `--sr 44100`). Osc A wave switches are `CC 48` (Saw), `CC 49` (Triangle), and `CC 50` (Square — public CC tables omit `CC 48` and mislabel `CC 49`); bipolar CCs (`8`, `11`, `17`, `26`) center at `64`, 3-way Osc Freq Pot Modes (`68`, `69`) require `64` (Chromatic Semitones), `CC 3 = 60` + `CC 14 = 63` lock `A4 = 440.1 Hz`, and `CC 7 = 72` prevents ADC clipping under 8-voice Unison + max resonance.

## Hardware Calibration Lessons Learned

- **Pin every global/unison parameter in `vst_init_params`**: Plugins that auto-restore `%APPDATA%\OpenAM-*\last-state-plugin.bin` on load will leak stale DAW unison/voice settings (`unison_voices`, `unison_detune`, `unison_mode`, `unison_spread`, `voices`) unless explicitly pinned in the profile. Clear all active modulation matrix slots (`a_mod_1_source .. a_mod_8_source`) when a plugin's startup preset routes velocity or mod wheel to filter cutoff, and set `"forward_unmapped_ccs": false` when cross-calibrating hardware whose CC numbers collide with a different synth's MIDI CC chart. String-choice parameters (such as `"1 CT"` / `"10 CT"` on `unison_detune`) must pass their exact choice string rather than an integer.
- **Check idle noise floor before batch captures**: Idle pre-roll noise above `-80 dBFS` indicates either an un-cleared hidden synth effect (e.g. JP-08 BBD chorus at `-70` to `-80 dBFS`) or Windows **"Listen to this device"** monitor slapback. Dry captures should sit near `-103` to `-106 dBFS`.
- **Keep WASAPI capture and VST3 rendering in separate processes on Windows**: Mixing `sounddevice` (WASAPI) and `pedalboard` (JUCE VST3) inside the same Python process can deadlock COM apartment threading; keep `capture` and `render` separate.
- **Verify detuned dual-VCO patches across multiple takes**: Free-running dual oscillators detuned by 3–4 cents can swing >10 dB on the fundamental across captures depending on landing phase, making an RMS-normalized single take look brighter or darker even when single-VCO spectra and envelopes match within 0.1–0.3 dB. Isolate single VCOs (`MIX = 0` / `127`) or average multiple takes before tuning filter/envelope curves.

## Development & Tests

```powershell
uv run --extra dev pytest
```

## License

Released under the **GNU Affero General Public License v3.0 (AGPL-3.0)**. See [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md).
