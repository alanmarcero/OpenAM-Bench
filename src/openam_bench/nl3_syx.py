"""Bit-exact Lead 3 OS v1.20 261-byte Program SysEx encoder, decoder, and bank loader."""

from __future__ import annotations

from pathlib import Path
from typing import Any

SYX_PROGRAM_SIZE = 261
SYX_PACKED_PAYLOAD_SIZE = 219
SYX_UNPACKED_SIZE = 191

MORPH_GROUPS: tuple[str, ...] = ("wheel", "atouch", "velocity", "keyboard")
MORPH_SLOTS: tuple[str, ...] = (
    "lfo1_rate", "lfo1_amt", "lfo2_rate", "lfo2_amt",
    "menv_atk", "menv_dec", "menv_amt",
    "osc2_fine", "osc2_coarse", "oscmod", "oscmix", "osc1_shape", "osc2_shape",
    "aenv_atk", "aenv_dec", "aenv_sus", "aenv_rel",
    "fenv_atk", "fenv_dec", "fenv_sus", "fenv_rel", "fenv_amt",
    "filt_freq1", "filt_freq2", "filt_res", "output_lvl",
)

_PARAMS_38: tuple[str, ...] = (
    "osc1_shape", "osc2_coarse", "osc2_fine", "osc2_shape", "oscmix", "oscmod_amt",
    "lfo1_rate", "lfo1_amt", "lfo2_rate", "lfo2_amt",
    "aenv_atk", "aenv_dec", "aenv_sus", "aenv_rel", "output_lvl",
    "fenv_atk", "fenv_dec", "fenv_sus", "fenv_rel",
    "menv_atk", "menv_dec_rel", "menv_amt", "fenv_amt",
    "filt_freq1", "filt_res", "filt_freq2", "nl3_unison_detune", "filt_dist",
    "osc1_sync_tune", "osc2_sync_tune", "osc1_noise_seed", "osc2_noise_seed",
    "osc1_fm_amt", "osc2_fm_amt", "osc2_carrier", "osc2_noise_type",
    "osc2_mod_pitch", "osc2_noise_freq",
)

_PARAMS_7_SECOND: tuple[str, ...] = (
    "glide_rate", "arp_rate", "vib_rate", "vib_amt",
    "arp_sync_div", "lfo1_sync_div", "lfo2_sync_div",
)

SOUND_INIT_CORE: dict[str, int] = {
    "osc1_wave": 0, "osc1_sync": 0, "osc1_shape": 0, "osc1_sync_tune": 0, "osc1_noise_seed": 0, "osc1_fm_amt": 0,
    "osc2_wave": 0, "osc2_sync": 0, "osc2_coarse": 64, "osc2_fine": 64, "osc2_kbt_off": 0, "osc2_partial": 0,
    "osc2_shape": 0, "osc2_sync_tune": 0, "osc2_noise_seed": 0, "osc2_fm_amt": 0, "osc2_carrier": 20,
    "osc2_mod_pitch": 21, "osc2_noise_type": 64, "osc2_noise_freq": 100,
    "oscmod_type": 3, "oscmod_amt": 0, "oscmix": 0, "oscmix_noise": 0,
    "filt_mode": 0, "filt1_type": 0, "filt1_slope": 2, "filt_freq1": 127, "filt_res": 0, "filt1_kbt": 0,
    "filt_bypass": 0, "filt_dist": 0, "filt2_type": 0, "filt_freq2": 100, "filt2_env": 0,
    "fenv_atk": 0, "fenv_exp_atk": 0, "fenv_dec": 64, "fenv_sus": 127, "fenv_rel": 10,
    "fenv_amt": 0, "fenv_vel": 0, "fenv_inv": 0,
    "aenv_atk": 0, "aenv_exp_atk": 0, "aenv_dec": 64, "aenv_sus": 127, "aenv_rel": 10, "output_lvl": 100,
    "lfo1_rate": 50, "lfo1_sync": 0, "lfo1_sync_div": 69, "lfo1_wave": 0, "lfo1_dest": 6,
    "lfo1_amt": 0, "lfo1_inv": 0, "lfo1_env_kbs": 0, "lfo1_mono": 0,
    "lfo2_rate": 50, "lfo2_sync": 0, "lfo2_sync_div": 69, "lfo2_wave": 0, "lfo2_dest": 7,
    "lfo2_amt": 0, "lfo2_inv": 0, "lfo2_env_kbs": 0, "lfo2_mono": 0,
    "menv_atk": 0, "menv_exp_atk": 0, "menv_dec_rel": 64, "menv_mode": 0, "menv_dest": 9,
    "menv_amt": 0, "menv_inv": 0, "menv_repeat": 0,
    "mono_mode": 0, "mono_alloc": 0, "legato_mode": 0, "glide_mode": 0, "glide_rate": 64,
    "nl3_unison": 0, "nl3_unison_detune": 64,
    "vib_source": 0, "vib_rate": 64, "vib_amt": 60, "octave_shift": 2, "chord_mem": 0,
    "arp_run": 0, "arp_rate": 64, "arp_sync": 0, "arp_sync_div": 69, "arp_mode": 0,
    "arp_range": 0, "arp_sub_mode": 0, "arp_kbd_sync": 0, "sub_arp_mode": 0, "sub_arp_range": 1,
}


