"""Atomic JSON state persistence, multi-device profiles, stock DB import, and GIF library."""
from __future__ import annotations

import copy
import json
import os
import shutil
import sqlite3
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .layout_kd87a import (
    DEVICE_SPECS,
    KD87A_SPEC,
    MODIFIER_CODE_TO_BIT,
    NUMPAD_SPEC,
)


def get_data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    path = Path(base) / "FgDpControl"
    legacy = Path(base) / "DarkProjectControl"
    if not path.exists() and legacy.exists():
        try:
            shutil.copytree(legacy, path)
        except OSError:
            pass
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_gifs_dir(data_dir: Path | None = None) -> Path:
    path = (data_dir or get_data_dir()) / "gifs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_stock_db_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "DarkProject Driver Files" / "db"


DEFAULT_LIGHTING: dict = {
    "mode": 0x0B,
    "rgb": [79, 140, 255],
    "colorful": 1,
    "brightness": 5,
    "speed": 3,
    "direction": 0,
}

DEFAULT_SETTINGS: dict = {
    "disable_win": False,
    "disable_alt_tab": False,
    "disable_alt_f4": False,
    "fn_switch": False,
    "auto_sync_clock": False,
    "tft_byte_swap": False,
}

DEFAULT_TFT: dict = {
    "last_slot": 1,
    "fit_mode": "cover",
    "dither": True,
    "speed_mult": 1.0,
    "bg_rgb": [0, 0, 0],
    "slots": {},
}

DEFAULT_STATE: dict = {
    "lighting": DEFAULT_LIGHTING,
    "custom_rgb": {},
    "keymap_base": {},
    "keymap_fn": {},
    "settings": DEFAULT_SETTINGS,
    "tft": DEFAULT_TFT,
}


def _deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            if k in ("custom_rgb", "keymap_base", "keymap_fn"):
                out[k] = copy.deepcopy(v)
            else:
                out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _int_keys(d: dict) -> dict[int, list[int]]:
    res: dict[int, list[int]] = {}
    if not isinstance(d, dict):
        return res
    for k, v in d.items():
        try:
            if isinstance(v, list):
                res[int(k)] = [int(x) for x in v]
        except (ValueError, TypeError):
            continue
    return res


@dataclass
class DeviceState:
    lighting: dict = field(default_factory=lambda: copy.deepcopy(DEFAULT_LIGHTING))
    custom_rgb: dict[int, list[int]] = field(default_factory=dict)
    keymap_base: dict[int, list[int]] = field(default_factory=dict)
    keymap_fn: dict[int, list[int]] = field(default_factory=dict)
    settings: dict = field(default_factory=lambda: copy.deepcopy(DEFAULT_SETTINGS))
    tft: dict = field(default_factory=lambda: copy.deepcopy(DEFAULT_TFT))

    def to_dict(self) -> dict:
        raw = asdict(self)
        raw["custom_rgb"] = {str(k): v for k, v in self.custom_rgb.items()}
        raw["keymap_base"] = {str(k): v for k, v in self.keymap_base.items()}
        raw["keymap_fn"] = {str(k): v for k, v in self.keymap_fn.items()}
        return raw

    @classmethod
    def from_dict(cls, data: dict | None) -> "DeviceState":
        merged = _deep_merge(DEFAULT_STATE, data if isinstance(data, dict) else {})
        return cls(
            lighting=merged["lighting"],
            custom_rgb=_int_keys(merged["custom_rgb"]),
            keymap_base=_int_keys(merged["keymap_base"]),
            keymap_fn=_int_keys(merged["keymap_fn"]),
            settings=merged["settings"],
            tft=merged["tft"],
        )


def _default_devices() -> dict[str, DeviceState]:
    return {dev_id: DeviceState() for dev_id in DEVICE_SPECS}


VALID_TARGETS = ("both", "kd87a", "numpad")


