"""Lighting effects tab and per-key custom RGB painter tab (multi-device)."""
from __future__ import annotations

from PyQt5.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QLinearGradient, QPainter
from PyQt5.QtWidgets import (
    QColorDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .keyboard_widget import KeyboardWidget
from .layout_kd87a import (
    DEVICE_SPECS,
    DeviceSpec,
    KD87A_SPEC,
    LED_COUNT,
    LIGHTING_MODES,
    LIGHTING_MODES_MAP,
    NUMPAD_SPEC,
)
from .storage import AppState, DeviceState
from .widgets import SegmentedControl, color_swatch_icon, make_icon

QUICK_SWATCHES = (
    "#ff4d6d", "#ff8c24", "#ffd93d", "#34d399",
    "#22d3ee", "#4f8cff", "#a78bfa", "#ff3df0", "#ffffff",
)

WASD_NAMES = {"W", "A", "S", "D"}
ARROW_NAMES = {"↑", "↓", "←", "→"}
NUMPAD_DIGITS = {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "."}
NUMPAD_TOP = {"Del", "Home", "PgUp", "PgDn"}


class _LightPreviewBar(QWidget):
    """Compact glowing strip visualizing current color / rainbow / off mode."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(10)
        self._mode = 0x0B
        self._rgb = QColor(79, 140, 255)
        self._colorful = 1
        self._brightness = 5

    def update_preview(self, mode: int, rgb: list[int], colorful: int, brightness: int) -> None:
        self._mode = mode
        self._rgb = QColor(int(rgb[0]), int(rgb[1]), int(rgb[2]))
        self._colorful = colorful
        self._brightness = max(0, min(5, brightness))
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(0, 0, self.width(), self.height())
        if self._mode == 0x00 or self._brightness == 0:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#1e2432"))
            p.drawRoundedRect(r, 5, 5)
            return

        alpha = int(75 + (self._brightness / 5.0) * 180)
        is_rainbow = self._colorful in (1, 2) or self._mode in (0x06, 0x08)
        if is_rainbow:
            grad = QLinearGradient(r.left(), 0, r.right(), 0)
            cols = ["#ff4d6d", "#ff9e2c", "#ffe14d", "#34d399", "#22d3ee", "#4f8cff", "#a78bfa"]
            if self._colorful == 2:
                cols = list(reversed(cols))
            for i, hc in enumerate(cols):
                c = QColor(hc)
                c.setAlpha(alpha)
                grad.setColorAt(i / (len(cols) - 1), c)
            p.setBrush(QBrush(grad))
        else:
            c = QColor(self._rgb)
            c.setAlpha(alpha)
            p.setBrush(c)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(r, 5, 5)


def _swatch_button(hex_col: str) -> QPushButton:
    sw = QPushButton()
    sw.setFixedSize(28, 28)
    sw.setCursor(Qt.PointingHandCursor)
    sw.setToolTip(hex_col.upper())
    sw.setStyleSheet(
        f"QPushButton {{ background-color: {hex_col}; border: 2px solid rgba(255,255,255,45); "
        f"border-radius: 14px; min-height: 0px; padding: 0; }}"
        f"QPushButton:hover {{ border: 2px solid #ffffff; }}"
    )
    return sw


def _target_label(target_id: str) -> str:
    if target_id == "both":
        return "KD-87A + Numpad"
    return DEVICE_SPECS[target_id].name


def _target_specs(target_id: str) -> tuple[DeviceSpec, ...]:
    if target_id == "both":
        return (KD87A_SPEC, NUMPAD_SPEC)
    return (DEVICE_SPECS[target_id],)


class LightingTab(QWidget):
    apply_requested = pyqtSignal(dict)
    apply_all_devices_requested = pyqtSignal(dict)
    state_changed = pyqtSignal()

    def __init__(self, target_id: str, app_state: AppState, parent=None):
        super().__init__(parent)
        self.target_id = target_id
        self.app_state = app_state
        self.dev_state = self._lead_state()
        self._loading = False
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(180)
        self._debounce.timeout.connect(self._emit_apply)

        self._build_ui()
        self._sync_target_ui()
        self._load_state_to_ui()

    def _lead_state(self) -> DeviceState:
        return self.app_state.device("numpad" if self.target_id == "numpad" else "kd87a")

    def set_target(self, target_id: str, app_state: AppState) -> None:
        self._debounce.stop()
        self.target_id = target_id
        self.app_state = app_state
        self.dev_state = self._lead_state()
        self._sync_target_ui()
        self._load_state_to_ui()

    def _sync_target_ui(self) -> None:
        self.page_title.setText(f"Подсветка · {_target_label(self.target_id)}")
        self.apply_both_btn.setVisible(self.target_id != "both")

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # Header
        hdr = QHBoxLayout()
        self.page_title = QLabel(f"Подсветка · {_target_label(self.target_id)}")
        self.page_title.setObjectName("pageTitle")
        hdr.addWidget(self.page_title)
        hdr.addStretch(1)
        self.apply_both_btn = QPushButton("Применить на оба")
        self.apply_both_btn.setToolTip("Отправить выбранный эффект сразу на клавиатуру и нампад")
        self.apply_both_btn.clicked.connect(lambda: self.apply_all_devices_requested.emit(dict(self.dev_state.lighting)))
        hdr.addWidget(self.apply_both_btn)
        root.addLayout(hdr)

        body = QHBoxLayout()
        body.setSpacing(18)

        # Left: effects list
        left = QVBoxLayout()
        left.setSpacing(8)
        lbl = QLabel("ЭФФЕКТЫ")
        lbl.setObjectName("sectionTitle")
        left.addWidget(lbl)

        self.mode_list = QListWidget()
        self.mode_list.setMinimumWidth(240)
        self.mode_list.setMaximumWidth(290)
        for mode_id, name, _c, _s, _d in LIGHTING_MODES:
            item = QListWidgetItem(name)
            item.setData(Qt.UserRole, mode_id)
            self.mode_list.addItem(item)
        self.mode_list.currentItemChanged.connect(self._on_mode_changed)
        left.addWidget(self.mode_list, 1)
        body.addLayout(left, 1)

        # Right: parameters card
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(18)

        top_info = QVBoxLayout()
        top_info.setSpacing(8)
        self.effect_title = QLabel("Параметры")
        self.effect_title.setObjectName("title")
        top_info.addWidget(self.effect_title)
        self.preview_bar = _LightPreviewBar()
        top_info.addWidget(self.preview_bar)
        lay.addLayout(top_info)

        # Color mode
        self.color_box = QWidget()
        self.color_box.setObjectName("transparent")
        cb_lay = QVBoxLayout(self.color_box)
        cb_lay.setContentsMargins(0, 0, 0, 0)
        cb_lay.setSpacing(12)

        cl = QLabel("ЦВЕТ")
        cl.setObjectName("sectionTitle")
        cb_lay.addWidget(cl)

        self.color_seg = SegmentedControl()
        self.color_seg.add_option("Свой цвет", 0)
        self.color_seg.add_option("Радуга", 1)
        self.color_seg.add_option("Обратная радуга", 2)
        self.color_seg.changed.connect(lambda _v: self._on_param_changed())
        cb_lay.addWidget(self.color_seg)

        pick_row = QHBoxLayout()
        pick_row.setSpacing(8)
        self.color_btn = QPushButton("Выбрать")
        self.color_btn.setMinimumHeight(32)
        self.color_btn.clicked.connect(self._pick_color)
        pick_row.addWidget(self.color_btn)
        pick_row.addSpacing(4)
        for hex_col in QUICK_SWATCHES:
            sw = _swatch_button(hex_col)
            sw.clicked.connect(lambda _=False, hc=hex_col: self._set_color(QColor(hc)))
            pick_row.addWidget(sw)
        pick_row.addStretch(1)
        cb_lay.addLayout(pick_row)
        lay.addWidget(self.color_box)

        # Brightness
        br_col = QVBoxLayout()
        br_col.setSpacing(6)
        br_hdr = QHBoxLayout()
        br_lbl = QLabel("ЯРКОСТЬ")
        br_lbl.setObjectName("sectionTitle")
        self.br_val = QLabel("5 / 5")
        self.br_val.setStyleSheet("font-weight: 600; color: #dbe4f5;")
        br_hdr.addWidget(br_lbl)
        br_hdr.addStretch(1)
        br_hdr.addWidget(self.br_val)
        br_col.addLayout(br_hdr)
        self.br_slider = QSlider(Qt.Horizontal)
        self.br_slider.setRange(0, 5)
        self.br_slider.valueChanged.connect(lambda v: (self.br_val.setText(f"{v} / 5"), self._on_param_changed()))
        br_col.addWidget(self.br_slider)
        lay.addLayout(br_col)

        # Speed
        self.speed_box = QWidget()
        self.speed_box.setObjectName("transparent")
        sp_col = QVBoxLayout(self.speed_box)
        sp_col.setContentsMargins(0, 0, 0, 0)
        sp_col.setSpacing(6)
        sp_hdr = QHBoxLayout()
        sp_lbl = QLabel("СКОРОСТЬ")
        sp_lbl.setObjectName("sectionTitle")
        self.sp_val = QLabel("3 / 5")
        self.sp_val.setStyleSheet("font-weight: 600; color: #dbe4f5;")
        sp_hdr.addWidget(sp_lbl)
        sp_hdr.addStretch(1)
        sp_hdr.addWidget(self.sp_val)
        sp_col.addLayout(sp_hdr)
        self.sp_slider = QSlider(Qt.Horizontal)
        self.sp_slider.setRange(0, 5)
        self.sp_slider.valueChanged.connect(lambda v: (self.sp_val.setText(f"{v} / 5"), self._on_param_changed()))
        sp_col.addWidget(self.sp_slider)
        lay.addWidget(self.speed_box)

        # Direction
        self.dir_box = QWidget()
        self.dir_box.setObjectName("transparent")
        dir_col = QVBoxLayout(self.dir_box)
        dir_col.setContentsMargins(0, 0, 0, 0)
        dir_col.setSpacing(8)
        dl = QLabel("НАПРАВЛЕНИЕ")
        dl.setObjectName("sectionTitle")
        dir_col.addWidget(dl)
        self.dir_seg = SegmentedControl()
        for idx, sym in enumerate(("← Влево", "↓ Вниз", "↑ Вверх", "→ Вправо")):
            self.dir_seg.add_option(sym, idx)
        self.dir_seg.changed.connect(lambda _v: self._on_param_changed())
        dir_col.addWidget(self.dir_seg)
        lay.addWidget(self.dir_box)

        lay.addStretch(1)

        act_row = QHBoxLayout()
        self.status_lbl = QLabel("Изменения сохраняются и применяются автоматически.")
        self.status_lbl.setObjectName("muted")
        self.apply_btn = QPushButton("Применить")
        self.apply_btn.setObjectName("accent")
        self.apply_btn.setIcon(make_icon("check", "#ffffff", 16))
        self.apply_btn.setMinimumHeight(38)
        self.apply_btn.clicked.connect(self._emit_apply)
        act_row.addWidget(self.status_lbl, 1)
        act_row.addWidget(self.apply_btn)
        lay.addLayout(act_row)

        body.addWidget(card, 2)
        root.addLayout(body, 1)

    def _load_state_to_ui(self) -> None:
        cfg = self.dev_state.lighting
        self._loading = True
        try:
            mode = int(cfg.get("mode", 0x0B))
            for i in range(self.mode_list.count()):
                if self.mode_list.item(i).data(Qt.UserRole) == mode:
                    self.mode_list.setCurrentRow(i)
                    break
            col_mode = int(cfg.get("colorful", 1))
            self.color_seg.set_current_data(col_mode)
            br = int(cfg.get("brightness", 5))
            sp = int(cfg.get("speed", 3))
            self.br_slider.setValue(br)
            self.br_val.setText(f"{br} / 5")
            self.sp_slider.setValue(sp)
            self.sp_val.setText(f"{sp} / 5")
            d = max(0, min(3, int(cfg.get("direction", 0))))
            self.dir_seg.set_current_data(d)
            self._update_color_btn()
            self._update_visibility()
            self._update_preview_bar()
        finally:
            self._loading = False

    def _update_color_btn(self) -> None:
        r, g, b = self.dev_state.lighting.get("rgb", [79, 140, 255])
        self.color_btn.setIcon(color_swatch_icon(r, g, b))
        self.color_btn.setText(f"#{r:02X}{g:02X}{b:02X}")

    def _update_preview_bar(self) -> None:
        cfg = self.dev_state.lighting
        rgb = cfg.get("rgb", [79, 140, 255])
        self.preview_bar.update_preview(
            int(cfg.get("mode", 0x0B)),
            rgb,
            int(cfg.get("colorful", 1)),
            int(cfg.get("brightness", 5)),
        )

    def _update_visibility(self) -> None:
        item = self.mode_list.currentItem()
        if not item:
            return
        mode_id = int(item.data(Qt.UserRole))
        name, sup_col, sup_spd, sup_dir = LIGHTING_MODES_MAP.get(mode_id, ("Эффект", True, True, True))
        self.effect_title.setText(name)
        self.color_box.setVisible(sup_col)
        self.speed_box.setVisible(sup_spd)
        self.dir_box.setVisible(sup_dir)

    def _on_mode_changed(self) -> None:
        self._update_visibility()
        self._on_param_changed()

    def _pick_color(self) -> None:
        r, g, b = self.dev_state.lighting.get("rgb", [79, 140, 255])
        col = QColorDialog.getColor(QColor(r, g, b), self, "Цвет подсветки")
        if col.isValid():
            self._set_color(col)

    def _set_color(self, col: QColor) -> None:
        self.dev_state.lighting["rgb"] = [col.red(), col.green(), col.blue()]
        self.color_seg.set_current_data(0)
        self._update_color_btn()
        self._on_param_changed()

    def _on_param_changed(self) -> None:
        if self._loading:
            return
        item = self.mode_list.currentItem()
        if not item:
            return
        self.dev_state.lighting["mode"] = int(item.data(Qt.UserRole))
        self.dev_state.lighting["colorful"] = int(self.color_seg.current_data() or 0)
        self.dev_state.lighting["brightness"] = int(self.br_slider.value())
        self.dev_state.lighting["speed"] = int(self.sp_slider.value())
        self.dev_state.lighting["direction"] = int(self.dir_seg.current_data() or 0)
        if self.target_id == "both":
            synced = dict(self.dev_state.lighting)
            synced["rgb"] = list(self.dev_state.lighting.get("rgb", [79, 140, 255]))
            self.app_state.device("kd87a").lighting = dict(synced)
            self.app_state.device("numpad").lighting = dict(synced)
        self._update_preview_bar()
        self.state_changed.emit()
        self._debounce.start()

    def _emit_apply(self) -> None:
        self._debounce.stop()
        self.apply_requested.emit(dict(self.dev_state.lighting))

    def reload_state(self) -> None:
        self._load_state_to_ui()


class CustomRgbTab(QWidget):
    apply_requested = pyqtSignal(dict)  # {dev_id: custom_rgb_map}
    read_requested = pyqtSignal()
    state_changed = pyqtSignal()

    def __init__(self, target_id: str, app_state: AppState, parent=None):
        super().__init__(parent)
        self.target_id = target_id
        self.app_state = app_state
        self._brush = QColor(79, 140, 255)
        self._build_ui()
        self._sync_target_ui()
        self._refresh_board()

    def _active_specs(self) -> tuple[DeviceSpec, ...]:
        return _target_specs(self.target_id)

    def set_target(self, target_id: str, app_state: AppState) -> None:
        self.target_id = target_id
        self.app_state = app_state
        self._sync_target_ui()
        self._refresh_board()

    def _sync_target_ui(self) -> None:
        self.page_title.setText(f"По клавишам · {_target_label(self.target_id)}")
        self.board.set_specs(self._active_specs())
        if self.target_id == "numpad":
            self.grp_btn_1.setText("Цифры")
            self.grp_btn_2.setText("Верхний ряд")
            self.grp_btn_3.setVisible(False)
        elif self.target_id == "both":
            self.grp_btn_1.setText("WASD")
            self.grp_btn_2.setText("Стрелки")
            self.grp_btn_3.setText("Numpad")
            self.grp_btn_3.setVisible(True)
        else:
            self.grp_btn_1.setText("WASD")
            self.grp_btn_2.setText("Стрелки")
            self.grp_btn_3.setVisible(False)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # Header with primary actions
        hdr = QHBoxLayout()
        self.page_title = QLabel(f"По клавишам · {_target_label(self.target_id)}")
        self.page_title.setObjectName("pageTitle")
        hdr.addWidget(self.page_title)
        hdr.addStretch(1)
        self.read_btn = QPushButton("Считать с устройства")
        self.read_btn.setIcon(make_icon("download", "#dce3f0", 16))
        self.read_btn.clicked.connect(self.read_requested.emit)
        self.apply_btn = QPushButton("Применить")
        self.apply_btn.setObjectName("accent")
        self.apply_btn.setIcon(make_icon("check", "#ffffff", 16))
        self.apply_btn.clicked.connect(self._emit_apply)
        hdr.addWidget(self.read_btn)
        hdr.addWidget(self.apply_btn)
        root.addLayout(hdr)

        # Palette toolbar card (2 spacious rows to avoid clipping at 200% DPI)
        pal_card = QFrame()
        pal_card.setObjectName("card")
        pal_lay = QVBoxLayout(pal_card)
        pal_lay.setContentsMargins(16, 10, 16, 10)
        pal_lay.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        self.color_btn = QPushButton("Кисть")
        self.color_btn.setMinimumWidth(112)
        self.color_btn.setMinimumHeight(32)
        self.color_btn.clicked.connect(self._pick_brush)
        row1.addWidget(self.color_btn)

        row1.addSpacing(4)
        for hc in QUICK_SWATCHES:
            sw = _swatch_button(hc)
            sw.clicked.connect(lambda _=False, c=hc: self._set_brush(QColor(c)))
            row1.addWidget(sw)

        row1.addStretch(1)
        self.eraser_btn = QPushButton("Ластик")
        self.eraser_btn.setIcon(make_icon("eraser", "#dce3f0", 15))
        self.eraser_btn.setMinimumHeight(32)
        self.eraser_btn.clicked.connect(lambda: self._set_brush(QColor(0, 0, 0)))
        row1.addWidget(self.eraser_btn)
        pal_lay.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        grp_lbl = QLabel("БЫСТРЫЙ ВЫБОР")
        grp_lbl.setObjectName("sectionTitle")
        row2.addWidget(grp_lbl)
        row2.addSpacing(4)
        self.grp_btn_1 = QPushButton("WASD")
        self.grp_btn_1.clicked.connect(self._on_group_1)
        self.grp_btn_2 = QPushButton("Стрелки")
        self.grp_btn_2.clicked.connect(self._on_group_2)
        self.grp_btn_3 = QPushButton("Numpad")
        self.grp_btn_3.clicked.connect(self._fill_numpad)
        fill_btn = QPushButton("Залить все")
        fill_btn.clicked.connect(self._fill_all)
        clear_btn = QPushButton("Очистить")
        clear_btn.clicked.connect(self._clear_all)
        row2.addWidget(self.grp_btn_1)
        row2.addWidget(self.grp_btn_2)
        row2.addWidget(self.grp_btn_3)
        row2.addStretch(1)
        row2.addWidget(fill_btn)
        row2.addWidget(clear_btn)
        pal_lay.addLayout(row2)
        root.addWidget(pal_card)

        self.board = KeyboardWidget(self._active_specs(), paint_mode=True)
        self.board.key_painted.connect(self._paint_key)
        self.board.paint_finished.connect(self.state_changed.emit)
        root.addWidget(self.board, 1)

        self.status_lbl = QLabel("Кликайте или проводите мышью по клавишам, чтобы раскрасить их.")
        self.status_lbl.setObjectName("muted")
        root.addWidget(self.status_lbl)

        self._update_brush_btn()

    def _emit_apply(self) -> None:
        payload = {
            spec.id: dict(self.app_state.device(spec.id).custom_rgb)
            for spec in self._active_specs()
        }
        self.apply_requested.emit(payload)

    def _on_group_1(self) -> None:
        if self.target_id == "numpad":
            self._paint_group("numpad", NUMPAD_DIGITS)
        else:
            self._paint_group("kd87a", WASD_NAMES)

    def _on_group_2(self) -> None:
        if self.target_id == "numpad":
            self._paint_group("numpad", NUMPAD_TOP)
        else:
            self._paint_group("kd87a", ARROW_NAMES)

    def _fill_numpad(self) -> None:
        rgb = [self._brush.red(), self._brush.green(), self._brush.blue()]
        ds = self.app_state.device("numpad")
        for k in NUMPAD_SPEC.keys:
            ds.custom_rgb[k.light_index] = list(rgb)
        self._refresh_board()
        self.state_changed.emit()

    def _update_brush_btn(self) -> None:
        r, g, b = self._brush.red(), self._brush.green(), self._brush.blue()
        self.color_btn.setIcon(color_swatch_icon(r, g, b))
        self.color_btn.setText("Выкл." if (r, g, b) == (0, 0, 0) else f"#{r:02X}{g:02X}{b:02X}")

    def _set_brush(self, col: QColor) -> None:
        self._brush = QColor(col)
        self._update_brush_btn()

    def _pick_brush(self) -> None:
        col = QColorDialog.getColor(self._brush, self, "Цвет кисти")
        if col.isValid():
            self._set_brush(col)

    def _paint_key(self, dev_id: str, light_index: int) -> None:
        self.app_state.device(dev_id).custom_rgb[light_index] = [
            self._brush.red(), self._brush.green(), self._brush.blue()
        ]
        self.board.set_key_color(dev_id, light_index, self._brush)

    def _fill_all(self) -> None:
        rgb = [self._brush.red(), self._brush.green(), self._brush.blue()]
        for spec in self._active_specs():
            ds = self.app_state.device(spec.id)
            for k in spec.keys:
                ds.custom_rgb[k.light_index] = list(rgb)
        self._refresh_board()
        self.state_changed.emit()

    def _clear_all(self) -> None:
        for spec in self._active_specs():
            ds = self.app_state.device(spec.id)
            for i in range(LED_COUNT):
                ds.custom_rgb[i] = [0, 0, 0]
        self._refresh_board()
        self.state_changed.emit()

    def _paint_group(self, dev_id: str, names: set[str]) -> None:
        rgb = [self._brush.red(), self._brush.green(), self._brush.blue()]
        spec = DEVICE_SPECS[dev_id]
        ds = self.app_state.device(dev_id)
        for k in spec.keys:
            if k.name in names:
                ds.custom_rgb[k.light_index] = list(rgb)
        self._refresh_board()
        self.state_changed.emit()

    def _refresh_board(self) -> None:
        merged: dict[tuple[str, int], list[int]] = {}
        for spec in self._active_specs():
            for idx, col in self.app_state.device(spec.id).custom_rgb.items():
                merged[(spec.id, int(idx))] = col
        self.board.set_colors(merged)

    def apply_loaded_rgb(self, loaded_by_dev: dict[str, dict[int, list[int]]]) -> None:
        names = []
        for dev_id, rgb_map in loaded_by_dev.items():
            self.app_state.device(dev_id).custom_rgb = {
                int(k): [int(x) for x in v] for k, v in rgb_map.items()
            }
            names.append(DEVICE_SPECS[dev_id].name)
        self._refresh_board()
        self.state_changed.emit()
        self.status_lbl.setText(f"Подсветка считана: {', '.join(names)}.")

    def reload_state(self) -> None:
        self._refresh_board()