class _BitReader:
    def __init__(self, buf: bytes) -> None:
        self._buf = buf
        self._pos = 0

    def read(self, n_bits: int) -> int:
        val = 0
        for _ in range(n_bits):
            b = self._buf[self._pos >> 3]
            shift = 7 - (self._pos & 7)
            val = (val << 1) | ((b >> shift) & 1)
            self._pos += 1
        return val

    def read_s8(self) -> int:
        u = self.read(8)
        return u - 256 if u >= 128 else u


class _BitWriter:
    def __init__(self, buf: bytearray) -> None:
        self._buf = buf
        self._pos = 0

    def write(self, val: int, n_bits: int) -> None:
        for i in range(n_bits - 1, -1, -1):
            if (val >> i) & 1:
                self._buf[self._pos >> 3] |= 1 << (7 - (self._pos & 7))
            self._pos += 1

    def write_s8(self, val: int) -> None:
        clamped = max(-128, min(127, int(val)))
        self.write(clamped & 0xFF, 8)


def _unpack_7to8(packed: bytes) -> bytes:
    if len(packed) != SYX_PACKED_PAYLOAD_SIZE or any(b & 0x80 for b in packed):
        raise ValueError("Invalid 219-byte 7-bit SysEx payload")
    out = bytearray(SYX_UNPACKED_SIZE)
    out_bit = 0
    total_bits = SYX_UNPACKED_SIZE * 8
    for byte_val in packed:
        for b in range(6, -1, -1):
            if out_bit >= total_bits:
                return bytes(out)
            if (byte_val >> b) & 1:
                out[out_bit >> 3] |= 1 << (7 - (out_bit & 7))
            out_bit += 1
    return bytes(out)


def _pack_8to7(raw: bytes) -> bytes:
    out = bytearray(SYX_PACKED_PAYLOAD_SIZE)
    out_byte = 0
    out_shift = 6
    for byte_val in raw:
        for b in range(7, -1, -1):
            if (byte_val >> b) & 1:
                out[out_byte] |= 1 << out_shift
            out_shift -= 1
            if out_shift < 0:
                out_shift = 6
                out_byte += 1
    return bytes(out)


def sound_init_program(name: str = "Init sound") -> dict[str, Any]:
    return {
        "name": name[:16],
        "category": 14,
        "category_payload": 14,
        "version": 120,
        "core": dict(SOUND_INIT_CORE),
        "morph": {g: {} for g in MORPH_GROUPS},
        "arp_mask": 0xFFFF,
        "arp_mask_len": 16,
        "chord_count": 2,
        "chord_positions": [0, 7] + [0] * 22,
        "transpose": 48,
        "spares": {"spare9_lo": 1},
        "header_spares": bytes(15),
    }


