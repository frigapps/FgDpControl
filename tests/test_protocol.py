"""Unit tests for packet builders, TFT encoder, key layout, and atomic storage."""
from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from dark_project_control.layout_kd87a import (
    KD87A_KEYS,
    LED_COUNT,
    NUMPAD_KEYS,
    TFT_CHUNK_SIZE,
    TFT_FRAME_BYTES,
    TFT_HEADER_LEN,
    TFT_HEIGHT,
    TFT_MAX_FRAMES,
    TFT_WIDTH,
    format_action_short,
)
from dark_project_control.protocol import (
    KeyboardDevice,
    ack_ok,
    clock_packet,
    ctrl_packet,
    custom_rgb_bank,
    encode_tft_payload,
    keymap_bank,
    lighting_packet,
    load_media_frames,
    parse_custom_rgb_blocks,
    process_frames,
    rgb_image_to_rgb565,
    settings_packet,
    tft_slot_packet,
)
from dark_project_control.storage import AppState, StateStore, get_data_dir, import_stock_darkproject_db


class TestLayoutAndPackets(unittest.TestCase):
    def test_kd87a_layout_integrity(self):
        self.assertEqual(len(KD87A_KEYS), 84)
        idxs = [k.light_index for k in KD87A_KEYS]
        self.assertEqual(len(idxs), len(set(idxs)))
        for idx in idxs:
            self.assertGreaterEqual(idx, 0)
            self.assertLess(idx, LED_COUNT)

    def test_numpad_layout_integrity(self):
        self.assertEqual(len(NUMPAD_KEYS), 21)
        idxs = [k.light_index for k in NUMPAD_KEYS]
        self.assertEqual(len(idxs), len(set(idxs)))
        for idx in idxs:
            self.assertGreaterEqual(idx, 0)
            self.assertLess(idx, LED_COUNT)
        codes = {k.code: k.light_index for k in NUMPAD_KEYS}
        self.assertEqual(codes[0x4A], 117)  # Home
        self.assertEqual(codes[0x4C], 119)  # Delete

    def test_format_action_short_labels(self):
        self.assertEqual(format_action_short([2, 0, 0x4C, 0]), "Del")
        self.assertEqual(format_action_short([2, 0, 0x46, 0]), "PrtSc")
        self.assertEqual(format_action_short([2, 0, 0x58, 0]), "NEnt")
        self.assertEqual(format_action_short([2, 0, 0x5F, 0]), "Num7")

    def test_ctrl_packet_and_ack(self):
        p = ctrl_packet(0x72, slot := 2, 0x0123)
        self.assertEqual(len(p), 64)
        self.assertEqual(p[0], 0x04)
        self.assertEqual(p[1], 0x72)
        self.assertEqual(p[2], slot)
        self.assertEqual(p[8], 0x23)
        self.assertEqual(p[9], 0x01)
        self.assertTrue(ack_ok(bytes([0x04, 0x72, 0x00, 0x01]), 0x72))
        self.assertFalse(ack_ok(bytes([0x04, 0x72, 0x00, 0xFF]), 0x72))

    def test_lighting_packet_trailer_aa55(self):
        p = lighting_packet(0x01, 10, 20, 30, 0, 5, 3, 2)
        self.assertEqual(len(p), 64)
        self.assertEqual(p[0:4], bytes([0x01, 10, 20, 30]))
        self.assertEqual(p[8:12], bytes([0, 5, 3, 2]))
        self.assertEqual(p[14:16], bytes([0xAA, 0x55]))

    def test_clock_packet(self):
        when = dt.datetime(2026, 12, 24, 15, 30, 45)
        p = clock_packet(when)
        self.assertEqual(len(p), 64)
        self.assertEqual(p[0:3], bytes([0x00, 0x01, 0x5A]))
        self.assertEqual(p[3:9], bytes([26, 12, 24, 15, 30, 45]))
        self.assertEqual(p[9:11], bytes([0x00, 0x04]))
        self.assertEqual(p[62:64], bytes([0xAA, 0x55]))

    def test_settings_packet(self):
        p = settings_packet(True, False, True, True, sleep=2, response=3)
        self.assertEqual(len(p), 64)
        self.assertEqual(p[1:9], bytes([1, 1, 0, 1, 1, 2, 0, 3]))
        self.assertEqual(p[62:64], bytes([0xAA, 0x55]))

    def test_tft_pre_packets(self):
        s1 = tft_slot_packet(1)
        s2 = tft_slot_packet(2)
        self.assertEqual(s1[0:2], bytes([0x5A, 1]))
        self.assertEqual(s1[62:64], bytes([0xAA, 0x55]))
        self.assertEqual(s2[0:2], bytes([0x5A, 2]))
        self.assertEqual(s2[62:64], bytes([0xAA, 0x55]))

    def test_keymap_bank(self):
        buf = keymap_bank({1: [0x05, 0x03, 0x00, 0x00], 94: [0x02, 0x01, 0x06, 0x00]})
        self.assertEqual(len(buf), 576)
        self.assertEqual(buf[4:8], bytes([0x05, 0x03, 0x00, 0x00]))
        self.assertEqual(buf[94 * 4 : 94 * 4 + 4], bytes([0x02, 0x01, 0x06, 0x00]))
        self.assertEqual(buf[574:576], bytes([0xAA, 0x55]))

    def test_custom_rgb_bank(self):
        buf = custom_rgb_bank({1: [255, 10, 20]})
        self.assertEqual(len(buf), 576)
        self.assertEqual(buf[0:4], bytes([0, 0, 0, 0]))
        self.assertEqual(buf[4:8], bytes([1, 255, 10, 20]))
        self.assertEqual(buf[574:576], bytes([0xAA, 0x55]))

    def test_parse_custom_rgb_blocks_matches_hardware(self):
        blocks = []
        for b in range(9):
            blk = bytearray()
            for j in range(16):
                idx = b * 16 + j
                if idx == 1:
                    blk.extend([idx, 0, 253, 253])
                elif idx == 130:
                    blk.extend([idx, 12, 34, 56])
                else:
                    blk.extend([idx, 0, 0, 0])
            blocks.append(bytes(blk))
        parsed = parse_custom_rgb_blocks(blocks)
        self.assertEqual(len(parsed), 144)
        self.assertEqual(parsed[1], [0, 253, 253])
        self.assertEqual(parsed[130], [12, 34, 56])
        self.assertEqual(parsed[0], [0, 0, 0])


