"""Packet builders, TFT GIF/image encoder, and thread-safe KD-87A controller."""
from __future__ import annotations

import datetime as _dt
import threading
import time
from dataclasses import dataclass
from typing import Callable

import numpy as np
from PIL import Image, ImageOps, ImageSequence

from .hid_windows import HidDeviceInfo, HidHandle, enumerate_devices
from .layout_kd87a import (
    CMD_DELAY_MS,
    DeviceSpec,
    KD87A_SPEC,
    LED_COUNT,
    READ_DELAY_MS,
    TFT_CHUNK_SIZE,
    TFT_FRAME_BYTES,
    TFT_HEADER_LEN,
    TFT_HEIGHT,
    TFT_MAX_FRAMES,
    TFT_SLOTS,
    TFT_WIDTH,
    USAGE_PAGE_CONTROL,
    USAGE_PAGE_TFT,
    USAGE_PAGE_TFT_FALLBACK,
)

CMD_COMMIT = 0x02
CMD_KEYMAP_BASE = 0x11
CMD_LED_EFFECT = 0x13
CMD_SETTINGS = 0x17
CMD_START = 0x18
CMD_RGB_BANK = 0x23
CMD_KEYMAP_FN = 0x27
CMD_CLOCK = 0x28
CMD_RGB_READ = 0xF5
CMD_FINISH = 0xF0

PACKET_LEN = 64


# ---------------------------------------------------------------------------
# Pure packet builders (64-byte payload, report ID excluded)
# ---------------------------------------------------------------------------

def ctrl_packet(cmd: int, sub: int = 0, value: int = 0) -> bytes:
    p = bytearray(PACKET_LEN)
    p[0] = 0x04
    p[1] = cmd & 0xFF
    p[2] = sub & 0xFF
    p[8] = value & 0xFF
    p[9] = (value >> 8) & 0xFF
    return bytes(p)


def ack_ok(resp: bytes, cmd: int) -> bool:
    return len(resp) >= 4 and resp[0] == 0x04 and resp[1] == (cmd & 0xFF) and resp[3] == 0x01


def lighting_packet(
    mode: int,
    r: int,
    g: int,
    b: int,
    colorful: int,
    brightness: int,
    speed: int,
    direction: int,
) -> bytes:
    p = bytearray(PACKET_LEN)
    p[0] = mode & 0xFF
    p[1] = max(0, min(255, int(r)))
    p[2] = max(0, min(255, int(g)))
    p[3] = max(0, min(255, int(b)))
    p[8] = max(0, min(2, int(colorful)))
    p[9] = max(0, min(5, int(brightness)))
    p[10] = max(0, min(5, int(speed)))
    p[11] = max(0, min(3, int(direction)))
    # Verified trailer in DeviceDriver.exe: AA 55.
    p[14] = 0xAA
    p[15] = 0x55
    return bytes(p)


def clock_packet(dt: _dt.datetime | None = None) -> bytes:
    if dt is None:
        dt = _dt.datetime.now()
    p = bytearray(PACKET_LEN)
    p[0] = 0x00
    p[1] = 0x01
    p[2] = 0x5A
    p[3] = dt.year % 100
    p[4] = dt.month
    p[5] = dt.day
    p[6] = dt.hour
    p[7] = dt.minute
    p[8] = dt.second
    p[9] = 0x00
    p[10] = 0x04
    p[62] = 0xAA
    p[63] = 0x55
    return bytes(p)


def settings_packet(
    disable_alt_tab: bool = False,
    disable_alt_f4: bool = False,
    disable_win: bool = False,
    fn_switch: bool = False,
    sleep: int = 0,
    response: int = 2,
) -> bytes:
    p = bytearray(PACKET_LEN)
    p[1] = 0x01
    p[2] = int(bool(disable_alt_tab))
    p[3] = int(bool(disable_alt_f4))
    p[4] = int(bool(disable_win))
    p[5] = int(bool(fn_switch))
    p[6] = max(0, min(3, int(sleep)))
    p[8] = max(0, min(5, int(response)))
    p[62] = 0xAA
    p[63] = 0x55
    return bytes(p)


