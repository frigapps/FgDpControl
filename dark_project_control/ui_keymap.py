"""Key remapping tab (Base layer + Fn layer) supporting single or both devices."""
from __future__ import annotations

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .keyboard_widget import KeyboardWidget
from .layout_kd87a import (
    DEVICE_SPECS,
    DeviceSpec,
    HID_KEYCODES,
    KD87A_SPEC,
    MODIFIER_CODE_TO_BIT,
    MOUSE_ACTIONS,
    MULTIMEDIA_CODES,
    NUMPAD_SPEC,
    format_action_full,
    format_action_short,
)
from .storage import AppState
from .widgets import SegmentedControl, make_icon


def _target_label(target_id: str) -> str:
    if target_id == "both":
        return "Оба"
    return DEVICE_SPECS[target_id].name


def _target_specs(target_id: str) -> tuple[DeviceSpec, ...]:
    if target_id == "both":
        return (KD87A_SPEC, NUMPAD_SPEC)
    return (DEVICE_SPECS[target_id],)


class KeymapTab(QWidget):
    apply_layer_requested = pyqtSignal(int, dict)  # (layer, {dev_id: actions_dict})
    state_changed = pyqtSignal()

    def __init__(self, target_id: str, app_state: AppState, parent=None):
        super().__init__(parent)
        self.target_id = target_id
        self.app_state = app_state
        self._layer = 0
        self._selected_key: tuple[str, int] | None = None
        self._updating = False

        self._build_ui()
        self._refresh_badges()

    def _active_specs(self) -> tuple[DeviceSpec, ...]:
        return _target_specs(self.target_id)

    def _map_for(self, dev_id: str) -> dict[int, list[int]]:
        ds = self.app_state.device(dev_id)
        return ds.keymap_base if self._layer == 0 else ds.keymap_fn

    def set_target(self, target_id: str, app_state: AppState) -> None:
        self.target_id = target_id
        self.app_state = app_state
        self._selected_key = None
        self.page_title.setText(f"Клавиши · {_target_label(target_id)}")
        self.board.set_specs(self._active_specs())
        self.sel_label.setText("Выберите клавишу на схеме")
        self.sel_arrow.setText("")
        self._set_editor_enabled(False)
        self._refresh_badges()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # Header
        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        self.page_title = QLabel(f"Клавиши · {_target_label(self.target_id)}")
        self.page_title.setObjectName("pageTitle")
        hdr.addWidget(self.page_title)

        self.count_pill = QLabel("")
        self.count_pill.setObjectName("hintPill")
        hdr.addWidget(self.count_pill)
        hdr.addStretch(1)

        self.layer_seg = SegmentedControl()
        self.layer_seg.setFixedWidth(196)
        self.layer_seg.add_option("Основной", 0)
        self.layer_seg.add_option("Fn-слой", 1)
        self.layer_seg.changed.connect(lambda v: self._set_layer(int(v)))
        hdr.addWidget(self.layer_seg)

        self.reset_layer_btn = QPushButton("Сбросить слой")
        self.reset_layer_btn.setIcon(make_icon("reset", "#dce3f0", 15))
        self.reset_layer_btn.clicked.connect(self._reset_layer)
        self.apply_btn = QPushButton("Применить слой")
        self.apply_btn.setObjectName("accent")
        self.apply_btn.setIcon(make_icon("check", "#ffffff", 16))
        self.apply_btn.clicked.connect(self._emit_apply)
        hdr.addWidget(self.reset_layer_btn)
        hdr.addWidget(self.apply_btn)
        root.addLayout(hdr)

        self.board = KeyboardWidget(self._active_specs(), paint_mode=False)
        self.board.key_clicked.connect(self._on_key_selected)
        root.addWidget(self.board, 1)

        # Bottom editor card
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(12)

        row1 = QHBoxLayout()
        row1.setSpacing(10)
        self.sel_label = QLabel("Выберите клавишу на схеме")
        self.sel_label.setStyleSheet("font-size: 14px; font-weight: 700; color: #f3f6fc;")
        row1.addWidget(self.sel_label)
        self.sel_arrow = QLabel("")
        self.sel_arrow.setStyleSheet("font-size: 13px; color: #7eb0ff; font-weight: 600;")
        row1.addWidget(self.sel_arrow)
        row1.addStretch(1)

        row1.addWidget(QLabel("Действие:"))
        self.type_combo = QComboBox()
        self.type_combo.setMinimumWidth(190)
        self.type_combo.setMinimumHeight(32)
        self.type_combo.addItem("По умолчанию", "default")
        self.type_combo.addItem("Клавиша / сочетание", "key")
        self.type_combo.addItem("Мультимедиа", "media")
        self.type_combo.addItem("Мышь", "mouse")
        self.type_combo.addItem("Отключить", "disable")
        self.type_combo.currentIndexChanged.connect(self._on_editor_type_changed)
        row1.addWidget(self.type_combo)

        self.reset_key_btn = QPushButton("Сбросить")
        self.reset_key_btn.setMinimumHeight(32)
        self.reset_key_btn.clicked.connect(self._reset_selected_key)
        row1.addWidget(self.reset_key_btn)
        lay.addLayout(row1)

        self.editor_row = QHBoxLayout()
        self.editor_row.setSpacing(8)

        self.key_panel = QWidget()
        self.key_panel.setObjectName("transparent")
        kp = QHBoxLayout(self.key_panel)
        kp.setContentsMargins(0, 0, 0, 0)
        kp.setSpacing(6)
        self.mod_ctrl = self._make_mod_pill("Ctrl")
        self.mod_shift = self._make_mod_pill("Shift")
        self.mod_alt = self._make_mod_pill("Alt")
        self.mod_win = self._make_mod_pill("Win")
        for b in (self.mod_ctrl, self.mod_shift, self.mod_alt, self.mod_win):
            kp.addWidget(b)
        kp.addSpacing(8)
        self.key_combo = QComboBox()
        self.key_combo.setMinimumWidth(200)
        self.key_combo.setMinimumHeight(32)
        for label, code in HID_KEYCODES:
            self.key_combo.addItem(label, code)
        self.key_combo.currentIndexChanged.connect(self._commit_editor)
        kp.addWidget(self.key_combo)
        self.editor_row.addWidget(self.key_panel)

        self.media_combo = QComboBox()
        self.media_combo.setMinimumWidth(220)
        self.media_combo.setMinimumHeight(32)
        for label, code in MULTIMEDIA_CODES:
            self.media_combo.addItem(label, code)
        self.media_combo.currentIndexChanged.connect(self._commit_editor)
        self.editor_row.addWidget(self.media_combo)

        self.mouse_combo = QComboBox()
        self.mouse_combo.setMinimumWidth(220)
        self.mouse_combo.setMinimumHeight(32)
        for label, p1, p2 in MOUSE_ACTIONS:
            self.mouse_combo.addItem(label, (p1, p2))
        self.mouse_combo.currentIndexChanged.connect(self._commit_editor)
        self.editor_row.addWidget(self.mouse_combo)

        self.editor_row.addStretch(1)
        lay.addLayout(self.editor_row)

        self.status_lbl = QLabel("Нажмите на клавишу, задайте действие и нажмите «Применить слой».")
        self.status_lbl.setObjectName("muted")
        lay.addWidget(self.status_lbl)

        root.addWidget(card)
        self._set_editor_enabled(False)
        self._sync_editor_panels()

    def _emit_apply(self) -> None:
        payload = {spec.id: dict(self._map_for(spec.id)) for spec in self._active_specs()}
        self.apply_layer_requested.emit(self._layer, payload)

    def _make_mod_pill(self, text: str) -> QPushButton:
        b = QPushButton(text)
        b.setObjectName("pillToggle")
        b.setCheckable(True)
        b.setCursor(Qt.PointingHandCursor)
        b.setMinimumHeight(30)
        b.toggled.connect(self._commit_editor)
        return b

    def _set_editor_enabled(self, enabled: bool) -> None:
        self.type_combo.setEnabled(enabled)
        self.reset_key_btn.setEnabled(enabled)
        self.key_panel.setEnabled(enabled)
        self.media_combo.setEnabled(enabled)
        self.mouse_combo.setEnabled(enabled)

    def _sync_editor_panels(self) -> None:
        kind = self.type_combo.currentData()
        self.key_panel.setVisible(kind == "key")
        self.media_combo.setVisible(kind == "media")
        self.mouse_combo.setVisible(kind == "mouse")

    def _set_layer(self, layer: int) -> None:
        self._layer = layer
        self._refresh_badges()
        if self._selected_key is not None:
            self._load_key_into_editor(*self._selected_key)

    def _on_key_selected(self, dev_id: str, light_index: int) -> None:
        self._selected_key = (dev_id, light_index)
        self._load_key_into_editor(dev_id, light_index)

    def _load_key_into_editor(self, dev_id: str, light_index: int) -> None:
        spec = DEVICE_SPECS[dev_id]
        k = spec.keys_by_light_index().get(light_index)
        kname = k.name if k else str(light_index)
        if self.target_id == "both":
            self.sel_label.setText(f"Клавиша: {kname} ({spec.name})")
        else:
            self.sel_label.setText(f"Клавиша: {kname}")
        self._set_editor_enabled(True)
        act = self._map_for(dev_id).get(light_index, [0, 0, 0, 0])
        page, p1, p2, _p3 = (act + [0, 0, 0, 0])[:4]
        self.sel_arrow.setText(f"→  {format_action_full(act)}" if page != 0 else "")

        self._updating = True
        try:
            if page == 0x05 and p1 == 0x03:
                self.type_combo.setCurrentIndex(self.type_combo.findData("disable"))
            elif page == 0x02:
                self.type_combo.setCurrentIndex(self.type_combo.findData("key"))
                self.mod_ctrl.setChecked(bool(p1 & 0x11))
                self.mod_shift.setChecked(bool(p1 & 0x22))
                self.mod_alt.setChecked(bool(p1 & 0x44))
                self.mod_win.setChecked(bool(p1 & 0x88))
                idx = self.key_combo.findData(p2)
                if idx >= 0:
                    self.key_combo.setCurrentIndex(idx)
                elif p1 in MODIFIER_CODE_TO_BIT.values():
                    for code, bit in MODIFIER_CODE_TO_BIT.items():
                        if bit == p1:
                            i2 = self.key_combo.findData(code)
                            if i2 >= 0:
                                self.key_combo.setCurrentIndex(i2)
                            break
            elif page == 0x03:
                self.type_combo.setCurrentIndex(self.type_combo.findData("media"))
                idx = self.media_combo.findData(p1)
                if idx >= 0:
                    self.media_combo.setCurrentIndex(idx)
            elif page == 0x01:
                self.type_combo.setCurrentIndex(self.type_combo.findData("mouse"))
                idx = self.mouse_combo.findData((p1, p2))
                if idx >= 0:
                    self.mouse_combo.setCurrentIndex(idx)
            else:
                self.type_combo.setCurrentIndex(self.type_combo.findData("default"))
            self._sync_editor_panels()
        finally:
            self._updating = False

    def _on_editor_type_changed(self) -> None:
        self._sync_editor_panels()
        self._commit_editor()

    def _commit_editor(self) -> None:
        if self._updating or self._selected_key is None:
            return
        dev_id, light_index = self._selected_key
        kind = self.type_combo.currentData()
        mapping = self._map_for(dev_id)
        if kind == "default":
            mapping.pop(light_index, None)
        elif kind == "disable":
            mapping[light_index] = [0x05, 0x03, 0x00, 0x00]
        elif kind == "key":
            mods = 0
            if self.mod_ctrl.isChecked():
                mods |= 0x01
            if self.mod_shift.isChecked():
                mods |= 0x02
            if self.mod_alt.isChecked():
                mods |= 0x04
            if self.mod_win.isChecked():
                mods |= 0x08
            code = int(self.key_combo.currentData())
            if code in MODIFIER_CODE_TO_BIT and mods == 0:
                mapping[light_index] = [0x02, MODIFIER_CODE_TO_BIT[code], 0x00, 0x00]
            else:
                mapping[light_index] = [0x02, mods, code, 0x00]
        elif kind == "media":
            code = int(self.media_combo.currentData())
            mapping[light_index] = [0x03, code, 0x00, 0x00]
        elif kind == "mouse":
            p1, p2 = self.mouse_combo.currentData()
            mapping[light_index] = [0x01, int(p1), int(p2), 0x00]

        act = mapping.get(light_index, [0, 0, 0, 0])
        self.sel_arrow.setText(f"→  {format_action_full(act)}" if act[0] != 0 else "")
        self._refresh_badges()
        self.state_changed.emit()

    def _reset_selected_key(self) -> None:
        if self._selected_key is None:
            return
        dev_id, light_index = self._selected_key
        self._map_for(dev_id).pop(light_index, None)
        self._load_key_into_editor(dev_id, light_index)
        self._refresh_badges()
        self.state_changed.emit()

    def _reset_layer(self) -> None:
        for spec in self._active_specs():
            self._map_for(spec.id).clear()
        self._refresh_badges()
        if self._selected_key is not None:
            self._load_key_into_editor(*self._selected_key)
        self.state_changed.emit()

    def _refresh_badges(self) -> None:
        badges: dict[tuple[str, int], str] = {}
        tips: dict[tuple[str, int], str] = {}
        for spec in self._active_specs():
            for idx, act in self._map_for(spec.id).items():
                short = format_action_short(act)
                if short:
                    badges[(spec.id, int(idx))] = short
                    tips[(spec.id, int(idx))] = format_action_full(act)
        self.board.set_badges(badges, tips)
        count = len(badges)
        if count:
            self.count_pill.setText(f"Переназначено: {count}")
            self.count_pill.setVisible(True)
        else:
            self.count_pill.setVisible(False)

    def reload_state(self) -> None:
        self._refresh_badges()
        if self._selected_key is not None:
            self._load_key_into_editor(*self._selected_key)
