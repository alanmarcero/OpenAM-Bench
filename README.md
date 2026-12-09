# OpenAM-Bench

Hardware-in-the-loop (HIL) MIDI/audio differential test harness for matching the **OpenAM** VST3 synthesizers against physical hardware:

| Profile | Hardware Synth | Local VST3 | CC Routing |
|---|---|---|---|
| `sh01a` | Roland SH-01A | `OpenAM-01.vst3` | Official SH-01A CCs → HW MIDI + VST3 param mirror (`vst_param`) |
| `nl3` | Clavia Nord Lead 3 | `OpenAM-NL3.vst3` | Native NL3 hardware CCs (`native`) |
| `jp08` | Roland JP-08 | `OpenAM-08.vst3` | Native JP-08 hardware CCs (`native`) |

## Workflow: Record Hardware Once, Iterate DSP Offline

1. **Discover MIDI outputs & audio inputs**
   ```powershell
   uv run openam-bench devices
   ```

2. **Check hardware gain before recording** (target peak `-14` to `-6 dBFS`, no clipping)
   ```powershell
   uv run openam-bench level-check --profile sh01a --midi-out "SH-01A" --audio-in 18 --channels 1,2
   ```

3. **Capture the hardware test suite once** (`sessions/<profile>_<suite>/hw/*.wav`)
   ```powershell
   uv run openam-bench capture --profile sh01a --midi-out "SH-01A" --audio-in 18 --channels 1,2
   ```
   *(Pass `--cases cal_init_saw_c4,vcf_cutoff_sweep` to capture only specific cases.)*

4. **Render offline through the VST3 & compare against hardware**
   ```powershell
   uv run openam-bench run --profile sh01a --skip-capture
   ```
   Each DSP edit-rebuild cycle only needs `run --skip-capture` (takes ~2–4 seconds total):
   - Renders every case offline through the shipping `.vst3` binary via `pedalboard`
   - Auto-aligns note onset latency and applies a single scalar gain trim from the calibration case (`cal_init_saw_c4`)
   - Computes log-spectral distance (STFT LSD), 5-band spectral bias (`sub`, `low`, `mid`, `high_mid`, `air`), RMS envelope curve error, spectral centroid shift, pitch offset (cents), and stereo width difference
   - Writes `report/report.md`, `report/summary.json`, and side-by-side diagnostic plots (`report/plots/*.png`)

## Commands

| Command | Purpose |
|---|---|
| `openam-bench devices` | List Windows MIDI outputs (`winmm.dll`) and `sounddevice` audio inputs |
| `openam-bench level-check` | Play a 1-second Init Saw note on hardware and report Peak / RMS / Noise floor |
| `openam-bench capture` | Run MIDI/CC suite into physical hardware and record 24-bit WAVs |
| `openam-bench render` | Render the exact same MIDI/CC suite offline through the `.vst3` |
| `openam-bench compare` | Align, calibrate, score, and generate `report.md`, `summary.json`, and PNG plots |
| `openam-bench run` | End-to-end `capture` (optional via `--skip-capture`) → `render` → `compare` |
| `openam-bench inspect-vst <path>` | Print all parameters exposed by a `.vst3` plugin |

## Hardware Setup Notes

- **SH-01A**: Firmware v1.10+ is required for full MIDI CC reception. Mono hardware output (`--channels 1` or `--channels 1,2`). Set MIDI Rx channel to `1`.
- **Nord Lead 3**: Select Slot A on MIDI Channel `1`, initialize the slot (clear Morphs), and disable Local Control if looping through a DAW/interface.
- **JP-08**: Set Key Mode to `WHOLE` on MIDI Channel `1` with Chorus off (unless running a chorus case).

## Development & Tests

```powershell
uv run --extra dev pytest
```