def tft_slot_packet(slot: int) -> bytes:
    p = bytearray(PACKET_LEN)
    p[0] = 0x5A
    p[1] = slot & 0xFF
    p[62] = 0xAA
    p[63] = 0x55
    return bytes(p)


def keymap_bank(actions_144: list[tuple[int, int, int, int]] | dict[int, list[int]]) -> bytes:
    buf = bytearray(PACKET_LEN * 9)
    if isinstance(actions_144, dict):
        for idx, act in actions_144.items():
            if 0 <= idx < LED_COUNT and len(act) >= 4:
                off = idx * 4
                buf[off] = act[0] & 0xFF
                buf[off + 1] = act[1] & 0xFF
                buf[off + 2] = act[2] & 0xFF
                buf[off + 3] = act[3] & 0xFF
    else:
        for idx in range(min(LED_COUNT, len(actions_144))):
            act = actions_144[idx]
            off = idx * 4
            buf[off] = act[0] & 0xFF
            buf[off + 1] = act[1] & 0xFF
            buf[off + 2] = act[2] & 0xFF
            buf[off + 3] = act[3] & 0xFF
    buf[574] = 0xAA
    buf[575] = 0x55
    return bytes(buf)


def custom_rgb_bank(rgb_144: list[tuple[int, int, int]] | dict[int, list[int]]) -> bytes:
    buf = bytearray(PACKET_LEN * 9)
    for idx in range(LED_COUNT):
        off = idx * 4
        buf[off] = idx
        if isinstance(rgb_144, dict):
            col = rgb_144.get(idx, (0, 0, 0))
        elif idx < len(rgb_144):
            col = rgb_144[idx]
        else:
            col = (0, 0, 0)
        buf[off + 1] = max(0, min(255, int(col[0])))
        buf[off + 2] = max(0, min(255, int(col[1])))
        buf[off + 3] = max(0, min(255, int(col[2])))
    buf[574] = 0xAA
    buf[575] = 0x55
    return bytes(buf)


# ---------------------------------------------------------------------------
# TFT media loading, framing, RGB565 quantization, and payload encoding
# ---------------------------------------------------------------------------

@dataclass
class ProcessedFrame:
    preview: Image.Image      # 240x135 RGB quantized preview
    rgb565: bytes             # 64800 bytes
    delay_ms: int


def load_media_frames(path: str) -> list[tuple[Image.Image, int]]:
    """Load GIF/PNG/JPG/WebP/BMP as a list of composited RGBA frames + duration_ms."""
    frames: list[tuple[Image.Image, int]] = []
    with Image.open(path) as im:
        is_animated = getattr(im, "is_animated", False) and getattr(im, "n_frames", 1) > 1
        if not is_animated:
            img = ImageOps.exif_transpose(im).convert("RGBA")
            dur = int(im.info.get("duration") or 100)
            return [(img, max(20, dur))]

        size = im.size
        canvas = Image.new("RGBA", size, (0, 0, 0, 0))
        prev_canvas: Image.Image | None = None
        for idx in range(im.n_frames):
            im.seek(idx)
            dur = int(im.info.get("duration") or 100)
            if dur <= 0:
                dur = 100
            disposal = getattr(im, "disposal_method", 0)
            bbox = im.dispose_extent if hasattr(im, "dispose_extent") else (0, 0, size[0], size[1])
            if disposal == 3:
                prev_canvas = canvas.copy()
            raw = im.convert("RGBA")
            # Composite frame cleanly onto current RGBA canvas.
            if raw.size != size:
                layer = Image.new("RGBA", size, (0, 0, 0, 0))
                layer.paste(raw, (0, 0))
                raw = layer
            canvas = Image.alpha_composite(canvas, raw)
            frames.append((canvas.copy(), max(20, dur)))
            if disposal == 2:
                clear = Image.new("RGBA", (max(0, bbox[2] - bbox[0]), max(0, bbox[3] - bbox[1])), (0, 0, 0, 0))
                canvas.paste(clear, (bbox[0], bbox[1]))
            elif disposal == 3 and prev_canvas is not None:
                canvas = prev_canvas
    return frames


