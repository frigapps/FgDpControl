"""Settings tab: device status, clock sync, key behavior, profiles, stock import, and HID log."""
from __future__ import annotations

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .layout_kd87a import DEVICE_SPECS
from .storage import AppState, DeviceState, StateStore, import_stock_darkproject_db
from .widgets import SettingRow, make_icon


def _target_label(target_id: str) -> str:
    if target_id == "both":
        return "KD-87A + Numpad"
    return DEVICE_SPECS[target_id].name


class SettingsTab(QWidget):
    reconnect_requested = pyqtSignal()
    sync_clock_requested = pyqtSignal()
    apply_settings_requested = pyqtSignal(dict)
    apply_all_requested = pyqtSignal()
    profile_imported = pyqtSignal()
    tft_swap_changed = pyqtSignal()
    state_changed = pyqtSignal()

    def __init__(
        self,
        target_id: str,
        app_state: AppState,
        store: StateStore,
        parent=None,
    ):
        super().__init__(parent)
        self.target_id = target_id
        self.app_state = app_state
        self.dev_state = self._lead_state()
        self.store = store
        self._loading = False
        self._build_ui()
        self._load_state_to_ui()
        self._sync_target_visibility()

    def _lead_state(self) -> DeviceState:
        return self.app_state.device("numpad" if self.target_id == "numpad" else "kd87a")

    def set_target(self, target_id: str, app_state: AppState) -> None:
        self.target_id = target_id
        self.app_state = app_state
        self.dev_state = self._lead_state()
        self.page_title.setText(f"Настройки · {_target_label(target_id)}")
        self._load_state_to_ui()
        self._sync_target_visibility()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        content.setObjectName("transparent")
        root = QVBoxLayout(content)
        root.setContentsMargins(24, 16, 24, 16)
        root.setSpacing(10)

        self.page_title = QLabel(f"Настройки · {_target_label(self.target_id)}")
        self.page_title.setObjectName("pageTitle")
        root.addWidget(self.page_title)

        # Card 1: Connection & clock
        c1 = QFrame()
        c1.setObjectName("card")
        l1 = QVBoxLayout(c1)
        l1.setContentsMargins(18, 12, 18, 12)
        l1.setSpacing(8)

        h1 = QLabel("ПОДКЛЮЧЕНИЕ И ВРЕМЯ")
        h1.setObjectName("sectionTitle")
        l1.addWidget(h1)

        r1 = QHBoxLayout()
        r1.setSpacing(10)
        self.conn_info = QLabel("Проверка подключения…")
        self.conn_info.setStyleSheet("font-size: 13px; color: #dbe4f5;")
        self.reconnect_btn = QPushButton("Обновить")
        self.reconnect_btn.setIcon(make_icon("refresh", "#dce3f0", 15))
        self.reconnect_btn.clicked.connect(self.reconnect_requested.emit)
        self.clock_btn = QPushButton("Синхр. время")
        self.clock_btn.setIcon(make_icon("clock", "#dce3f0", 15))
        self.clock_btn.setToolTip("Синхронизирует время и включает экран часов поверх слота 2")
        self.clock_btn.clicked.connect(self.sync_clock_requested.emit)
        r1.addWidget(self.conn_info, 1)
        r1.addWidget(self.reconnect_btn)
        r1.addWidget(self.clock_btn)
        l1.addLayout(r1)

        self.auto_clock_row = SettingRow(
            "Автосинхронизация часов",
            "Включает экран часов поверх слота 2 при подключении клавиатуры",
            checked=False,
        )
        self.auto_clock_row.toggled.connect(lambda _v: self._on_pref_changed())
        l1.addWidget(self.auto_clock_row)
        root.addWidget(c1)

        # Card 2: Hardware toggles
        c2 = QFrame()
        c2.setObjectName("card")
        l2 = QVBoxLayout(c2)
        l2.setContentsMargins(18, 12, 18, 12)
        l2.setSpacing(4)

        h2 = QLabel("ПОВЕДЕНИЕ КЛАВИШ")
        h2.setObjectName("sectionTitle")
        l2.addWidget(h2)

        self.win_row = SettingRow("Отключить клавишу Win", "Защита от случайного сворачивания в играх")
        self.alttab_row = SettingRow("Отключить Alt + Tab", "Блокирует переключение окон")
        self.altf4_row = SettingRow("Отключить Alt + F4", "Блокирует закрытие активного окна")
        self.fnsw_row = SettingRow("Fn переключением", "Одно нажатие вместо постоянного удержания")
        for row in (self.win_row, self.alttab_row, self.altf4_row, self.fnsw_row):
            row.toggled.connect(lambda _v: self._on_pref_changed())
            l2.addWidget(row)

        r2 = QHBoxLayout()
        r2.addStretch(1)
        self.apply_hw_btn = QPushButton("Применить настройки")
        self.apply_hw_btn.setObjectName("accent")
        self.apply_hw_btn.setIcon(make_icon("check", "#ffffff", 16))
        self.apply_hw_btn.clicked.connect(lambda: self.apply_settings_requested.emit(dict(self.dev_state.settings)))
        r2.addWidget(self.apply_hw_btn)
        l2.addLayout(r2)
        root.addWidget(c2)

        # Card 3: Profiles & migration
        c3 = QFrame()
        c3.setObjectName("card")
        l3 = QVBoxLayout(c3)
        l3.setContentsMargins(18, 12, 18, 12)
        l3.setSpacing(8)

        h3 = QLabel("ПРОФИЛЬ И ПЕРЕНОС")
        h3.setObjectName("sectionTitle")
        l3.addWidget(h3)

        r3 = QHBoxLayout()
        r3.setSpacing(8)
        self.apply_all_btn = QPushButton("Применить весь профиль")
        self.apply_all_btn.clicked.connect(self.apply_all_requested.emit)
        self.stock_import_btn = QPushButton("Перенести из старой программы")
        self.stock_import_btn.clicked.connect(self._import_from_stock)
        self.export_btn = QPushButton("Экспорт…")
        self.export_btn.clicked.connect(self._export_profile)
        self.import_btn = QPushButton("Импорт…")
        self.import_btn.clicked.connect(self._import_profile)
        r3.addWidget(self.apply_all_btn)
        r3.addWidget(self.stock_import_btn)
        r3.addWidget(self.export_btn)
        r3.addWidget(self.import_btn)
        r3.addStretch(1)
        l3.addLayout(r3)

        self.swap_row = SettingRow(
            "Инвертировать порядок цветов экрана",
            "Включайте только если цвета на встроенном экране отображаются искажённо",
        )
        self.swap_row.toggled.connect(lambda _v: self._on_swap_toggled())
        l3.addWidget(self.swap_row)

        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("muted")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setVisible(False)
        l3.addWidget(self.status_lbl)
        root.addWidget(c3)

        # Collapsible log
        log_bar = QHBoxLayout()
        self.log_toggle = QPushButton("Показать журнал обмена")
        self.log_toggle.setCheckable(True)
        self.log_toggle.toggled.connect(self._toggle_log)
        log_bar.addWidget(self.log_toggle)
        log_bar.addStretch(1)
        root.addLayout(log_bar)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setVisible(False)
        self.log_view.setMinimumHeight(140)
        self.log_view.setMaximumHeight(220)
        root.addWidget(self.log_view)

        root.addStretch(1)
        scroll.setWidget(content)
        outer.addWidget(scroll)

    def _sync_target_visibility(self) -> None:
        has_kd = self.target_id in ("both", "kd87a")
        self.clock_btn.setVisible(has_kd)
        self.auto_clock_row.setVisible(has_kd)
        self.swap_row.setVisible(has_kd)

    def _load_state_to_ui(self) -> None:
        s = self.dev_state.settings
        kd_s = self.app_state.device("kd87a").settings
        self._loading = True
        try:
            self.auto_clock_row.setChecked(bool(kd_s.get("auto_sync_clock", False)))
            self.win_row.setChecked(bool(s.get("disable_win", False)))
            self.alttab_row.setChecked(bool(s.get("disable_alt_tab", False)))
            self.altf4_row.setChecked(bool(s.get("disable_alt_f4", False)))
            self.fnsw_row.setChecked(bool(s.get("fn_switch", False)))
            self.swap_row.setChecked(bool(kd_s.get("tft_byte_swap", False)))
        finally:
            self._loading = False

    def _on_pref_changed(self) -> None:
        if self._loading:
            return
        kd_s = self.app_state.device("kd87a").settings
        kd_s["auto_sync_clock"] = self.auto_clock_row.isChecked()
        targets = ("kd87a", "numpad") if self.target_id == "both" else (self.target_id,)
        for did in targets:
            ds = self.app_state.device(did).settings
            ds["disable_win"] = self.win_row.isChecked()
            ds["disable_alt_tab"] = self.alttab_row.isChecked()
            ds["disable_alt_f4"] = self.altf4_row.isChecked()
            ds["fn_switch"] = self.fnsw_row.isChecked()
        self.state_changed.emit()

    def _on_swap_toggled(self) -> None:
        if self._loading:
            return
        self.app_state.device("kd87a").settings["tft_byte_swap"] = self.swap_row.isChecked()
        self.state_changed.emit()
        self.tft_swap_changed.emit()

    def _toggle_log(self, shown: bool) -> None:
        self.log_view.setVisible(shown)
        self.log_toggle.setText("Скрыть журнал обмена" if shown else "Показать журнал обмена")

    def append_log(self, line: str) -> None:
        self.log_view.appendPlainText(line)

    def set_connection_text(self, text: str) -> None:
        self.conn_info.setText(text)

    def _import_from_stock(self) -> None:
        try:
            summary = import_stock_darkproject_db(self.app_state, overwrite_existing=True)
            self.store.save(self.app_state)
            self.profile_imported.emit()
            self.status_lbl.setText(
                f"Перенесено из старой программы — KD-87A: {summary['kd87a_keys']} кл., "
                f"Numpad: {summary['numpad_keys']} кл."
            )
            self.status_lbl.setVisible(True)
        except Exception as exc:
            self.status_lbl.setText(f"Не удалось перенести данные: {exc}")
            self.status_lbl.setVisible(True)

    def _export_profile(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт профиля", "fgdpcontrol-profile.json", "JSON (*.json)"
        )
        if not path:
            return
        try:
            self.store.export_profile(self.app_state, path)
            self.status_lbl.setText(f"Профиль экспортирован: {path}")
            self.status_lbl.setVisible(True)
        except Exception as exc:
            self.status_lbl.setText(f"Ошибка экспорта: {exc}")
            self.status_lbl.setVisible(True)

    def _import_profile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Импорт профиля", "", "JSON (*.json)"
        )
        if not path:
            return
        try:
            imported = self.store.import_profile(path)
            self.app_state.devices = imported.devices
            self.app_state.migrated_stock_remaps = imported.migrated_stock_remaps
            self.dev_state = self._lead_state()
            self.store.save(self.app_state)
            self._load_state_to_ui()
            self.profile_imported.emit()
            self.status_lbl.setText(f"Профиль импортирован: {path}")
            self.status_lbl.setVisible(True)
        except Exception as exc:
            self.status_lbl.setText(f"Ошибка импорта: {exc}")
            self.status_lbl.setVisible(True)

    def reload_state(self) -> None:
        self._load_state_to_ui()