def decode_nl3_program(syx: bytes) -> dict[str, Any]:
    if len(syx) != SYX_PROGRAM_SIZE or syx[0] != 0xF0 or syx[1] != 0x33 or syx[3] != 0x09 or syx[260] != 0xF7:
        raise ValueError("Not a valid 261-byte Lead 3 Program SysEx frame")
    if syx[4] not in (0x20, 0x21):
        raise ValueError(f"Unsupported Lead 3 SysEx message type 0x{syx[4]:02X}")

    raw = _unpack_7to8(syx[41:260])
    if (sum(raw[:-1]) & 0xFF) != raw[-1]:
        raise ValueError("Lead 3 Program SysEx checksum mismatch")

    name_bytes = syx[7:23].split(b"\x00", 1)[0]
    name = "".join(chr(b & 0x7F) for b in name_bytes)
    hdr_ver = ((syx[39] & 0x7F) << 7) | (syx[40] & 0x7F)

    r = _BitReader(raw)
    version = r.read(16) or hdr_ver
    core = dict(SOUND_INIT_CORE)
    for k in _PARAMS_38:
        core[k] = r.read(7)

    spares: dict[str, int] = {"spare1": r.read(8), "spare2": r.read(8)}
    for k in _PARAMS_7_SECOND:
        core[k] = r.read(7)
    transpose = r.read(7)

    arp_mask_len = r.read(4) + 1
    core["sub_arp_mode"] = r.read(4)
    spares["spare3"] = r.read(2)
    core["sub_arp_range"] = r.read(3)
    spares["spare4"] = r.read(1)
    core["arp_sub_mode"] = r.read(2)

    core["osc1_wave"] = r.read(3)
    core["osc1_sync"] = r.read(1)
    core["osc2_wave"] = r.read(3)
    core["osc2_sync"] = r.read(1)
    core["osc2_kbt_off"] = r.read(1)
    core["osc2_partial"] = r.read(1)
    core["oscmod_type"] = r.read(3)

    core["lfo1_wave"] = r.read(3)
    core["lfo1_dest"] = r.read(4)
    core["lfo1_env_kbs"] = r.read(2)
    spares["lfo1_spare1"] = r.read(1)
    core["lfo1_mono"] = r.read(1)
    spares["spare5"] = r.read(1)
    core["lfo1_inv"] = r.read(1)

    core["lfo2_wave"] = r.read(3)
    core["lfo2_dest"] = r.read(4)
    core["lfo2_env_kbs"] = r.read(2)
    spares["spare6"] = r.read(1)
    core["lfo2_mono"] = r.read(1)
    spares["lfo2_spare2"] = r.read(1)
    core["lfo2_inv"] = r.read(1)
    spares["spare7"] = r.read(1)

    core["menv_inv"] = r.read(1)
    core["menv_dest"] = r.read(4)
    core["menv_mode"] = r.read(1)
    core["menv_repeat"] = r.read(1)

    core["filt1_type"] = r.read(3)
    core["filt1_slope"] = r.read(2)
    core["fenv_vel"] = r.read(1)
    core["filt1_kbt"] = r.read(1)
    core["fenv_inv"] = r.read(1)
    core["aenv_exp_atk"] = r.read(1)
    core["menv_exp_atk"] = r.read(1)
    core["fenv_exp_atk"] = r.read(1)
    core["filt_mode"] = r.read(1)
    core["filt2_env"] = r.read(1)
    core["filt2_type"] = r.read(3)
    core["filt_bypass"] = r.read(1)

    core["lfo1_sync"] = r.read(1)
    core["lfo2_sync"] = r.read(1)
    core["arp_sync"] = r.read(1)
    core["oscmix_noise"] = r.read(1)
    core["glide_mode"] = r.read(2)
    core["vib_source"] = r.read(2)
    core["mono_mode"] = r.read(1)
    core["arp_run"] = r.read(1)
    spares["spare8"] = r.read(1)
    core["nl3_unison"] = r.read(1)
    core["octave_shift"] = r.read(3)
    core["chord_mem"] = r.read(1)
    core["arp_mode"] = r.read(3)
    core["arp_range"] = r.read(3)
    core["arp_kbd_sync"] = r.read(1)
    spares["spare9_hi"] = r.read(1)
    spares["spare9_lo"] = r.read(1)
    arp_mask = r.read(16)
    core["legato_mode"] = r.read(1)
    core["mono_alloc"] = r.read(2)

    morph: dict[str, dict[str, int]] = {}
    for g in MORPH_GROUPS:
        g_map: dict[str, int] = {}
        for s in MORPH_SLOTS:
            v = r.read_s8()
            if v != 0:
                g_map[s] = v
        morph[g] = g_map

    chord_count = r.read(4)
    chord_positions = [r.read_s8() for _ in range(24)]
    category_payload = r.read(8)
    spares["trailing6"] = r.read(6)

    return {
        "name": name,
        "category": syx[23] & 0x7F,
        "category_payload": category_payload,
        "version": version,
        "device_id": syx[2] & 0x7F,
        "msg_type": syx[4],
        "bank": syx[5] & 0x7F,
        "location": syx[6] & 0x7F,
        "core": core,
        "morph": morph,
        "arp_mask": arp_mask,
        "arp_mask_len": arp_mask_len,
        "chord_count": chord_count,
        "chord_positions": chord_positions,
        "transpose": transpose,
        "spares": spares,
        "header_spares": bytes(syx[24:39]),
    }