def _render_frame_to_canvas(
    img_rgba: Image.Image,
    fit_mode: str,
    zoom: float,
    pan_x: float,
    pan_y: float,
    bg_rgb: tuple[int, int, int],
) -> Image.Image:
    src_w, src_h = img_rgba.size
    zoom = max(0.5, min(3.0, float(zoom)))
    bg = Image.new("RGBA", (TFT_WIDTH, TFT_HEIGHT), (*bg_rgb, 255))

    if fit_mode == "stretch":
        target_w = max(1, int(round(TFT_WIDTH * zoom)))
        target_h = max(1, int(round(TFT_HEIGHT * zoom)))
    elif fit_mode == "contain":
        scale = min(TFT_WIDTH / src_w, TFT_HEIGHT / src_h) * zoom
        target_w = max(1, int(round(src_w * scale)))
        target_h = max(1, int(round(src_h * scale)))
    else:  # cover
        scale = max(TFT_WIDTH / src_w, TFT_HEIGHT / src_h) * zoom
        target_w = max(1, int(round(src_w * scale)))
        target_h = max(1, int(round(src_h * scale)))

    resized = img_rgba.resize((target_w, target_h), Image.Resampling.LANCZOS)
    max_shift_x = max(abs(target_w - TFT_WIDTH), TFT_WIDTH)
    max_shift_y = max(abs(target_h - TFT_HEIGHT), TFT_HEIGHT)
    cx = (TFT_WIDTH - target_w) / 2.0 + float(pan_x) * (max_shift_x / 2.0)
    cy = (TFT_HEIGHT - target_h) / 2.0 + float(pan_y) * (max_shift_y / 2.0)
    bg.alpha_composite(resized, dest=(int(round(cx)), int(round(cy)))) if (
        0 <= int(round(cx)) and 0 <= int(round(cy))
    ) else bg.paste(resized, (int(round(cx)), int(round(cy))), resized)
    return bg.convert("RGB")