class TestTftEncoding(unittest.TestCase):
    def test_rgb565_le_colors(self):
        cases = [
            ((255, 0, 0), bytes([0x00, 0xF8])),
            ((0, 255, 0), bytes([0xE0, 0x07])),
            ((0, 0, 255), bytes([0x1F, 0x00])),
            ((255, 255, 255), bytes([0xFF, 0xFF])),
            ((0, 0, 0), bytes([0x00, 0x00])),
        ]
        for color, expected in cases:
            img = Image.new("RGB", (4, 4), color)
            raw, _ = rgb_image_to_rgb565(img, dither=False, byte_swap=False)
            self.assertEqual(raw[:2], expected, f"Failed for {color}")

    def test_static_payload_encoding(self):
        frame = b"\x12\x34" * (TFT_WIDTH * TFT_HEIGHT)
        payload, chunks = encode_tft_payload([frame], [100])
        self.assertEqual(len(payload) % TFT_CHUNK_SIZE, 0)
        self.assertEqual(len(payload) // TFT_CHUNK_SIZE, chunks)
        self.assertEqual(payload[0], 1)
        self.assertEqual(payload[1], 50)
        self.assertEqual(payload[2], 0xFF)
        self.assertEqual(payload[TFT_HEADER_LEN : TFT_HEADER_LEN + TFT_FRAME_BYTES], frame)
        self.assertEqual(payload[-1], 0xFF)

    def test_multiframe_header_and_decimation(self):
        raw_frames = [(Image.new("RGBA", (240, 135), (i * 2 % 255, 100, 50, 255)), 50) for i in range(100)]
        proc = process_frames(raw_frames, max_frames=TFT_MAX_FRAMES, frame_mode="decimate", dither=True)
        self.assertEqual(len(proc), TFT_MAX_FRAMES)
        orig_total = sum(d for _, d in raw_frames)
        new_total = sum(f.delay_ms for f in proc)
        self.assertLess(abs(orig_total - new_total), 500)

        payload, chunks = encode_tft_payload([f.rgb565 for f in proc], [f.delay_ms for f in proc])
        self.assertEqual(payload[0], TFT_MAX_FRAMES)
        self.assertEqual(payload[1], max(1, min(255, proc[0].delay_ms // 2)))
        self.assertEqual(payload[1 + TFT_MAX_FRAMES], 0xFF)
        self.assertEqual(len(payload), chunks * TFT_CHUNK_SIZE)

    def test_stock_gif_if_present(self):
        p = Path(r"C:\Program Files (x86)\DarkProject\gif\KD-87A\0.gif")
        if not p.exists():
            self.skipTest("Stock GIF not installed")
        raw = load_media_frames(str(p))
        self.assertEqual(len(raw), 62)
        proc = process_frames(raw, dither=True)
        self.assertEqual(len(proc), 62)
        payload, chunks = encode_tft_payload([f.rgb565 for f in proc], [f.delay_ms for f in proc])
        self.assertGreater(chunks, 900)
        self.assertEqual(len(payload), chunks * TFT_CHUNK_SIZE)


class TestStorage(unittest.TestCase):
    def test_atomic_save_load_and_backup_recovery(self):
        with tempfile.TemporaryDirectory() as td:
            store = StateStore(Path(td))
            s1 = AppState()
            self.assertFalse(s1.settings["auto_sync_clock"])
            s1.lighting["mode"] = 0x07
            s1.custom_rgb[1] = [11, 22, 33]
            s1.keymap_fn[2] = [0x03, 0xE9, 0x00, 0x00]
            store.save(s1)

            # Second save populates backup.
            s1.lighting["brightness"] = 2
            store.save(s1)

            loaded = store.load()
            self.assertEqual(loaded.lighting["mode"], 0x07)
            self.assertEqual(loaded.lighting["brightness"], 2)
            self.assertEqual(loaded.custom_rgb[1], [11, 22, 33])
            self.assertEqual(loaded.keymap_fn[2], [0x03, 0xE9, 0x00, 0x00])

            # Corrupt primary -> recovers from backup.
            store.state_path.write_text("{broken json", encoding="utf-8")
            recovered = store.load()
            self.assertEqual(recovered.lighting["mode"], 0x07)

    def test_legacy_state_migration_and_multidevice(self):
        legacy = {
            "lighting": {"mode": 1, "rgb": [255, 0, 255], "colorful": 0, "brightness": 5, "speed": 3, "direction": 0},
            "custom_rgb": {},
            "keymap_base": {"116": [2, 0, 76, 0]},
            "keymap_fn": {},
            "settings": {"disable_win": True},
            "tft": {"last_slot": 2},
        }
        state = AppState.from_dict(legacy)
        self.assertEqual(state.active_device, "both")
        self.assertEqual(state.device("kd87a").lighting["rgb"], [255, 0, 255])
        self.assertEqual(state.device("kd87a").keymap_base[116], [2, 0, 76, 0])
        self.assertEqual(state.device("numpad").keymap_base, {})
        state.device("numpad").keymap_base[117] = [2, 0, 70, 0]
        roundtrip = AppState.from_dict(json.loads(json.dumps(state.to_dict())))
        self.assertEqual(roundtrip.active_device, "both")
        self.assertEqual(roundtrip.device("kd87a").keymap_base[116], [2, 0, 76, 0])
        self.assertEqual(roundtrip.device("numpad").keymap_base[117], [2, 0, 70, 0])

    def test_import_stock_db(self):
        with tempfile.TemporaryDirectory() as td:
            db_dir = Path(td)
            for fname, rows, rgb_rows in (
                ("KD-87A_datav2.db", [(0, 73, 2, 76, 0), (0, 74, 2, 70, 0)], []),
                ("Numpad_datav2.db", [(0, 74, 2, 70, 0)], [(74, 0x00FF8040)]),
            ):
                con = sqlite3.connect(db_dir / fname)
                con.execute("CREATE TABLE t_profile_data (profile INT, status INT)")
                con.execute("INSERT INTO t_profile_data VALUES (1, 1)")
                con.execute(
                    "CREATE TABLE t_key_macro_data "
                    "(profile INT, fn_layer INT, key_code INT, macro_type INT, macro_value INT, macro_value2 INT)"
                )
                for r in rows:
                    con.execute("INSERT INTO t_key_macro_data VALUES (1, ?, ?, ?, ?, ?)", r)
                con.execute("CREATE TABLE t_customlight_data (customlight_id INT, profile INT)")
                con.execute("INSERT INTO t_customlight_data VALUES (1, 1)")
                con.execute("CREATE TABLE t_customrgb_data (customlight_id INT, keycode INT, rgbvalue INT)")
                for kc, rv in rgb_rows:
                    con.execute("INSERT INTO t_customrgb_data VALUES (1, ?, ?)", (kc, rv))
                con.execute(
                    "CREATE TABLE t_light_data "
                    "(profile INT, mode INT, brightness INT, speed INT, direction INT, colorful INT, color_value INT, status INT)"
                )
                con.execute("INSERT INTO t_light_data VALUES (1, 1, 5, 3, 0, 0, 16776960, 1)")
                con.commit()
                con.close()

            state = AppState()
            state.device("kd87a").lighting["rgb"] = [255, 0, 255]
            summary = import_stock_darkproject_db(state, db_dir=db_dir, overwrite_existing=False)
            self.assertEqual(summary["kd87a_keys"], 2)
            self.assertEqual(summary["numpad_keys"], 1)
            self.assertEqual(summary["numpad_rgb"], 1)
            self.assertEqual(state.device("kd87a").keymap_base[116], [2, 0, 76, 0])
            self.assertEqual(state.device("kd87a").keymap_base[117], [2, 0, 70, 0])
            self.assertEqual(state.device("kd87a").lighting["rgb"], [255, 0, 255])
            self.assertEqual(state.device("numpad").keymap_base[117], [2, 0, 70, 0])
            self.assertEqual(state.device("numpad").custom_rgb[117], [0x40, 0x80, 0xFF])
            self.assertEqual(state.device("numpad").lighting["mode"], 1)

    def test_slot_preview_save_and_load(self):
        with tempfile.TemporaryDirectory() as td:
            store = StateStore(Path(td))
            state = AppState()

            # Single-frame PNG
            im1 = Image.new("RGB", (240, 135), (255, 0, 128))
            meta1 = store.save_slot_preview(1, [(im1, 100)], "static.png")
            state.tft["slots"]["1"] = meta1
            p1, label1 = store.get_slot_preview_path(1, state.tft)
            self.assertIsNotNone(p1)
            self.assertEqual(p1.suffix.lower(), ".png")
            self.assertEqual(label1, "static.png")
            loaded1 = load_media_frames(str(p1))
            self.assertEqual(len(loaded1), 1)

            # Multi-frame GIF
            frames = [
                (Image.new("RGB", (240, 135), (255, 0, 0)), 80),
                (Image.new("RGB", (240, 135), (0, 255, 0)), 100),
                (Image.new("RGB", (240, 135), (0, 0, 255)), 120),
            ]
            meta2 = store.save_slot_preview(2, frames, "anim.gif")
            state.tft["slots"]["2"] = meta2
            p2, label2 = store.get_slot_preview_path(2, state.tft)
            self.assertIsNotNone(p2)
            self.assertEqual(p2.suffix.lower(), ".gif")
            self.assertEqual(label2, "anim.gif")
            loaded2 = load_media_frames(str(p2))
            self.assertEqual(len(loaded2), 3)

            # Overwrite slot 2 with single-frame PNG cleans up old .gif
            meta2b = store.save_slot_preview(2, [(im1, 100)], "new.png")
            self.assertFalse(p2.exists())
            state.tft["slots"]["2"] = meta2b
            p2b, label2b = store.get_slot_preview_path(2, state.tft)
            self.assertEqual(p2b.suffix.lower(), ".png")
            self.assertEqual(label2b, "new.png")

    def test_get_data_dir_migrates_legacy_folder(self):
        with tempfile.TemporaryDirectory() as td:
            legacy = Path(td) / "DarkProjectControl"
            legacy_gifs = legacy / "gifs"
            legacy_gifs.mkdir(parents=True)
            (legacy / "state.json").write_text('{"active_device":"both"}', encoding="utf-8")
            (legacy_gifs / "sample.gif").write_bytes(b"GIF89a")

            with mock.patch.dict(os.environ, {"APPDATA": td}):
                data_dir = get_data_dir()

            self.assertEqual(data_dir, Path(td) / "FgDpControl")
            self.assertTrue((data_dir / "state.json").exists())
            self.assertTrue((data_dir / "gifs" / "sample.gif").exists())
            # Legacy directory stays untouched.
            self.assertTrue((legacy / "state.json").exists())

    def test_save_app_ico_multisize(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt5.QtWidgets import QApplication
        from dark_project_control.widgets import save_app_ico

        _app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as td:
            ico_path = save_app_ico(Path(td) / "fgdpcontrol.ico")
            self.assertTrue(ico_path.exists())
            with Image.open(ico_path) as im:
                sizes = set(im.info.get("sizes") or [])
                self.assertIn((16, 16), sizes)
                self.assertIn((32, 32), sizes)
                self.assertIn((256, 256), sizes)


class TestTftProtocolSequence(unittest.TestCase):
    class _FakeCtrlHandle:
        def __init__(self, slot_status: int = 0x01):
            self.sent: list[bytes] = []
            self._last_resp = bytes(64)
            self._slot_status = slot_status

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def send_feature(self, pkt64: bytes) -> None:
            self.sent.append(pkt64)
            if pkt64[0] == 0x04:
                self._last_resp = bytes([0x04, pkt64[1], 0x00, 0x01]) + bytes(60)
            elif pkt64[0] == 0x5A:
                self._last_resp = bytes([0x5A, pkt64[1], 0x00, self._slot_status]) + bytes(60)
            else:
                self._last_resp = bytes(64)

        def get_feature(self) -> bytes:
            return self._last_resp

    class _FakeTftHandle:
        def __init__(self):
            self.flushed = False
            self.chunks: list[bytes] = []

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def flush_queue(self) -> None:
            self.flushed = True

        def write_chunk(self, chunk: bytes, timeout_ms: int = 2500) -> None:
            self.chunks.append(chunk)

        def read_ack(self, length: int = 65, timeout_ms: int = 1000) -> bytes:
            return bytes([0x01, 0x5A, 0x02]) + bytes(length - 3)

    def test_select_tft_slot_persists_without_wiping_settings(self):
        dev = KeyboardDevice()
        ctrl = self._FakeCtrlHandle()
        info = {"ctrl_path": "fake_ctrl", "tft_path": "fake_tft"}
        with (
            mock.patch.object(KeyboardDevice, "detect", return_value=info),
            mock.patch("dark_project_control.protocol.HidHandle.open_control", return_value=ctrl),
            mock.patch("dark_project_control.protocol.time.sleep"),
        ):
            dev.select_tft_slot(2)

        tags = [p[1] if p[0] == 0x04 else p[0] for p in ctrl.sent]
        self.assertEqual(tags, [0x18, 0x28, 0x5A, 0x02, 0xF0])
        self.assertNotIn(0x17, tags)
        slot_pkt = next(p for p in ctrl.sent if p[0] == 0x5A)
        self.assertEqual(slot_pkt[1], 2)

    def test_upload_tft_persists_slot2_via_finish(self):
        dev = KeyboardDevice()
        ctrl = self._FakeCtrlHandle()
        tft = self._FakeTftHandle()
        payload = b"\xAB" * (TFT_CHUNK_SIZE * 2)
        info = {"ctrl_path": "fake_ctrl", "tft_path": "fake_tft"}
        with (
            mock.patch.object(KeyboardDevice, "detect", return_value=info),
            mock.patch("dark_project_control.protocol.HidHandle.open_control", return_value=ctrl),
            mock.patch("dark_project_control.protocol.HidHandle.open_tft", return_value=tft),
            mock.patch("dark_project_control.protocol.time.sleep"),
        ):
            dev.upload_tft(payload, slot=2)

        tags = [p[1] if p[0] == 0x04 else p[0] for p in ctrl.sent]
        self.assertEqual(tags, [0x18, 0x28, 0x5A, 0x02, 0x18, 0x72, 0x02, 0xF0])
        self.assertNotIn(0x17, tags)
        self.assertTrue(tft.flushed)
        self.assertEqual(len(tft.chunks), 2)
        self.assertEqual(b"".join(tft.chunks), payload)

    def test_upload_tft_aborts_before_0x72_if_slot_rejected(self):
        dev = KeyboardDevice()
        ctrl = self._FakeCtrlHandle(slot_status=0xFF)
        tft = self._FakeTftHandle()
        payload = b"\xCD" * TFT_CHUNK_SIZE
        info = {"ctrl_path": "fake_ctrl", "tft_path": "fake_tft"}
        with (
            mock.patch.object(KeyboardDevice, "detect", return_value=info),
            mock.patch("dark_project_control.protocol.HidHandle.open_control", return_value=ctrl),
            mock.patch("dark_project_control.protocol.HidHandle.open_tft", return_value=tft),
            mock.patch("dark_project_control.protocol.time.sleep"),
        ):
            with self.assertRaises(RuntimeError):
                dev.upload_tft(payload, slot=2)

        tags = [p[1] if p[0] == 0x04 else p[0] for p in ctrl.sent]
        self.assertNotIn(0x72, tags)
        self.assertEqual(tft.chunks, [])


if __name__ == "__main__":
    unittest.main()