def encode_nl3_program(
    prog: dict[str, Any],
    *,
    msg_type: int = 0x20,
    bank: int = 0x04,
    location: int = 0x00,
    device_id: int = 0x7F,
    force_unison_off: bool = True,
) -> bytes:
    core = dict(SOUND_INIT_CORE)
    core.update(prog.get("core", {}))
    if force_unison_off:
        core["nl3_unison"] = 0

    spares = dict(prog.get("spares", {"spare9_lo": 1}))
    version = int(prog.get("version", 120))
    category = int(prog.get("category", 14)) & 0x7F
    category_payload = int(prog.get("category_payload", category)) & 0xFF

    out = bytearray(SYX_PROGRAM_SIZE)
    out[0] = 0xF0
    out[1] = 0x33
    out[2] = device_id & 0x7F
    out[3] = 0x09
    out[4] = 0x20 if msg_type == 0x20 else 0x21
    out[5] = bank & 0x7F
    out[6] = location & 0x7F

    name = str(prog.get("name", "Init sound"))[:16]
    for i, ch in enumerate(name):
        out[7 + i] = ord(ch) & 0x7F
    out[23] = category
    hdr_spares = bytes(prog.get("header_spares", bytes(15)))
    out[24:39] = hdr_spares[:15].ljust(15, b"\x00")
    out[39] = (version >> 7) & 0x7F
    out[40] = version & 0x7F

    raw = bytearray(SYX_UNPACKED_SIZE)
    w = _BitWriter(raw)
    w.write(version, 16)
    for k in _PARAMS_38:
        w.write(int(core[k]) & 0x7F, 7)

    w.write(int(spares.get("spare1", 0)) & 0xFF, 8)
    w.write(int(spares.get("spare2", 0)) & 0xFF, 8)
    for k in _PARAMS_7_SECOND:
        w.write(int(core[k]) & 0x7F, 7)
    w.write(int(prog.get("transpose", 48)) & 0x7F, 7)

    arp_mask_len = max(1, min(16, int(prog.get("arp_mask_len", 16))))
    w.write(arp_mask_len - 1, 4)
    w.write(int(core["sub_arp_mode"]) & 0x0F, 4)
    w.write(int(spares.get("spare3", 0)) & 0x03, 2)
    w.write(int(core["sub_arp_range"]) & 0x07, 3)
    w.write(int(spares.get("spare4", 0)) & 0x01, 1)
    w.write(int(core["arp_sub_mode"]) & 0x03, 2)

    w.write(int(core["osc1_wave"]) & 0x07, 3)
    w.write(int(core["osc1_sync"]) & 0x01, 1)
    w.write(int(core["osc2_wave"]) & 0x07, 3)
    w.write(int(core["osc2_sync"]) & 0x01, 1)
    w.write(int(core["osc2_kbt_off"]) & 0x01, 1)
    w.write(int(core["osc2_partial"]) & 0x01, 1)
    w.write(int(core["oscmod_type"]) & 0x07, 3)

    w.write(int(core["lfo1_wave"]) & 0x07, 3)
    w.write(int(core["lfo1_dest"]) & 0x0F, 4)
    w.write(int(core["lfo1_env_kbs"]) & 0x03, 2)
    w.write(int(spares.get("lfo1_spare1", 0)) & 0x01, 1)
    w.write(int(core["lfo1_mono"]) & 0x01, 1)
    w.write(int(spares.get("spare5", 0)) & 0x01, 1)
    w.write(int(core["lfo1_inv"]) & 0x01, 1)

    w.write(int(core["lfo2_wave"]) & 0x07, 3)
    w.write(int(core["lfo2_dest"]) & 0x0F, 4)
    w.write(int(core["lfo2_env_kbs"]) & 0x03, 2)
    w.write(int(spares.get("spare6", 0)) & 0x01, 1)
    w.write(int(core["lfo2_mono"]) & 0x01, 1)
    w.write(int(spares.get("lfo2_spare2", 0)) & 0x01, 1)
    w.write(int(core["lfo2_inv"]) & 0x01, 1)
    w.write(int(spares.get("spare7", 0)) & 0x01, 1)

    w.write(int(core["menv_inv"]) & 0x01, 1)
    w.write(int(core["menv_dest"]) & 0x0F, 4)
    w.write(int(core["menv_mode"]) & 0x01, 1)
    w.write(int(core["menv_repeat"]) & 0x01, 1)

    w.write(int(core["filt1_type"]) & 0x07, 3)
    w.write(int(core["filt1_slope"]) & 0x03, 2)
    w.write(int(core["fenv_vel"]) & 0x01, 1)
    w.write(int(core["filt1_kbt"]) & 0x01, 1)
    w.write(int(core["fenv_inv"]) & 0x01, 1)
    w.write(int(core["aenv_exp_atk"]) & 0x01, 1)
    w.write(int(core["menv_exp_atk"]) & 0x01, 1)
    w.write(int(core["fenv_exp_atk"]) & 0x01, 1)
    w.write(int(core["filt_mode"]) & 0x01, 1)
    w.write(int(core["filt2_env"]) & 0x01, 1)
    w.write(int(core["filt2_type"]) & 0x07, 3)
    w.write(int(core["filt_bypass"]) & 0x01, 1)

    w.write(int(core["lfo1_sync"]) & 0x01, 1)
    w.write(int(core["lfo2_sync"]) & 0x01, 1)
    w.write(int(core["arp_sync"]) & 0x01, 1)
    w.write(int(core["oscmix_noise"]) & 0x01, 1)
    w.write(int(core["glide_mode"]) & 0x03, 2)
    w.write(int(core["vib_source"]) & 0x03, 2)
    w.write(int(core["mono_mode"]) & 0x01, 1)
    w.write(int(core["arp_run"]) & 0x01, 1)
    w.write(int(spares.get("spare8", 0)) & 0x01, 1)
    w.write(int(core["nl3_unison"]) & 0x01, 1)
    w.write(int(core["octave_shift"]) & 0x07, 3)
    w.write(int(core["chord_mem"]) & 0x01, 1)
    w.write(int(core["arp_mode"]) & 0x07, 3)
    w.write(int(core["arp_range"]) & 0x07, 3)
    w.write(int(core["arp_kbd_sync"]) & 0x01, 1)
    w.write(int(spares.get("spare9_hi", 0)) & 0x01, 1)
    w.write(int(spares.get("spare9_lo", 1)) & 0x01, 1)
    w.write(int(prog.get("arp_mask", 0xFFFF)) & 0xFFFF, 16)
    w.write(int(core["legato_mode"]) & 0x01, 1)
    w.write(int(core["mono_alloc"]) & 0x03, 2)

    morph = prog.get("morph", {})
    for g in MORPH_GROUPS:
        g_map = morph.get(g, {})
        for s in MORPH_SLOTS:
            w.write_s8(int(g_map.get(s, 0)))

    chord_positions = list(prog.get("chord_positions", [0, 7]))
    chord_count = max(0, min(15, int(prog.get("chord_count", len(chord_positions)))))
    w.write(chord_count, 4)
    for i in range(24):
        pos = int(chord_positions[i]) if (i < chord_count and i < len(chord_positions)) else 0
        w.write_s8(pos)

    w.write(category_payload, 8)
    w.write(int(spares.get("trailing6", 0)) & 0x3F, 6)

    raw[SYX_UNPACKED_SIZE - 1] = sum(raw[: SYX_UNPACKED_SIZE - 1]) & 0xFF
    out[41:260] = _pack_8to7(bytes(raw))
    out[260] = 0xF7
    return bytes(out)