def _rgb888_to_rgb565_dithered(arr: np.ndarray) -> np.ndarray:
    """Fast RGB565 quantization with ordered Bayer 4x4 dithering (no temporal flicker)."""
    # shortcut: uses Bayer 4x4 instead of Floyd-Steinberg for instant interactive GIF preview and zero flicker;
    # upgrade only if user reports banding on static gradients.
    bayer4 = (
        np.array(
            [
                [0, 8, 2, 10],
                [12, 4, 14, 6],
                [3, 11, 1, 9],
                [15, 7, 13, 5],
            ],
            dtype=np.float32,
        )
        / 16.0
        - 0.5
    )
    h, w, _ = arr.shape
    tiled = np.tile(bayer4, (h // 4 + 1, w // 4 + 1))[:h, :w, None]
    work = arr.astype(np.float32)
    # Scale dither amplitude to one quantization step per channel (R/B: 8, G: 4).
    work[:, :, 0] += tiled[:, :, 0] * 7.5
    work[:, :, 1] += tiled[:, :, 0] * 3.5
    work[:, :, 2] += tiled[:, :, 0] * 7.5
    return np.clip(work, 0, 255).astype(np.uint8)


def rgb_image_to_rgb565(
    img_rgb: Image.Image,
    dither: bool = True,
    byte_swap: bool = False,
) -> tuple[bytes, Image.Image]:
    """Convert a 240x135 RGB PIL image into RGB565 bytes + quantized preview image."""
    arr = np.asarray(img_rgb, dtype=np.uint8)
    if dither:
        arr = _rgb888_to_rgb565_dithered(arr)

    r = arr[:, :, 0].astype(np.uint16)
    g = arr[:, :, 1].astype(np.uint16)
    b = arr[:, :, 2].astype(np.uint16)
    px = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)

    dtype = ">u2" if byte_swap else "<u2"
    raw = px.astype(dtype).tobytes()

    # Reconstruct true 16-bit preview.
    rq = ((px >> 11) & 0x1F).astype(np.uint8)
    gq = ((px >> 5) & 0x3F).astype(np.uint8)
    bq = (px & 0x1F).astype(np.uint8)
    prev = np.empty_like(arr)
    prev[:, :, 0] = (rq << 3) | (rq >> 2)
    prev[:, :, 1] = (gq << 2) | (gq >> 4)
    prev[:, :, 2] = (bq << 3) | (bq >> 2)
    return raw, Image.fromarray(prev, mode="RGB")


def select_frame_indices(
    count: int,
    max_frames: int = TFT_MAX_FRAMES,
    frame_mode: str = "decimate",
    trim_start: int = 0,
    trim_end: int | None = None,
) -> list[int]:
    if count <= 0:
        return []
    if frame_mode == "trim":
        start = max(0, min(count - 1, int(trim_start)))
        end = count if trim_end is None else max(start + 1, min(count, int(trim_end)))
        end = min(end, start + max_frames)
        return list(range(start, end))
    if count <= max_frames:
        return list(range(count))
    idxs = np.linspace(0, count - 1, max_frames)
    return [int(round(x)) for x in idxs]


def process_frames(
    raw_frames: list[tuple[Image.Image, int]],
    fit_mode: str = "cover",
    zoom: float = 1.0,
    pan_x: float = 0.0,
    pan_y: float = 0.0,
    bg_rgb: tuple[int, int, int] = (0, 0, 0),
    max_frames: int = TFT_MAX_FRAMES,
    frame_mode: str = "decimate",
    trim_start: int = 0,
    trim_end: int | None = None,
    speed_mult: float = 1.0,
    fixed_delay_ms: int | None = None,
    dither: bool = True,
    byte_swap: bool = False,
) -> list[ProcessedFrame]:
    if not raw_frames:
        return []
    indices = select_frame_indices(len(raw_frames), max_frames, frame_mode, trim_start, trim_end)
    total_orig_ms = sum(max(20, d) for _, d in raw_frames)
    selected_orig_ms = sum(max(20, raw_frames[i][1]) for i in indices)
    delay_scale = (total_orig_ms / selected_orig_ms) if (
        frame_mode == "decimate" and len(raw_frames) > len(indices) and selected_orig_ms > 0
    ) else 1.0
    speed_mult = max(0.25, min(3.0, float(speed_mult)))

    result: list[ProcessedFrame] = []
    for i in indices:
        img_rgba, orig_dur = raw_frames[i]
        canvas = _render_frame_to_canvas(img_rgba, fit_mode, zoom, pan_x, pan_y, bg_rgb)
        raw565, preview = rgb_image_to_rgb565(canvas, dither=dither, byte_swap=byte_swap)
        if fixed_delay_ms is not None:
            dur = int(fixed_delay_ms)
        else:
            dur = int(round((orig_dur * delay_scale) / speed_mult))
        dur = max(20, min(510, dur))
        result.append(ProcessedFrame(preview=preview, rgb565=raw565, delay_ms=dur))
    return result


def encode_tft_payload(rgb565_frames: list[bytes], delays_ms: list[int]) -> tuple[bytes, int]:
    if not rgb565_frames:
        raise ValueError("Нет кадров для загрузки")
    if len(rgb565_frames) > TFT_MAX_FRAMES:
        raise ValueError(f"Максимум {TFT_MAX_FRAMES} кадров, получено {len(rgb565_frames)}")
    if len(rgb565_frames) != len(delays_ms):
        raise ValueError("Количество задержек не совпадает с количеством кадров")
    for idx, fr in enumerate(rgb565_frames):
        if len(fr) != TFT_FRAME_BYTES:
            raise ValueError(f"Кадр {idx} имеет неверный размер {len(fr)} (ожидалось {TFT_FRAME_BYTES})")

    header = bytearray([0xFF] * TFT_HEADER_LEN)
    count = len(rgb565_frames)
    header[0] = count & 0xFF
    # Matches DeviceDriver.exe 0x423B85..0x423B9D: every frame delay is stored in 2 ms units;
    # unused bytes stay 0xFF (no 0x00 terminator).
    for i, d_ms in enumerate(delays_ms):
        if 1 + i < TFT_HEADER_LEN:
            header[1 + i] = max(1, min(255, int(d_ms) // 2))

    raw_len = TFT_HEADER_LEN + count * TFT_FRAME_BYTES
    chunks = (raw_len + TFT_CHUNK_SIZE - 1) // TFT_CHUNK_SIZE
    padded_len = chunks * TFT_CHUNK_SIZE
    payload = bytearray(header)
    for fr in rgb565_frames:
        payload.extend(fr)
    if len(payload) < padded_len:
        payload.extend(b"\xFF" * (padded_len - len(payload)))
    return bytes(payload), chunks


# ---------------------------------------------------------------------------
# Hardware session manager
# ---------------------------------------------------------------------------

class KeyboardDevice:
    """Thread-safe controller for Dark Project KD-87A and detachable Numpad."""

    def __init__(
        self,
        spec: DeviceSpec = KD87A_SPEC,
        log_cb: Callable[[str], None] | None = None,
    ):
        self.spec = spec
        self._lock = threading.RLock()
        self._log_cb = log_cb

    def _log(self, msg: str) -> None:
        if self._log_cb:
            self._log_cb(f"[{self.spec.name}] {msg}")

    def detect(self) -> dict | None:
        """Return connected interface info dict or None."""
        devs = enumerate_devices(self.spec.vid, self.spec.pids)
        ctrl: HidDeviceInfo | None = None
        tft: HidDeviceInfo | None = None
        for d in devs:
            if d.usage_page == USAGE_PAGE_CONTROL and ctrl is None:
                ctrl = d
            elif self.spec.has_tft and d.usage_page == USAGE_PAGE_TFT:
                tft = d
            elif self.spec.has_tft and d.usage_page == USAGE_PAGE_TFT_FALLBACK and tft is None:
                tft = d
        if ctrl is None:
            return None
        return {
            "device_id": self.spec.id,
            "product_name": ctrl.product_name or self.spec.name,
            "vid": ctrl.vid,
            "pid": ctrl.pid,
            "ctrl_path": ctrl.path,
            "tft_path": tft.path if (self.spec.has_tft and tft) else None,
            "tft_page": tft.usage_page if (self.spec.has_tft and tft) else None,
        }

    def _require_device(self) -> dict:
        info = self.detect()
        if not info:
            raise RuntimeError(
                f"Устройство {self.spec.name} не найдено. Подключите его по USB-кабелю."
            )
        return info

    def _exchange(self, h: HidHandle, pkt64: bytes) -> bytes:
        time.sleep(CMD_DELAY_MS / 1000.0)
        h.send_feature(pkt64)
        time.sleep(READ_DELAY_MS / 1000.0)
        return h.get_feature()

    def _start_session(self, h: HidHandle, flag: int, attempts: int = 10) -> None:
        req = ctrl_packet(CMD_START, 0, flag)
        for _ in range(attempts):
            resp = self._exchange(h, req)
            if ack_ok(resp, CMD_START):
                return
            if any(resp) and resp[3] != 0xFF:
                return
            time.sleep(0.3)
        raise RuntimeError("Клавиатура не отвечает или занята. Попробуйте ещё раз.")

    def _commit(self, h: HidHandle) -> None:
        resp = self._exchange(h, ctrl_packet(CMD_COMMIT, 0, 0))
        if not ack_ok(resp, CMD_COMMIT):
            raise RuntimeError(f"COMMIT отклонён (статус 0x{resp[3]:02X})")

    def _finish(self, h: HidHandle, flag: int) -> None:
        try:
            resp = self._exchange(h, ctrl_packet(CMD_FINISH, 0, flag))
            if not ack_ok(resp, CMD_FINISH):
                status = f"статус 0x{resp[3]:02X}" if len(resp) >= 4 else "пустой ответ"
                self._log(f"FINISH предупреждение: {status}")
        except Exception as exc:
            self._log(f"FINISH предупреждение: {exc}")

    def _send_multi(self, h: HidHandle, data: bytes) -> None:
        if len(data) % PACKET_LEN != 0:
            raise ValueError("Размер многопакетного буфера должен быть кратен 64")
        for i in range(0, len(data), PACKET_LEN):
            pkt = data[i : i + PACKET_LEN]
            last_err: Exception | None = None
            for _ in range(10):
                try:
                    self._exchange(h, pkt)
                    last_err = None
                    break
                except Exception as exc:
                    last_err = exc
                    time.sleep(0.02)
            if last_err is not None:
                raise last_err
            time.sleep(0.002)

    def _write_setting(self, cmd: int, sub: int, value: int, payload: bytes | None = None) -> None:
        with self._lock:
            info = self._require_device()
            with HidHandle.open_control(info["ctrl_path"]) as h:
                self._start_session(h, 1)
                committed = False
                try:
                    resp = self._exchange(h, ctrl_packet(cmd, sub, value))
                    if not ack_ok(resp, cmd):
                        raise RuntimeError(f"Команда 0x{cmd:02X} отклонена (статус 0x{resp[3]:02X})")
                    if payload is not None:
                        self._exchange(h, payload)
                    self._commit(h)
                    committed = True
                finally:
                    self._finish(h, 1)
                if not committed:
                    raise RuntimeError("Операция не подтверждена")

    def query_status(self) -> dict:
        with self._lock:
            info = self._require_device()
            with HidHandle.open_control(info["ctrl_path"]) as h:
                req = bytearray(PACKET_LEN)
                req[0] = 0x20
                req[1] = 0x01
                time.sleep(CMD_DELAY_MS / 1000.0)
                h.send_feature(bytes(req))
                time.sleep(READ_DELAY_MS / 1000.0)
                resp = h.get_feature()
                valid = len(resp) >= 4 and resp[0] == 0x20 and resp[1] == 0x01
                wired_full = valid and resp[3] == 0xFF
                percent = 100 if wired_full else (resp[3] if valid and resp[3] <= 100 else -1)
                return {
                    "valid": valid,
                    "wired_full": wired_full,
                    "percent": percent,
                    "raw_head": resp[:16].hex(" "),
                }

    def set_lighting(
        self,
        mode: int,
        r: int,
        g: int,
        b: int,
        colorful: int,
        brightness: int,
        speed: int,
        direction: int,
    ) -> None:
        pkt = lighting_packet(mode, r, g, b, colorful, brightness, speed, direction)
        self._log(f"Подсветка: mode=0x{mode:02X} rgb=({r},{g},{b}) col={colorful} br={brightness} sp={speed} dir={direction}")
        self._write_setting(CMD_LED_EFFECT, 0, 1, pkt)

    def sync_clock(self, dt: _dt.datetime | None = None) -> None:
        if not self.spec.has_clock:
            raise RuntimeError(f"Устройство {self.spec.name} не оснащено экраном и часами")
        if dt is None:
            dt = _dt.datetime.now()
        self._log(f"Синхронизация часов: {dt.strftime('%Y-%m-%d %H:%M:%S')}")
        self._write_setting(CMD_CLOCK, 0, 1, clock_packet(dt))

    def set_settings(
        self,
        disable_alt_tab: bool = False,
        disable_alt_f4: bool = False,
        disable_win: bool = False,
        fn_switch: bool = False,
        sleep: int = 0,
        response: int = 2,
    ) -> None:
        pkt = settings_packet(disable_alt_tab, disable_alt_f4, disable_win, fn_switch, sleep, response)
        self._log(
            f"Настройки: win={int(disable_win)} alt_tab={int(disable_alt_tab)} "
            f"alt_f4={int(disable_alt_f4)} fn_sw={int(fn_switch)}"
        )
        self._write_setting(CMD_SETTINGS, 1, 1, pkt)

    def write_keymap(self, layer: int, actions_144: dict[int, list[int]] | list[tuple[int, int, int, int]]) -> None:
        cmd = CMD_KEYMAP_BASE if layer == 0 else CMD_KEYMAP_FN
        buf = keymap_bank(actions_144)
        self._log(f"Запись раскладки: слой {layer}")
        with self._lock:
            info = self._require_device()
            with HidHandle.open_control(info["ctrl_path"]) as h:
                self._start_session(h, 1)
                try:
                    resp = self._exchange(h, ctrl_packet(cmd, 0, 9))
                    if not ack_ok(resp, cmd):
                        raise RuntimeError(f"Раскладка отклонена (статус 0x{resp[3]:02X})")
                    self._send_multi(h, buf)
                    self._commit(h)
                finally:
                    self._finish(h, 1)

    def write_custom_rgb(self, rgb_144: dict[int, list[int]] | list[tuple[int, int, int]]) -> None:
        buf = custom_rgb_bank(rgb_144)
        self._log("Запись поклавишной RGB-схемы")
        with self._lock:
            info = self._require_device()
            with HidHandle.open_control(info["ctrl_path"]) as h:
                self._start_session(h, 0)
                try:
                    resp = self._exchange(h, ctrl_packet(CMD_RGB_BANK, 0, 9))
                    if not ack_ok(resp, CMD_RGB_BANK):
                        raise RuntimeError(f"RGB-банк отклонён (статус 0x{resp[3]:02X})")
                    self._send_multi(h, buf)
                    self._commit(h)
                finally:
                    self._finish(h, 0)

    def read_custom_rgb_raw(self) -> list[bytes]:
        """Read-only probe of command 0xF5 returning the 9 raw 64-byte data blocks."""
        with self._lock:
            info = self._require_device()
            with HidHandle.open_control(info["ctrl_path"]) as h:
                ack = self._exchange(h, ctrl_packet(CMD_RGB_READ, 0, 9))
                if not ack_ok(ack, CMD_RGB_READ):
                    raise RuntimeError(f"Чтение RGB отклонено (статус 0x{ack[3]:02X})")
                blocks: list[bytes] = []
                for _ in range(9):
                    time.sleep(CMD_DELAY_MS / 1000.0)
                    blocks.append(h.get_feature())
                self._exchange(h, ctrl_packet(CMD_COMMIT, 0, 0))
                return blocks

    def read_custom_rgb(self) -> dict[int, list[int]]:
        blocks = self.read_custom_rgb_raw()
        return parse_custom_rgb_blocks(blocks)

    def _prepare_tft_slot(self, ctrl: HidHandle, slot: int) -> None:
        # Select/activate TFT slot via 04 28 + 5A <slot>.
        # Firmware 0x4D5C resolves flash address from RAM set here (never byte[2] of 04 72);
        # omitting or failing this causes 04 72 to overwrite SPI flash 0x00000000 (Home Screen).
        # Pre-transaction 04 17 is omitted: firmware 0x4728 only writes key-lock/sleep settings
        # to 0x9000 and silently clears user key-lock flags.
        self._start_session(ctrl, 0)
        r1 = self._exchange(ctrl, ctrl_packet(CMD_CLOCK, 0, 1))
        self._log(f"TFT pre1 (04 28): {r1[:8].hex(' ')}")
        if not ack_ok(r1, CMD_CLOCK):
            raise RuntimeError(f"Выбор слота экрана (0x28) отклонён (статус 0x{r1[3]:02X})")
        # Wait for MCU main loop to finish any active TFT SPI draw and enter state 6.
        time.sleep(0.060)
        r_slot = self._exchange(ctrl, tft_slot_packet(slot))
        self._log(f"TFT slot (5A {slot:02X}): {r_slot[:8].hex(' ')}")
        if len(r_slot) >= 4 and r_slot[3] == 0xFF:
            raise RuntimeError(f"Слот экрана {slot} отклонён (статус 0xFF)")
        # Firmware 0x43D8 runs 0x10C34 (50 ms delay + SPI draw) before transitioning to state 3.
        time.sleep(0.120)
        self._commit(ctrl)

    def select_tft_slot(self, slot: int) -> None:
        if not self.spec.has_tft:
            raise RuntimeError(f"Устройство {self.spec.name} не оснащено экраном")
        if not (1 <= slot <= TFT_SLOTS):
            raise ValueError(f"Слот экрана должен быть 1..{TFT_SLOTS}")
        self._log(f"Переключение экрана на слот {slot}")
        with self._lock:
            info = self._require_device()
            with HidHandle.open_control(info["ctrl_path"]) as ctrl:
                self._prepare_tft_slot(ctrl, slot)
                time.sleep(0.060)
                self._finish(ctrl, 0)

    def upload_tft(
        self,
        payload: bytes,
        slot: int,
        progress_cb: Callable[[int, int], None] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> None:
        if not self.spec.has_tft:
            raise RuntimeError(f"Устройство {self.spec.name} не оснащено экраном")
        if not (1 <= slot <= TFT_SLOTS):
            raise ValueError(f"Слот экрана должен быть 1..{TFT_SLOTS}")
        if len(payload) % TFT_CHUNK_SIZE != 0 or not payload:
            raise ValueError("Размер TFT payload должен быть ненулевым и кратным 4096")

        total_chunks = len(payload) // TFT_CHUNK_SIZE
        self._log(f"Загрузка на экран: слот {slot}, блоков {total_chunks}")

        with self._lock:
            info = self._require_device()
            if not info["tft_path"]:
                raise RuntimeError("Не найден интерфейс экрана (0xFF68)")

            with HidHandle.open_control(info["ctrl_path"]) as ctrl, HidHandle.open_tft(info["tft_path"]) as tft:
                self._prepare_tft_slot(ctrl, slot)
                time.sleep(0.060)

                # Transaction 3: open TFT upload (04 72) and stream 4096-byte chunks on 0xFF68.
                tft.flush_queue()
                self._start_session(ctrl, 0)
                ok = False
                try:
                    resp = self._exchange(ctrl, ctrl_packet(0x72, slot, total_chunks))
                    self._log(f"TFT begin (04 72 slot={slot} chunks={total_chunks}): {resp[:10].hex(' ')}")
                    if not ack_ok(resp, 0x72):
                        raise RuntimeError(f"Команда 0x72 отклонена (статус 0x{resp[3]:02X})")
                    for i in range(total_chunks):
                        if cancel_event and cancel_event.is_set():
                            raise RuntimeError("Загрузка отменена пользователем")
                        chunk = payload[i * TFT_CHUNK_SIZE : (i + 1) * TFT_CHUNK_SIZE]
                        tft.write_chunk(chunk, timeout_ms=2500)
                        ack = tft.read_ack(65, timeout_ms=1000)
                        if i < 3 or i == total_chunks - 1 or ack is None:
                            self._log(
                                f"TFT chunk {i + 1}/{total_chunks} ACK: "
                                f"{ack[:8].hex(' ') if ack is not None else 'timeout'}"
                            )
                        if ack is None:
                            raise RuntimeError(f"Нет подтверждения от экрана на блоке {i + 1}/{total_chunks}")
                        if progress_cb:
                            progress_cb(i + 1, total_chunks)
                    self._commit(ctrl)
                    time.sleep(0.060)
                    self._finish(ctrl, 0)
                    ok = True
                    self._log("Загрузка на экран завершена")
                finally:
                    if not ok:
                        self._finish(ctrl, 0)


def parse_custom_rgb_blocks(blocks: list[bytes]) -> dict[int, list[int]]:
    """Parse 9x64-byte data blocks from 0xF5 into {light_index: [r, g, b]}."""
    # Hardware-verified on DP-KD-87A-000102-GMS: each block starts at offset 0 with [id, r, g, b] x 16.
    stream = b"".join(blocks)
    result: dict[int, list[int]] = {}
    for i in range(LED_COUNT):
        off = i * 4
        if off + 3 >= len(stream):
            break
        led_id = stream[off]
        r, g, b = stream[off + 1], stream[off + 2], stream[off + 3]
        if led_id < LED_COUNT:
            result[led_id] = [r, g, b]
    return result
