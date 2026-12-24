"""Main window with unified Both mode (KD-87A + Numpad) and per-device overrides."""
from __future__ import annotations

import ctypes
import sys

from PyQt5.QtCore import QSize, Qt, QTimer
from PyQt5.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .frameless_win import FramelessMainWindow
from .layout_kd87a import DEVICE_SPECS, KD87A_SPEC, NUMPAD_SPEC
from .protocol import KeyboardDevice
from .storage import StateStore, VALID_TARGETS, import_stock_darkproject_db
from .theme import build_dark_qss
from .ui_keymap import KeymapTab
from .ui_lighting import CustomRgbTab, LightingTab
from .ui_settings import SettingsTab
from .ui_tft import TftTab
from .widgets import make_app_icon, make_icon
from .worker import HidWorker


class _BothCard(QPushButton):
    """Primary sidebar card for simultaneous KD-87A + Numpad control."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("deviceCard")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(62)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(10)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(make_icon("keyboard", "#a6bdf0", 20).pixmap(20, 20))
        icon_lbl.setFixedSize(22, 22)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lay.addWidget(icon_lbl)

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        title = QLabel("Оба вместе")
        title.setStyleSheet("font-size: 13px; font-weight: 700; color: #f0f4fc;")
        title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        col.addWidget(title)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.kd_dot, self.kd_lbl = self._make_chip("Клава")
        self.np_dot, self.np_lbl = self._make_chip("Нампад")
        row.addWidget(self.kd_dot, 0, Qt.AlignVCenter)
        row.addWidget(self.kd_lbl, 0, Qt.AlignVCenter)
        row.addWidget(self.np_dot, 0, Qt.AlignVCenter)
        row.addWidget(self.np_lbl, 0, Qt.AlignVCenter)
        row.addStretch(1)
        col.addLayout(row)
        lay.addLayout(col, 1)

    @staticmethod
    def _make_chip(text: str) -> tuple[QLabel, QLabel]:
        dot = QLabel()
        dot.setFixedSize(7, 7)
        dot.setStyleSheet("background-color: #4b5568; border-radius: 3px;")
        dot.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lbl = QLabel(text)
        lbl.setStyleSheet("font-size: 11px; color: #7e8aa0;")
        lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        return dot, lbl

    def set_status(self, kd_ok: bool, np_ok: bool) -> None:
        self.kd_dot.setStyleSheet(
            f"background-color: {'#34d399' if kd_ok else '#4b5568'}; border-radius: 3px;"
        )
        self.kd_lbl.setStyleSheet(
            f"font-size: 11px; color: {'#4ade80' if kd_ok else '#7e8aa0'};"
        )
        self.np_dot.setStyleSheet(
            f"background-color: {'#34d399' if np_ok else '#4b5568'}; border-radius: 3px;"
        )
        self.np_lbl.setStyleSheet(
            f"font-size: 11px; color: {'#4ade80' if np_ok else '#7e8aa0'};"
        )


class _SingleDeviceRow(QPushButton):
    """Compact secondary sidebar selector for an individual device."""

    def __init__(self, dev_id: str, title: str, icon_name: str, parent=None):
        super().__init__(parent)
        self.dev_id = dev_id
        self.setObjectName("deviceSubCard")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(36)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(8)

        ico = QLabel()
        ico.setPixmap(make_icon(icon_name, "#8f9bb3", 15).pixmap(15, 15))
        ico.setFixedSize(16, 16)
        ico.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lay.addWidget(ico)

        lbl = QLabel(title)
        lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #cfd6e6;")
        lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lay.addWidget(lbl, 1)

        self.dot = QLabel()
        self.dot.setFixedSize(7, 7)
        self.dot.setStyleSheet("background-color: #4b5568; border-radius: 3px;")
        self.dot.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lay.addWidget(self.dot, 0, Qt.AlignVCenter)

    def set_connected(self, connected: bool) -> None:
        color = "#34d399" if connected else "#4b5568"
        self.dot.setStyleSheet(f"background-color: {color}; border-radius: 3px;")


class MainWindow(FramelessMainWindow):
    PAGE_TFT = 0
    PAGE_LIGHTING = 1
    PAGE_RGB = 2
    PAGE_KEYMAP = 3
    PAGE_SETTINGS = 4

    def __init__(self, start_monitor: bool = True):
        super().__init__()
        self.setWindowTitle("FG Dark Project Control")
        self.setWindowIcon(make_app_icon())
        self.resize(1220, 810)
        self.setMinimumSize(1040, 720)

        self.store = StateStore()
        self.state = self.store.load()
        if not self.state.migrated_stock_remaps:
            try:
                import_stock_darkproject_db(self.state, overwrite_existing=False)
                self.state.migrated_stock_remaps = True
                self.store.save(self.state)
            except Exception:
                pass

        self._active_target = self.state.active_device if self.state.active_device in VALID_TARGETS else "both"
        self.devices: dict[str, KeyboardDevice] = {
            "kd87a": KeyboardDevice(KD87A_SPEC, log_cb=self._on_device_log),
            "numpad": KeyboardDevice(NUMPAD_SPEC, log_cb=self._on_device_log),
        }
        self._conn_info: dict[str, dict | None] = {"kd87a": None, "numpad": None}
        self._did_auto_sync_clock = False

        self.worker = HidWorker(self)
        self.worker.job_started.connect(self._on_job_started)
        self.worker.job_progress.connect(self._on_job_progress)
        self.worker.job_finished.connect(self._on_job_finished)
        self.worker.log_line.connect(self._append_log)
        self.worker.start()

        self._build_ui()
        self._select_target(self._active_target, save=False)

        self._presence_timer = QTimer(self)
        self._presence_timer.setInterval(3000)
        self._presence_timer.timeout.connect(self._check_presence)
        if start_monitor:
            self._check_presence()
            self._presence_timer.start()

    def _target_device_ids(self) -> list[str]:
        if self._active_target == "both":
            return ["kd87a", "numpad"]
        return [self._active_target]

    def _build_ui(self) -> None:
        central = QWidget()
        root_v = QVBoxLayout(central)
        root_v.setContentsMargins(0, 0, 0, 0)
        root_v.setSpacing(0)
        root_v.addWidget(self.title_bar)

        shell = QHBoxLayout()
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # ---- Sidebar ----
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(228)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(14, 14, 14, 16)
        sb.setSpacing(6)

        # Targets
        dev_hdr = QLabel("УСТРОЙСТВА")
        dev_hdr.setObjectName("sidebarHeader")
        sb.addWidget(dev_hdr)
        sb.addSpacing(2)

        self.target_group = QButtonGroup(self)
        self.target_group.setExclusive(True)

        self.both_card = _BothCard()
        self.both_card.clicked.connect(lambda: self._select_target("both"))
        self.target_group.addButton(self.both_card)
        sb.addWidget(self.both_card)

        self.single_cards: dict[str, _SingleDeviceRow] = {
            "kd87a": _SingleDeviceRow("kd87a", "Только KD-87A", "keyboard"),
            "numpad": _SingleDeviceRow("numpad", "Только Numpad", "numpad"),
        }
        for dev_id, card in self.single_cards.items():
            self.target_group.addButton(card)
            card.clicked.connect(lambda _=False, did=dev_id: self._select_target(did))
            sb.addWidget(card)
        sb.addSpacing(18)

        # Navigation
        nav_hdr = QLabel("РАЗДЕЛЫ")
        nav_hdr.setObjectName("sidebarHeader")
        sb.addWidget(nav_hdr)
        sb.addSpacing(2)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_btns: dict[int, QPushButton] = {}
        nav_items = (
            (self.PAGE_TFT, "Экран и GIF", "screen"),
            (self.PAGE_LIGHTING, "Подсветка", "sparkle"),
            (self.PAGE_RGB, "По клавишам", "palette"),
            (self.PAGE_KEYMAP, "Клавиши", "keyboard"),
            (self.PAGE_SETTINGS, "Настройки", "sliders"),
        )
        for page_idx, label, ico in nav_items:
            b = QPushButton(f"  {label}")
            b.setObjectName("navBtn")
            b.setIcon(make_icon(ico, "#9ba5ba", 18))
            b.setIconSize(QSize(18, 18))
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, idx=page_idx: self._show_page(idx))
            self.nav_group.addButton(b, page_idx)
            self.nav_btns[page_idx] = b
            sb.addWidget(b)

        sb.addStretch(1)

        self.quick_clock_btn = QPushButton("  Синхр. время")
        self.quick_clock_btn.setIcon(make_icon("clock", "#cbd5e1", 16))
        self.quick_clock_btn.setIconSize(QSize(16, 16))
        self.quick_clock_btn.setCursor(Qt.PointingHandCursor)
        self.quick_clock_btn.setToolTip("Синхронизирует время и включает экран часов поверх слота 2")
        self.quick_clock_btn.clicked.connect(self._sync_clock)
        sb.addWidget(self.quick_clock_btn)

        shell.addWidget(sidebar)

        # ---- Right content area ----
        right = QWidget()
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lay.setSpacing(0)

        self.stack = QStackedWidget()
        self.tft_tab = TftTab(self.state, self.store)
        self.lighting_tab = LightingTab(self._active_target, self.state)
        self.rgb_tab = CustomRgbTab(self._active_target, self.state)
        self.keymap_tab = KeymapTab(self._active_target, self.state)
        self.settings_tab = SettingsTab(self._active_target, self.state, self.store)

        self.stack.addWidget(self.tft_tab)       # 0
        self.stack.addWidget(self.lighting_tab)  # 1
        self.stack.addWidget(self.rgb_tab)       # 2
        self.stack.addWidget(self.keymap_tab)    # 3
        self.stack.addWidget(self.settings_tab)  # 4
        r_lay.addWidget(self.stack, 1)

        strip = QFrame()
        strip.setObjectName("statusStrip")
        strip.setFixedHeight(32)
        st_lay = QHBoxLayout(strip)
        st_lay.setContentsMargins(20, 0, 20, 0)
        st_lay.setSpacing(8)
        self.status_dot = QLabel()
        self.status_dot.setFixedSize(7, 7)
        self.status_dot.setStyleSheet("background-color: #4ade80; border-radius: 3px;")
        self.status_lbl = QLabel("Готово")
        self.status_lbl.setStyleSheet("font-size: 12px; color: #9aa6be;")
        st_lay.addWidget(self.status_dot, 0, Qt.AlignVCenter)
        st_lay.addWidget(self.status_lbl, 1, Qt.AlignVCenter)
        r_lay.addWidget(strip)

        shell.addWidget(right, 1)
        root_v.addLayout(shell, 1)
        self.setCentralWidget(central)

        self._show_page(self.PAGE_TFT if self._active_target != "numpad" else self.PAGE_LIGHTING)

        for tab in (self.tft_tab, self.lighting_tab, self.rgb_tab, self.keymap_tab, self.settings_tab):
            tab.state_changed.connect(self._save_state)

        self.tft_tab.upload_requested.connect(self._upload_tft)
        self.tft_tab.switch_slot_requested.connect(self._switch_tft_slot)
        self.tft_tab.cancel_requested.connect(self.worker.cancel_current)
        self.lighting_tab.apply_requested.connect(self._apply_lighting)
        self.lighting_tab.apply_all_devices_requested.connect(self._apply_lighting_both)
        self.rgb_tab.apply_requested.connect(self._apply_custom_rgb)
        self.rgb_tab.read_requested.connect(self._read_custom_rgb)
        self.keymap_tab.apply_layer_requested.connect(self._apply_keymap_layer)
        self.settings_tab.reconnect_requested.connect(self._check_presence)
        self.settings_tab.sync_clock_requested.connect(self._sync_clock)
        self.settings_tab.apply_settings_requested.connect(self._apply_settings)
        self.settings_tab.apply_all_requested.connect(self._apply_all_profile)
        self.settings_tab.profile_imported.connect(self._on_profile_imported)
        self.settings_tab.tft_swap_changed.connect(self.tft_tab.refresh_encoding)

    def _set_status(self, text: str, kind: str = "ok") -> None:
        colors = {"ok": "#4ade80", "busy": "#4f8cff", "err": "#fb7185"}
        self.status_dot.setStyleSheet(f"background-color: {colors.get(kind, '#9aa6be')}; border-radius: 3px;")
        self.status_lbl.setText(text)

    def _show_page(self, idx: int) -> None:
        if idx == self.PAGE_TFT and self._active_target == "numpad":
            idx = self.PAGE_LIGHTING
        self.stack.setCurrentIndex(idx)
        btn = self.nav_btns.get(idx)
        if btn:
            btn.setChecked(True)

    def _select_target(self, target_id: str, save: bool = True) -> None:
        if target_id not in VALID_TARGETS:
            return
        self._active_target = target_id
        self.state.active_device = target_id
        has_kd = target_id in ("both", "kd87a")

        if target_id == "both":
            self.both_card.setChecked(True)
        else:
            self.single_cards[target_id].setChecked(True)

        self.nav_btns[self.PAGE_TFT].setVisible(has_kd)
        self.quick_clock_btn.setVisible(has_kd)
        if not has_kd and self.stack.currentIndex() == self.PAGE_TFT:
            self._show_page(self.PAGE_LIGHTING)

        self.lighting_tab.set_target(target_id, self.state)
        self.rgb_tab.set_target(target_id, self.state)
        self.keymap_tab.set_target(target_id, self.state)
        self.settings_tab.set_target(target_id, self.state)
        self._update_settings_conn_text()

        if save:
            self._save_state()

    def _on_device_log(self, msg: str) -> None:
        self.worker.log_line.emit(msg)

    def _append_log(self, msg: str) -> None:
        self.settings_tab.append_log(msg)

    def _save_state(self) -> None:
        try:
            self.store.save(self.state)
        except Exception as exc:
            self._set_status(f"Ошибка сохранения настроек: {exc}", "err")

    def _update_settings_conn_text(self) -> None:
        parts = []
        for did in self._target_device_ids():
            info = self._conn_info.get(did)
            name = DEVICE_SPECS[did].name
            parts.append(f"{name}: подключено" if info else f"{name}: не найдено")
        self.settings_tab.set_connection_text("   ·   ".join(parts))

    def _check_presence(self) -> None:
        if self.worker.is_busy():
            return
        was_kd = self._conn_info.get("kd87a") is not None
        was_np = self._conn_info.get("numpad") is not None
        for dev_id, dev in self.devices.items():
            info = dev.detect()
            self._conn_info[dev_id] = info
            self.single_cards[dev_id].set_connected(info is not None)
        kd_now = self._conn_info.get("kd87a") is not None
        np_now = self._conn_info.get("numpad") is not None
        self.both_card.set_status(kd_now, np_now)
        self._update_settings_conn_text()

        if kd_now and not was_kd and self.state.device("kd87a").settings.get("auto_sync_clock", False) and not self._did_auto_sync_clock:
            self._did_auto_sync_clock = True
            self._sync_clock()
        elif not kd_now:
            self._did_auto_sync_clock = False

        # Auto-sync newly connected Numpad when working in unified Both mode.
        if np_now and not was_np and self._active_target == "both":
            self._sync_numpad_on_connect()

    def _sync_numpad_on_connect(self) -> None:
        kd_ds = self.state.device("kd87a")
        np_ds = self.state.device("numpad")
        synced_l = dict(kd_ds.lighting)
        synced_l["rgb"] = list(kd_ds.lighting.get("rgb", [79, 140, 255]))
        np_ds.lighting = synced_l
        for k in ("disable_win", "disable_alt_tab", "disable_alt_f4", "fn_switch"):
            np_ds.settings[k] = bool(kd_ds.settings.get(k, False))
        self._save_state()

        s = dict(np_ds.settings)
        lcfg = dict(np_ds.lighting)
        rgb = dict(np_ds.custom_rgb)
        km0 = dict(np_ds.keymap_base)
        dev = self.devices["numpad"]

        def job(_p, _c):
            dev.set_settings(
                disable_alt_tab=bool(s.get("disable_alt_tab", False)),
                disable_alt_f4=bool(s.get("disable_alt_f4", False)),
                disable_win=bool(s.get("disable_win", False)),
                fn_switch=bool(s.get("fn_switch", False)),
            )
            if km0:
                dev.write_keymap(0, km0)
            mode = int(lcfg.get("mode", 0x0B))
            if mode == 0x80 and rgb:
                dev.write_custom_rgb(rgb)
            r, g, b = (lcfg.get("rgb") or [79, 140, 255])[:3]
            dev.set_lighting(
                mode, int(r), int(g), int(b),
                int(lcfg.get("colorful", 0)),
                int(lcfg.get("brightness", 5)),
                int(lcfg.get("speed", 3)),
                int(lcfg.get("direction", 0)),
            )
            return "Numpad подключён и синхронизирован с KD-87A"

        self.worker.submit("sync_numpad", job)

    def _run_on_targets(self, dev_ids: list[str], label: str, fn_per_dev) -> str:
        applied: list[str] = []
        offline: list[str] = []
        for did in dev_ids:
            dev = self.devices[did]
            if dev.detect():
                fn_per_dev(did, dev)
                applied.append(dev.spec.name)
            else:
                offline.append(dev.spec.name)
        if not applied:
            raise RuntimeError("Устройства не найдены. Подключите по USB-кабелю.")
        msg = f"{label}: {', '.join(applied)}"
        if offline:
            msg += f" (для {', '.join(offline)} сохранено)"
        return msg

    # Worker job dispatchers
    def _upload_tft(self, payload: bytes, slot: int) -> None:
        self.tft_tab.set_uploading(True)
        dev = self.devices["kd87a"]

        def job(progress, cancel):
            dev.upload_tft(
                payload,
                slot,
                progress_cb=lambda c, t: progress(c, t, ""),
                cancel_event=cancel,
            )
            return f"Анимация загружена в слот {slot}"

        self.worker.submit("tft_upload", job)

    def _switch_tft_slot(self, slot: int) -> None:
        dev = self.devices["kd87a"]

        def job(_p, _c):
            dev.select_tft_slot(slot)
            return f"Экран переключён на слот {slot}"

        self.worker.submit("tft_slot", job)

    def _send_lighting(self, cfg: dict, dev_ids: list[str]) -> None:
        r, g, b = (cfg.get("rgb") or [79, 140, 255])[:3]

        def job(_p, _c):
            return self._run_on_targets(
                dev_ids,
                "Подсветка применена",
                lambda _did, dev: dev.set_lighting(
                    int(cfg.get("mode", 0x0B)),
                    int(r), int(g), int(b),
                    int(cfg.get("colorful", 0)),
                    int(cfg.get("brightness", 5)),
                    int(cfg.get("speed", 3)),
                    int(cfg.get("direction", 0)),
                ),
            )

        self.worker.submit("lighting", job)

    def _apply_lighting(self, cfg: dict) -> None:
        self._send_lighting(cfg, self._target_device_ids())

    def _apply_lighting_both(self, cfg: dict) -> None:
        for dev_id in DEVICE_SPECS:
            synced = dict(cfg)
            synced["rgb"] = list(cfg.get("rgb", [79, 140, 255]))
            self.state.device(dev_id).lighting = synced
        self._save_state()
        self._send_lighting(cfg, ["kd87a", "numpad"])

    def _apply_custom_rgb(self, rgb_by_dev: dict) -> None:
        dev_ids = list(rgb_by_dev.keys())
        br_map = {did: int(self.state.device(did).lighting.get("brightness", 5)) for did in dev_ids}

        def job(_p, _c):
            def apply_one(did: str, dev: KeyboardDevice) -> None:
                dev.write_custom_rgb(rgb_by_dev[did])
                dev.set_lighting(0x80, 0, 0, 0, 0, br_map[did], 3, 0)

            return self._run_on_targets(dev_ids, "Поклавишная подсветка применена", apply_one)

        self.worker.submit("custom_rgb", job)

    def _read_custom_rgb(self) -> None:
        dev_ids = self._target_device_ids()

        def job(_p, _c):
            result: dict[str, dict[int, list[int]]] = {}
            for did in dev_ids:
                dev = self.devices[did]
                if dev.detect():
                    result[did] = dev.read_custom_rgb()
            if not result:
                raise RuntimeError("Устройства не найдены. Подключите по USB-кабелю.")
            return result

        self.worker.submit("read_rgb", job)

    def _apply_keymap_layer(self, layer: int, maps_by_dev: dict) -> None:
        dev_ids = list(maps_by_dev.keys())
        layer_name = "Основной слой применён" if layer == 0 else "Fn-слой применён"

        def job(_p, _c):
            return self._run_on_targets(
                dev_ids,
                layer_name,
                lambda did, dev: dev.write_keymap(layer, maps_by_dev[did]),
            )

        self.worker.submit("keymap", job)

    def _sync_clock(self) -> None:
        dev = self.devices["kd87a"]

        def job(_p, _c):
            dev.sync_clock()
            return "Время на экране синхронизировано"

        self.worker.submit("clock", job)

    def _apply_settings(self, s: dict) -> None:
        dev_ids = self._target_device_ids()

        def job(_p, _c):
            return self._run_on_targets(
                dev_ids,
                "Настройки применены",
                lambda _did, dev: dev.set_settings(
                    disable_alt_tab=bool(s.get("disable_alt_tab", False)),
                    disable_alt_f4=bool(s.get("disable_alt_f4", False)),
                    disable_win=bool(s.get("disable_win", False)),
                    fn_switch=bool(s.get("fn_switch", False)),
                ),
            )

        self.worker.submit("settings", job)

    def _apply_all_profile(self) -> None:
        dev_ids = self._target_device_ids()
        snapshots = {}
        for did in dev_ids:
            ds = self.state.device(did)
            snapshots[did] = (
                dict(ds.settings),
                dict(ds.lighting),
                dict(ds.custom_rgb),
                dict(ds.keymap_base),
                dict(ds.keymap_fn),
            )

        def job(_p, _c):
            def apply_one(did: str, dev: KeyboardDevice) -> None:
                s, lcfg, rgb, km0, km1 = snapshots[did]
                dev.set_settings(
                    disable_alt_tab=bool(s.get("disable_alt_tab", False)),
                    disable_alt_f4=bool(s.get("disable_alt_f4", False)),
                    disable_win=bool(s.get("disable_win", False)),
                    fn_switch=bool(s.get("fn_switch", False)),
                )
                if km0:
                    dev.write_keymap(0, km0)
                if km1:
                    dev.write_keymap(1, km1)
                if rgb:
                    dev.write_custom_rgb(rgb)
                r, g, b = (lcfg.get("rgb") or [79, 140, 255])[:3]
                dev.set_lighting(
                    int(lcfg.get("mode", 0x0B)),
                    int(r), int(g), int(b),
                    int(lcfg.get("colorful", 0)),
                    int(lcfg.get("brightness", 5)),
                    int(lcfg.get("speed", 3)),
                    int(lcfg.get("direction", 0)),
                )
                if dev.spec.has_clock and bool(s.get("auto_sync_clock", False)):
                    dev.sync_clock()

            return self._run_on_targets(dev_ids, "Профиль применён", apply_one)

        self.worker.submit("apply_all", job)

    def _on_profile_imported(self) -> None:
        self.lighting_tab.reload_state()
        self.rgb_tab.reload_state()
        self.keymap_tab.reload_state()
        self.settings_tab.reload_state()
        self.tft_tab.refresh_encoding()

    def _on_job_started(self, name: str) -> None:
        labels = {
            "tft_upload": "Загрузка анимации на экран…",
            "tft_slot": "Переключение слота экрана…",
            "lighting": "Применение подсветки…",
            "custom_rgb": "Применение поклавишной подсветки…",
            "read_rgb": "Чтение подсветки с устройств…",
            "keymap": "Сохранение раскладки…",
            "clock": "Синхронизация часов…",
            "settings": "Применение настроек…",
            "apply_all": "Применение профиля…",
            "sync_numpad": "Синхронизация подключённого Numpad…",
        }
        self._set_status(labels.get(name, "Выполнение…"), "busy")

    def _on_job_progress(self, cur: int, total: int, _text: str) -> None:
        self.tft_tab.set_upload_progress(cur, total)
        self._set_status(f"Загрузка на экран: {cur} / {total}", "busy")

    def _on_job_finished(self, name: str, ok: bool, result: object) -> None:
        kind = "ok" if ok else "err"
        if name == "tft_upload":
            self.tft_tab.set_upload_result(ok, str(result))
            self._set_status(str(result), kind)
        elif name == "tft_slot":
            msg = str(result) if ok else f"Ошибка: {result}"
            self.tft_tab.status_lbl.setText(msg)
            self.tft_tab.status_lbl.setStyleSheet(
                "color: #4ade80; font-size: 12px;" if ok else "color: #fb7185; font-size: 12px;"
            )
            self._set_status(msg, kind)
        elif name == "read_rgb":
            if ok and isinstance(result, dict):
                self.rgb_tab.apply_loaded_rgb(result)
                self._set_status("Поклавишная подсветка считана", "ok")
            else:
                self.rgb_tab.status_lbl.setText(str(result))
                self._set_status(f"Ошибка: {result}", "err")
        else:
            msg = str(result) if ok else f"Ошибка: {result}"
            self._set_status(msg, kind)
            if name == "lighting":
                self.lighting_tab.status_lbl.setText(msg)
            elif name == "custom_rgb":
                self.rgb_tab.status_lbl.setText(msg)
            elif name == "keymap":
                self.keymap_tab.status_lbl.setText(msg)
            elif name == "settings":
                self.settings_tab.status_lbl.setText(msg)

    def closeEvent(self, event) -> None:
        self._presence_timer.stop()
        self.tft_tab.stop_timers()
        self._save_state()
        self.worker.stop()
        event.accept()


def main() -> int:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("FgDpControl.App")
        except Exception:
            pass
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName("FgDpControl")
    app.setWindowIcon(make_app_icon())
    app.setStyle("Fusion")
    app.setStyleSheet(build_dark_qss())
    win = MainWindow()
    win.show()
    return app.exec_()