def build_active_slot_syx(
    name: str = "Init sound",
    *,
    core: dict[str, int] | None = None,
    morph: dict[str, dict[str, int]] | None = None,
    chord_positions: list[int] | None = None,
    arp_mask: int = 0xFFFF,
    arp_mask_len: int = 16,
) -> str:
    """Build an active-slot ($20 04 00) 261-byte SysEx hex string with Unison (CC 16) forced OFF."""
    prog = sound_init_program(name)
    if core:
        prog["core"].update(core)
    prog["core"]["nl3_unison"] = 0
    if morph:
        for g, slots in morph.items():
            prog["morph"][g].update(slots)
    if chord_positions is not None:
        prog["chord_count"] = min(15, len(chord_positions))
        prog["chord_positions"] = list(chord_positions[:15]) + [0] * max(0, 24 - len(chord_positions[:15]))
    prog["arp_mask"] = arp_mask & 0xFFFF
    prog["arp_mask_len"] = max(1, min(16, arp_mask_len))
    return encode_nl3_program(prog, msg_type=0x20, bank=0x04, location=0x00, force_unison_off=True).hex(" ")


def load_nl3_syx_bank(path: str | Path) -> list[dict[str, Any]]:
    data = Path(path).read_bytes()
    frames: list[bytes] = []
    pos = 0
    n = len(data)
    while pos < n:
        start = data.find(b"\xF0\x33", pos)
        if start < 0 or start + SYX_PROGRAM_SIZE > n:
            break
        cand = data[start : start + SYX_PROGRAM_SIZE]
        if cand[3] == 0x09 and cand[4] in (0x20, 0x21) and cand[260] == 0xF7:
            frames.append(cand)
            pos = start + SYX_PROGRAM_SIZE
            continue
        pos = start + 2
    decoded = [decode_nl3_program(f) for f in frames]
    decoded.sort(key=lambda p: (p["bank"], p["location"]))
    return decoded