@dataclass
class AppState:
    active_device: str = "both"
    migrated_stock_remaps: bool = False
    devices: dict[str, DeviceState] = field(default_factory=_default_devices)

    def device(self, dev_id: str) -> DeviceState:
        if dev_id not in self.devices:
            self.devices[dev_id] = DeviceState()
        return self.devices[dev_id]

    # Backward-compatible proxy properties pointing to KD-87A state.
    @property
    def lighting(self) -> dict:
        return self.device("kd87a").lighting

    @lighting.setter
    def lighting(self, value: dict) -> None:
        self.device("kd87a").lighting = value

    @property
    def custom_rgb(self) -> dict[int, list[int]]:
        return self.device("kd87a").custom_rgb

    @custom_rgb.setter
    def custom_rgb(self, value: dict[int, list[int]]) -> None:
        self.device("kd87a").custom_rgb = value

    @property
    def keymap_base(self) -> dict[int, list[int]]:
        return self.device("kd87a").keymap_base

    @keymap_base.setter
    def keymap_base(self, value: dict[int, list[int]]) -> None:
        self.device("kd87a").keymap_base = value

    @property
    def keymap_fn(self) -> dict[int, list[int]]:
        return self.device("kd87a").keymap_fn

    @keymap_fn.setter
    def keymap_fn(self, value: dict[int, list[int]]) -> None:
        self.device("kd87a").keymap_fn = value

    @property
    def settings(self) -> dict:
        return self.device("kd87a").settings

    @settings.setter
    def settings(self, value: dict) -> None:
        self.device("kd87a").settings = value

    @property
    def tft(self) -> dict:
        return self.device("kd87a").tft

    @tft.setter
    def tft(self, value: dict) -> None:
        self.device("kd87a").tft = value

    def to_dict(self) -> dict:
        return {
            "active_device": self.active_device if self.active_device in VALID_TARGETS else "both",
            "migrated_stock_remaps": bool(self.migrated_stock_remaps),
            "devices": {
                dev_id: self.device(dev_id).to_dict()
                for dev_id in DEVICE_SPECS
            },
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AppState":
        if not isinstance(data, dict):
            return cls()
        devices = _default_devices()
        if isinstance(data.get("devices"), dict):
            raw_devs = data["devices"]
            for dev_id in DEVICE_SPECS:
                if dev_id in raw_devs:
                    devices[dev_id] = DeviceState.from_dict(raw_devs[dev_id])
            active = str(data.get("active_device", "both"))
            if active not in VALID_TARGETS:
                active = "both"
            migrated = bool(data.get("migrated_stock_remaps", False))
            return cls(active_device=active, migrated_stock_remaps=migrated, devices=devices)
        # Legacy single-device state.json migration -> KD-87A.
        devices["kd87a"] = DeviceState.from_dict(data)
        return cls(active_device="both", migrated_stock_remaps=False, devices=devices)


def _convert_stock_macro(
    macro_type: int,
    macro_value: int,
    macro_value2: int,
) -> list[int] | None:
    mt = int(macro_type)
    v1 = int(macro_value)
    v2 = int(macro_value2)
    if mt == 2:
        if v2 == 0 and v1 in MODIFIER_CODE_TO_BIT:
            return [0x02, MODIFIER_CODE_TO_BIT[v1], 0x00, 0x00]
        return [0x02, v2 & 0xFF, v1 & 0xFF, 0x00]
    if mt == 3:
        return [0x03, v1 & 0xFF, 0x00, 0x00]
    if mt == 1:
        return [0x01, v1 & 0xFF, v2 & 0xFF, 0x00]
    if mt == 5:
        return [0x05, 0x03, 0x00, 0x00]
    return None


def _colorref_to_rgb(value: int) -> list[int]:
    v = int(value)
    return [v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF]


def import_stock_darkproject_db(
    state: AppState,
    db_dir: Path | None = None,
    overwrite_existing: bool = False,
) -> dict[str, int]:
    """Read-only import of key remaps (and Numpad RGB/lighting) from stock SQLite DBs."""
    root = db_dir or get_stock_db_dir()
    summary = {"kd87a_keys": 0, "numpad_keys": 0, "numpad_rgb": 0}
    sources = (
        ("kd87a", KD87A_SPEC, root / "KD-87A_datav2.db"),
        ("numpad", NUMPAD_SPEC, root / "Numpad_datav2.db"),
    )

    for dev_id, spec, db_path in sources:
        if not db_path.exists():
            continue
        dev_state = state.device(dev_id)
        by_code = spec.keys_by_code()
        uri = f"{db_path.resolve().as_uri()}?mode=ro"
        con = sqlite3.connect(uri, uri=True)
        try:
            cur = con.cursor()
            # Determine active profile (fallback to profile 1).
            active_profile = 1
            try:
                row = cur.execute(
                    "SELECT profile FROM t_profile_data WHERE status = 1 ORDER BY profile LIMIT 1"
                ).fetchone()
                if row and row[0] is not None:
                    active_profile = int(row[0])
            except sqlite3.Error:
                pass

            # Import key remaps.
            try:
                rows = cur.execute(
                    "SELECT fn_layer, key_code, macro_type, macro_value, macro_value2 "
                    "FROM t_key_macro_data WHERE profile = ?",
                    (active_profile,),
                ).fetchall()
            except sqlite3.Error:
                rows = []

            for fn_layer, key_code, macro_type, macro_value, macro_value2 in rows:
                kdef = by_code.get(int(key_code))
                if not kdef:
                    continue
                action = _convert_stock_macro(macro_type, macro_value, macro_value2)
                if not action:
                    continue
                target = dev_state.keymap_fn if int(fn_layer) == 1 else dev_state.keymap_base
                if overwrite_existing or kdef.light_index not in target:
                    target[kdef.light_index] = action
                    summary[f"{dev_id}_keys"] += 1

            # For Numpad only, also pull saved per-key RGB and lighting if not yet customized.
            if dev_id == "numpad":
                if not dev_state.custom_rgb or overwrite_existing:
                    try:
                        rgb_rows = cur.execute(
                            "SELECT keycode, rgbvalue FROM t_customrgb_data "
                            "WHERE customlight_id = ("
                            "  SELECT customlight_id FROM t_customlight_data WHERE profile = ? LIMIT 1"
                            ")",
                            (active_profile,),
                        ).fetchall()
                    except sqlite3.Error:
                        rgb_rows = []
                    for keycode, rgbvalue in rgb_rows:
                        kdef = by_code.get(int(keycode))
                        if not kdef:
                            continue
                        if overwrite_existing or kdef.light_index not in dev_state.custom_rgb:
                            dev_state.custom_rgb[kdef.light_index] = _colorref_to_rgb(rgbvalue)
                            summary["numpad_rgb"] += 1

                if dev_state.lighting == DEFAULT_LIGHTING or overwrite_existing:
                    try:
                        lrow = cur.execute(
                            "SELECT mode, brightness, speed, direction, colorful, color_value "
                            "FROM t_light_data WHERE profile = ? AND status = 1 LIMIT 1",
                            (active_profile,),
                        ).fetchone()
                    except sqlite3.Error:
                        lrow = None
                    if lrow is not None:
                        mode, br, sp, direction, colorful, col_val = lrow
                        dev_state.lighting = {
                            "mode": int(mode),
                            "rgb": _colorref_to_rgb(col_val),
                            "colorful": int(colorful),
                            "brightness": int(br),
                            "speed": int(sp),
                            "direction": int(direction),
                        }
        finally:
            con.close()

    return summary


class StateStore:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or get_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.data_dir / "state.json"
        self.backup_path = self.data_dir / "state.backup.json"
        self.gifs_dir = get_gifs_dir(self.data_dir)
        self.slots_dir = self.data_dir / "slots"
        self.slots_dir.mkdir(parents=True, exist_ok=True)

    def load(self) -> AppState:
        for candidate in (self.state_path, self.backup_path):
            if not candidate.exists():
                continue
            try:
                raw = json.loads(candidate.read_text(encoding="utf-8"))
                return AppState.from_dict(raw)
            except (OSError, json.JSONDecodeError, ValueError):
                continue
        return AppState()

    def save(self, state: AppState) -> None:
        tmp = self.data_dir / "state.json.tmp"
        text = json.dumps(state.to_dict(), ensure_ascii=False, indent=2)
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        if self.state_path.exists():
            try:
                shutil.copy2(self.state_path, self.backup_path)
            except OSError:
                pass
        os.replace(tmp, self.state_path)

    def export_profile(self, state: AppState, dest_path: str | Path) -> None:
        dest = Path(dest_path)
        dest.write_text(json.dumps(state.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    def import_profile(self, src_path: str | Path) -> AppState:
        raw = json.loads(Path(src_path).read_text(encoding="utf-8"))
        return AppState.from_dict(raw)

    # Preset GIF library
    def list_presets(self) -> list[Path]:
        exts = {".gif", ".png", ".jpg", ".jpeg", ".webp", ".bmp"}
        files = [p for p in self.gifs_dir.iterdir() if p.is_file() and p.suffix.lower() in exts]
        files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return files

    def save_preset(self, src_path: str | Path, name: str | None = None) -> Path:
        src = Path(src_path)
        if name:
            safe = "".join(c for c in name if c.isalnum() or c in " -_().").strip() or src.stem
            dst_name = f"{safe}{src.suffix.lower()}"
        else:
            dst_name = src.name
        dst = self.gifs_dir / dst_name
        if dst.resolve() != src.resolve():
            if dst.exists():
                dst = self.gifs_dir / f"{dst.stem}_{int(time.time())}{dst.suffix}"
            shutil.copy2(src, dst)
        return dst

    def delete_preset(self, preset_path: str | Path) -> None:
        p = Path(preset_path)
        if p.exists() and p.parent.resolve() == self.gifs_dir.resolve():
            p.unlink()

    # Uploaded TFT slot previews
    def save_slot_preview(
        self,
        slot: int,
        frames: list[tuple],
        label: str,
    ) -> dict:
        if not frames:
            raise ValueError("Нет кадров для сохранения превью слота")
        for old in self.slots_dir.glob(f"slot_{int(slot)}.*"):
            try:
                old.unlink()
            except OSError:
                pass
        if len(frames) == 1:
            filename = f"slot_{int(slot)}.png"
            dst = self.slots_dir / filename
            frames[0][0].convert("RGB").save(dst, format="PNG")
        else:
            filename = f"slot_{int(slot)}.gif"
            dst = self.slots_dir / filename
            pil_frames = [im.convert("RGB") for im, _ in frames]
            durations = [max(20, int(d)) for _, d in frames]
            pil_frames[0].save(
                dst,
                format="GIF",
                save_all=True,
                append_images=pil_frames[1:],
                duration=durations,
                loop=0,
                disposal=2,
            )
        return {"file": filename, "label": label}

    def get_slot_preview_path(self, slot: int, tft_state: dict) -> tuple[Path | None, str]:
        slots = tft_state.get("slots") if isinstance(tft_state, dict) else None
        if not isinstance(slots, dict):
            return None, ""
        meta = slots.get(str(int(slot)))
        if not isinstance(meta, dict):
            return None, ""
        filename = str(meta.get("file") or "")
        label = str(meta.get("label") or "")
        if not filename:
            return None, ""
        path = self.slots_dir / Path(filename).name
        if path.exists() and path.is_file():
            return path, label
        return None, ""
