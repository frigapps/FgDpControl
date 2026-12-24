"""Screen & GIF uploader tab with live RGB565 preview, modern controls, and preset library."""
from __future__ import annotations

from pathlib import Path

from PIL import Image
from PyQt5.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (
    QColorDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .layout_kd87a import TFT_HEIGHT, TFT_MAX_FRAMES, TFT_WIDTH
from .protocol import (
    ProcessedFrame,
    encode_tft_payload,
    load_media_frames,
    process_frames,
)
from .storage import AppState, StateStore
from .widgets import SegmentedControl, SettingRow, color_swatch_icon, make_icon


def _pil_to_qpixmap(im: Image.Image) -> QPixmap:
    rgb = im.convert("RGB")
    data = rgb.tobytes("raw", "RGB")
    qimg = QImage(data, rgb.width, rgb.height, rgb.width * 3, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


def _make_slot_icon(path: Path) -> QIcon:
    scale = 2
    w, h = 28 * scale, 16 * scale
    pix = QPixmap(w, h)
    pix.fill(Qt.transparent)
    with Image.open(path) as im:
        im.seek(0)
        thumb = im.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
        src = _pil_to_qpixmap(thumb)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.drawPixmap(0, 0, src)
    p.setPen(QPen(QColor(255, 255, 255, 70), scale))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(0, 0, w - 1, h - 1, 2 * scale, 2 * scale)
    p.end()
    pix.setDevicePixelRatio(scale)
    return QIcon(pix)


class TftPreviewWidget(QLabel):
    """Interactive 240x135 (2x) preview supporting drag-to-pan, wheel-to-zoom, and file drop."""

    file_dropped = pyqtSignal(str)
    pan_changed = pyqtSignal(float, float)
    zoom_delta = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(TFT_WIDTH * 2, TFT_HEIGHT * 2)
        self.setAlignment(Qt.AlignCenter)
        self.setAcceptDrops(True)
        self._dragging = False
        self._last_pos = None
        self.set_has_media(False)

    def set_has_media(self, has_media: bool) -> None:
        if has_media:
            self.setStyleSheet(
                "background-color: #07090d; border: 1px solid #2e374d; border-radius: 8px;"
            )
            self.setCursor(Qt.OpenHandCursor)
        else:
            self.setStyleSheet(
                "background-color: #0f1219; border: 2px dashed #2e374d; border-radius: 8px; "
                "color: #7c889f; font-size: 13px;"
            )
            self.setCursor(Qt.ArrowCursor)
            self.setText("Перетащите сюда GIF или картинку\nили нажмите «Выбрать файл»")

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        for url in event.mimeData().urls():
            local = url.toLocalFile()
            if local and Path(local).suffix.lower() in {".gif", ".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
                self.file_dropped.emit(local)
                break

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._last_pos = event.pos()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:
        if self._dragging and self._last_pos is not None:
            dx = event.pos().x() - self._last_pos.x()
            dy = event.pos().y() - self._last_pos.y()
            self._last_pos = event.pos()
            self.pan_changed.emit(dx / (self.width() / 2.0), dy / (self.height() / 2.0))

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self._last_pos = None
            self.setCursor(Qt.OpenHandCursor)

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y()
        if delta != 0:
            self.zoom_delta.emit(0.1 if delta > 0 else -0.1)


class _PresetCard(QPushButton):
    """Clickable thumbnail card for the GIF preset library."""

    delete_clicked = pyqtSignal(Path)

    def __init__(self, path: Path, parent=None):
        super().__init__(parent)
        self.path = path
        self.setObjectName("libCard")
        self.setFixedSize(148, 100)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(path.name)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)

        thumb = QLabel()
        thumb.setAlignment(Qt.AlignCenter)
        thumb.setFixedHeight(62)
        thumb.setStyleSheet("background-color: #0b0d12; border-radius: 6px;")
        thumb.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        try:
            with Image.open(path) as im:
                im.seek(0)
                t = im.convert("RGB")
                t.thumbnail((132, 60))
                thumb.setPixmap(_pil_to_qpixmap(t))
        except Exception:
            thumb.setText("GIF")
        lay.addWidget(thumb)

        name = QLabel(path.stem)
        name.setAlignment(Qt.AlignCenter)
        name.setStyleSheet("font-size: 11px; color: #cfd6e6; font-weight: 500;")
        name.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        fm = name.fontMetrics()
        name.setText(fm.elidedText(path.stem, Qt.ElideRight, 130))
        lay.addWidget(name)

        del_b = QPushButton("×", self)
        del_b.setObjectName("libDel")
        del_b.setFixedSize(20, 20)
        del_b.move(self.width() - 25, 5)
        del_b.setToolTip("Удалить из библиотеки")
        del_b.setCursor(Qt.PointingHandCursor)
        del_b.clicked.connect(lambda: self.delete_clicked.emit(self.path))


class TftTab(QWidget):
    upload_requested = pyqtSignal(bytes, int)   # (payload, slot)
    switch_slot_requested = pyqtSignal(int)     # slot
    cancel_requested = pyqtSignal()
    state_changed = pyqtSignal()

    def __init__(self, state: AppState, store: StateStore, parent=None):
        super().__init__(parent)
        self.state = state
        self.store = store

        self._source_path: str | None = None
        self._raw_frames: list[tuple[Image.Image, int]] = []
        self._processed: list[ProcessedFrame] = []
        self._pixmaps: list[QPixmap] = []
        self._play_idx = 0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._uploading = False
        self._encoded_chunks = 0
        self._has_unsent_media = False
        self._pending_upload: tuple[int, list[tuple[Image.Image, int]], str] | None = None

        self._play_timer = QTimer(self)
        self._play_timer.setSingleShot(True)
        self._play_timer.timeout.connect(self._advance_frame)

        self._rebuild_timer = QTimer(self)
        self._rebuild_timer.setSingleShot(True)
        self._rebuild_timer.setInterval(80)
        self._rebuild_timer.timeout.connect(self._rebuild_processed)

        self._build_ui()
        self._load_state_to_ui()
        self._refresh_slot_icons()
        self._refresh_presets()
        last_slot = int(self.state.tft.get("last_slot", 1))
        if self.store.get_slot_preview_path(last_slot, self.state.tft)[0] is not None:
            self._show_slot_preview(last_slot)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 16, 24, 12)
        root.setSpacing(10)

        # Header
        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        title = QLabel("Экран и GIF")
        title.setObjectName("pageTitle")
        hdr.addWidget(title)
        hdr.addStretch(1)
        root.addLayout(hdr)

        top = QHBoxLayout()
        top.setSpacing(18)

        # Left column: bezel + preview + actions
        left = QVBoxLayout()
        left.setSpacing(10)

        bezel = QFrame()
        bezel.setObjectName("bezel")
        bz = QVBoxLayout(bezel)
        bz.setContentsMargins(14, 14, 14, 14)
        bz.setSpacing(0)
        self.preview = TftPreviewWidget()
        self.preview.file_dropped.connect(self.load_file)
        self.preview.pan_changed.connect(self._on_pan)
        self.preview.zoom_delta.connect(self._on_wheel_zoom)
        bz.addWidget(self.preview, 0, Qt.AlignCenter)
        left.addWidget(bezel, 0, Qt.AlignLeft)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.open_btn = QPushButton("Выбрать файл")
        self.open_btn.setIcon(make_icon("folder", "#dce3f0", 16))
        self.open_btn.clicked.connect(self._choose_file)

        self.save_preset_btn = QPushButton("В библиотеку")
        self.save_preset_btn.setIcon(make_icon("bookmark", "#dce3f0", 16))
        self.save_preset_btn.setEnabled(False)
        self.save_preset_btn.clicked.connect(self._save_to_library)

        self.play_btn = QPushButton("Пауза")
        self.play_btn.setIcon(make_icon("pause", "#dce3f0", 15))
        self.play_btn.setCheckable(True)
        self.play_btn.setEnabled(False)
        self.play_btn.clicked.connect(self._toggle_play)

        self.reset_crop_btn = QPushButton("Сброс кадра")
        self.reset_crop_btn.setIcon(make_icon("reset", "#dce3f0", 15))
        self.reset_crop_btn.clicked.connect(self._reset_framing)

        btn_row.addWidget(self.open_btn)
        btn_row.addWidget(self.save_preset_btn)
        btn_row.addWidget(self.play_btn)
        btn_row.addWidget(self.reset_crop_btn)
        btn_row.addStretch(1)
        left.addLayout(btn_row)

        self.info_pill = QLabel("Файл не выбран · перетаскивайте картинку мышью, колесом меняйте масштаб")
        self.info_pill.setObjectName("infoPill")
        self.info_pill.setMaximumWidth(TFT_WIDTH * 2 + 28)
        left.addWidget(self.info_pill)
        left.addStretch(1)

        top.addLayout(left)

        # Right column: modern controls card
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        right_scroll.setFrameShape(QFrame.NoFrame)
        right_scroll.setMinimumWidth(340)

        card = QFrame()
        card.setObjectName("card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(16, 13, 16, 13)
        c_lay.setSpacing(9)

        # Framing section
        lbl_frame = QLabel("КАДРИРОВАНИЕ")
        lbl_frame.setObjectName("sectionTitle")
        c_lay.addWidget(lbl_frame)

        self.fit_seg = SegmentedControl()
        self.fit_seg.add_option("Заполнить", "cover", "Заполнить весь экран без полей")
        self.fit_seg.add_option("Вписать", "contain", "Вписать целиком с полями")
        self.fit_seg.add_option("Растянуть", "stretch", "Растянуть под экран")
        self.fit_seg.changed.connect(lambda _d: self._schedule_rebuild())
        c_lay.addWidget(self.fit_seg)

        zoom_row = QHBoxLayout()
        zoom_row.addWidget(QLabel("Масштаб"))
        self.zoom_slider = QSlider(Qt.Horizontal)
        self.zoom_slider.setRange(50, 300)
        self.zoom_slider.setValue(100)
        self.zoom_slider.valueChanged.connect(self._on_zoom_slider)
        self.zoom_lbl = QLabel("100%")
        self.zoom_lbl.setFixedWidth(44)
        self.zoom_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.zoom_lbl.setStyleSheet("font-weight: 600; color: #dbe4f5;")
        zoom_row.addWidget(self.zoom_slider, 1)
        zoom_row.addWidget(self.zoom_lbl)
        c_lay.addLayout(zoom_row)

        bg_row = QHBoxLayout()
        bg_row.addWidget(QLabel("Цвет полей"))
        bg_row.addStretch(1)
        self.bg_btn = QPushButton("Выбрать")
        self.bg_btn.setMinimumHeight(30)
        self.bg_btn.clicked.connect(self._pick_bg_color)
        bg_row.addWidget(self.bg_btn)
        c_lay.addLayout(bg_row)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color: #242b3b;")
        c_lay.addWidget(sep)

        # Animation section
        lbl_anim = QLabel("АНИМАЦИЯ")
        lbl_anim.setObjectName("sectionTitle")
        c_lay.addWidget(lbl_anim)

        self.mode_seg = SegmentedControl()
        self.mode_seg.add_option(f"Сжать до {TFT_MAX_FRAMES}", "decimate", "Сохранить всю длину, равномерно проредить кадры")
        self.mode_seg.add_option("Диапазон", "trim", "Выбрать начальный и конечный кадр")
        self.mode_seg.changed.connect(lambda _d: self._on_frame_mode_toggled())
        c_lay.addWidget(self.mode_seg)

        self.trim_box = QWidget()
        self.trim_box.setObjectName("transparent")
        trim_row = QHBoxLayout(self.trim_box)
        trim_row.setContentsMargins(0, 0, 0, 0)
        trim_row.setSpacing(8)
        trim_row.addWidget(QLabel("С кадра"))
        self.trim_start = QSpinBox()
        self.trim_start.setMinimumWidth(82)
        self.trim_start.setMinimumHeight(30)
        self.trim_start.setRange(1, 9999)
        self.trim_start.setValue(1)
        self.trim_start.valueChanged.connect(self._schedule_rebuild)
        trim_row.addWidget(self.trim_start)
        trim_row.addWidget(QLabel("по"))
        self.trim_end = QSpinBox()
        self.trim_end.setMinimumWidth(82)
        self.trim_end.setMinimumHeight(30)
        self.trim_end.setRange(1, 9999)
        self.trim_end.setValue(TFT_MAX_FRAMES)
        self.trim_end.valueChanged.connect(self._schedule_rebuild)
        trim_row.addWidget(self.trim_end)
        trim_row.addStretch(1)
        self.trim_box.setVisible(False)
        c_lay.addWidget(self.trim_box)

        speed_row = QHBoxLayout()
        speed_row.addWidget(QLabel("Скорость"))
        speed_row.addStretch(1)
        self.speed_spin = QDoubleSpinBox()
        self.speed_spin.setMinimumWidth(92)
        self.speed_spin.setMinimumHeight(30)
        self.speed_spin.setRange(0.25, 3.0)
        self.speed_spin.setSingleStep(0.25)
        self.speed_spin.setValue(1.0)
        self.speed_spin.setSuffix("×")
        self.speed_spin.valueChanged.connect(self._schedule_rebuild)
        speed_row.addWidget(self.speed_spin)
        c_lay.addLayout(speed_row)

        self.dither_row = SettingRow(
            "Сглаживание цветов",
            "Мягче градиенты на экране",
            checked=True,
        )
        self.dither_row.toggled.connect(lambda _v: self._schedule_rebuild())
        c_lay.addWidget(self.dither_row)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        sep2.setStyleSheet("color: #242b3b;")
        c_lay.addWidget(sep2)

        # Upload section
        lbl_up = QLabel("ЗАГРУЗКА НА КЛАВИАТУРУ")
        lbl_up.setObjectName("sectionTitle")
        c_lay.addWidget(lbl_up)

        slot_row = QHBoxLayout()
        slot_row.setSpacing(8)
        self.slot_seg = SegmentedControl()
        self.slot_seg.add_option("Слот 1", 1)
        self.slot_seg.add_option("Слот 2", 2)
        self.slot_seg.changed.connect(self._on_slot_changed)
        slot_row.addWidget(self.slot_seg, 1)
        self.switch_slot_btn = QPushButton("Показать")
        self.switch_slot_btn.setToolTip("Переключить экран клавиатуры на выбранный слот без повторной загрузки")
        self.switch_slot_btn.setMinimumHeight(34)
        self.switch_slot_btn.clicked.connect(self._on_switch_slot_clicked)
        slot_row.addWidget(self.switch_slot_btn)
        c_lay.addLayout(slot_row)

        upload_row = QHBoxLayout()
        upload_row.setSpacing(8)
        self.upload_btn = QPushButton("Загрузить на экран")
        self.upload_btn.setObjectName("accent")
        self.upload_btn.setIcon(make_icon("upload", "#ffffff", 16))
        self.upload_btn.setMinimumHeight(36)
        self.upload_btn.setEnabled(False)
        self.upload_btn.clicked.connect(self._on_upload_clicked)
        self.cancel_btn = QPushButton("Отмена")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.setMinimumHeight(36)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self.cancel_requested.emit)
        upload_row.addWidget(self.upload_btn, 1)
        upload_row.addWidget(self.cancel_btn)
        c_lay.addLayout(upload_row)

        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.progress.setVisible(False)
        c_lay.addWidget(self.progress)

        self.status_lbl = QLabel("")
        self.status_lbl.setObjectName("muted")
        self.status_lbl.setWordWrap(True)
        c_lay.addWidget(self.status_lbl)
        c_lay.addStretch(1)

        right_scroll.setWidget(card)
        top.addWidget(right_scroll, 1)
        root.addLayout(top, 1)

        # Bottom preset library strip
        lib_hdr_row = QHBoxLayout()
        lib_hdr = QLabel("БИБЛИОТЕКА GIF И КАРТИНОК")
        lib_hdr.setObjectName("sectionTitle")
        lib_hdr_row.addWidget(lib_hdr)
        lib_hdr_row.addStretch(1)
        self.lib_count_lbl = QLabel("")
        self.lib_count_lbl.setObjectName("muted")
        lib_hdr_row.addWidget(self.lib_count_lbl)
        root.addLayout(lib_hdr_row)

        self.lib_scroll = QScrollArea()
        self.lib_scroll.setWidgetResizable(True)
        self.lib_scroll.setFixedHeight(118)
        self.lib_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lib_container = QWidget()
        self.lib_container.setObjectName("transparent")
        self.lib_layout = QHBoxLayout(self.lib_container)
        self.lib_layout.setContentsMargins(0, 2, 0, 4)
        self.lib_layout.setSpacing(10)
        self.lib_layout.addStretch(1)
        self.lib_scroll.setWidget(self.lib_container)
        root.addWidget(self.lib_scroll)

    def _load_state_to_ui(self) -> None:
        tft = self.state.tft
        self.fit_seg.set_current_data(tft.get("fit_mode", "cover"))
        self.slot_seg.set_current_data(int(tft.get("last_slot", 1)))
        self.dither_row.setChecked(bool(tft.get("dither", True)))
        self.speed_spin.setValue(float(tft.get("speed_mult", 1.0)))
        self._update_bg_button()

    def _update_bg_button(self) -> None:
        r, g, b = self.state.tft.get("bg_rgb", [0, 0, 0])
        self.bg_btn.setIcon(color_swatch_icon(r, g, b))
        self.bg_btn.setText(f"#{r:02X}{g:02X}{b:02X}")

    def _save_tft_prefs(self) -> None:
        self.state.tft["fit_mode"] = self.fit_seg.current_data() or "cover"
        self.state.tft["last_slot"] = int(self.slot_seg.current_data() or 1)
        self.state.tft["dither"] = self.dither_row.isChecked()
        self.state.tft["speed_mult"] = float(self.speed_spin.value())
        self.state_changed.emit()

    def _choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите GIF или изображение",
            "",
            "Изображения (*.gif *.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if path:
            self.load_file(path)

    def load_file(self, path: str, is_slot_preview: bool = False, slot_label: str = "") -> None:
        try:
            frames = load_media_frames(path)
        except Exception as exc:
            self.status_lbl.setText(f"Не удалось открыть файл: {exc}")
            return
        if not frames:
            self.status_lbl.setText("В файле нет кадров.")
            return
        self._source_path = path
        self._raw_frames = frames
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._has_unsent_media = not is_slot_preview
        self.zoom_slider.blockSignals(True)
        self.zoom_slider.setValue(100)
        self.zoom_lbl.setText("100%")
        self.zoom_slider.blockSignals(False)

        n = len(frames)
        self.trim_start.blockSignals(True)
        self.trim_end.blockSignals(True)
        self.trim_start.setRange(1, max(1, n))
        self.trim_end.setRange(1, max(1, n))
        self.trim_start.setValue(1)
        self.trim_end.setValue(min(n, TFT_MAX_FRAMES))
        self.trim_start.blockSignals(False)
        self.trim_end.blockSignals(False)

        self.preview.set_has_media(True)
        self.save_preset_btn.setEnabled(not is_slot_preview)
        self.play_btn.setEnabled(n > 1)
        self.play_btn.setChecked(False)
        self.play_btn.setText("Пауза")
        self.play_btn.setIcon(make_icon("pause", "#dce3f0", 15))
        self.status_lbl.setStyleSheet("")
        if is_slot_preview:
            slot = int(self.slot_seg.current_data() or 1)
            shown = slot_label or Path(path).name
            self.status_lbl.setText(f"Сейчас в слоте {slot}: {shown}")
        else:
            self.status_lbl.setText(f"Открыт файл: {Path(path).name}")
        self._rebuild_processed()

    def _clear_preview(self, message: str) -> None:
        self._play_timer.stop()
        self._rebuild_timer.stop()
        self._source_path = None
        self._raw_frames = []
        self._processed = []
        self._pixmaps = []
        self._has_unsent_media = False
        self.preview.setPixmap(QPixmap())
        self.preview.set_has_media(False)
        self.preview.setText(message)
        self.save_preset_btn.setEnabled(False)
        self.play_btn.setEnabled(False)
        self.upload_btn.setEnabled(False)

    def _show_slot_preview(self, slot: int) -> None:
        path, label = self.store.get_slot_preview_path(slot, self.state.tft)
        if path is not None:
            self.load_file(str(path), is_slot_preview=True, slot_label=label)
        else:
            self._clear_preview(
                f"Слот {slot}: предпросмотр ещё не сохранён.\nЗагрузите сюда GIF или картинку."
            )
            self.info_pill.setText(f"Слот {slot} пуст в истории программы")
            self.status_lbl.setStyleSheet("")
            self.status_lbl.setText(f"В программе ещё не сохранена картинка для слота {slot}.")

    def _refresh_slot_icons(self) -> None:
        for slot in (1, 2):
            btn = self.slot_seg.button_for(slot)
            if btn is None:
                continue
            path, _label = self.store.get_slot_preview_path(slot, self.state.tft)
            if path is not None:
                try:
                    btn.setIcon(_make_slot_icon(path))
                    btn.setIconSize(QSize(28, 16))
                    btn.setText(f"  Слот {slot}")
                    continue
                except Exception:
                    pass
            btn.setIcon(QIcon())
            btn.setText(f"Слот {slot}")

    def _on_slot_changed(self, data: object) -> None:
        self._save_tft_prefs()
        if not self._has_unsent_media and data is not None:
            self._show_slot_preview(int(data))

    def _on_switch_slot_clicked(self) -> None:
        slot = int(self.slot_seg.current_data() or 1)
        self._has_unsent_media = False
        if self.store.get_slot_preview_path(slot, self.state.tft)[0] is not None:
            self._show_slot_preview(slot)
        self.switch_slot_requested.emit(slot)

    def _on_frame_mode_toggled(self) -> None:
        is_trim = self.mode_seg.current_data() == "trim"
        self.trim_box.setVisible(is_trim)
        self._schedule_rebuild()

    def _on_zoom_slider(self, val: int) -> None:
        self.zoom_lbl.setText(f"{val}%")
        self._schedule_rebuild()

    def _on_wheel_zoom(self, delta: float) -> None:
        if not self._raw_frames:
            return
        val = max(50, min(300, self.zoom_slider.value() + int(round(delta * 100))))
        self.zoom_slider.setValue(val)

    def _on_pan(self, dx_norm: float, dy_norm: float) -> None:
        if not self._raw_frames:
            return
        self._pan_x = max(-1.5, min(1.5, self._pan_x + dx_norm))
        self._pan_y = max(-1.5, min(1.5, self._pan_y + dy_norm))
        self._schedule_rebuild()

    def _pick_bg_color(self) -> None:
        r, g, b = self.state.tft.get("bg_rgb", [0, 0, 0])
        col = QColorDialog.getColor(QColor(r, g, b), self, "Цвет фона для полей")
        if col.isValid():
            self.state.tft["bg_rgb"] = [col.red(), col.green(), col.blue()]
            self._update_bg_button()
            self.state_changed.emit()
            self._schedule_rebuild()

    def _reset_framing(self) -> None:
        self._pan_x = 0.0
        self._pan_y = 0.0
        self.zoom_slider.setValue(100)
        self._schedule_rebuild()

    def _schedule_rebuild(self) -> None:
        if not self._raw_frames:
            return
        self._save_tft_prefs()
        self._rebuild_timer.start()

    def _rebuild_processed(self) -> None:
        if not self._raw_frames:
            return
        self._play_timer.stop()
        fit_mode = str(self.fit_seg.current_data() or "cover")
        zoom = self.zoom_slider.value() / 100.0
        bg_rgb = tuple(self.state.tft.get("bg_rgb", [0, 0, 0]))
        frame_mode = "trim" if self.mode_seg.current_data() == "trim" else "decimate"
        t_start = max(0, self.trim_start.value() - 1)
        t_end = max(t_start + 1, self.trim_end.value())
        speed_mult = float(self.speed_spin.value())
        dither = self.dither_row.isChecked()
        byte_swap = bool(self.state.settings.get("tft_byte_swap", False))

        self._processed = process_frames(
            self._raw_frames,
            fit_mode=fit_mode,
            zoom=zoom,
            pan_x=self._pan_x,
            pan_y=self._pan_y,
            bg_rgb=bg_rgb,  # type: ignore[arg-type]
            max_frames=TFT_MAX_FRAMES,
            frame_mode=frame_mode,
            trim_start=t_start,
            trim_end=t_end,
            speed_mult=speed_mult,
            dither=dither,
            byte_swap=byte_swap,
        )
        self._pixmaps = [
            _pil_to_qpixmap(fr.preview).scaled(
                TFT_WIDTH * 2, TFT_HEIGHT * 2, Qt.KeepAspectRatio, Qt.FastTransformation
            )
            for fr in self._processed
        ]

        if self._processed:
            total_s = sum(f.delay_ms for f in self._processed) / 1000.0
            payload_len = 256 + len(self._processed) * TFT_WIDTH * TFT_HEIGHT * 2
            self._encoded_chunks = (payload_len + 4095) // 4096
            orig_n = len(self._raw_frames)
            extra = f" (из {orig_n})" if orig_n > len(self._processed) else ""
            self.info_pill.setText(
                f"Кадров: {len(self._processed)} / {TFT_MAX_FRAMES}{extra}  ·  "
                f"Длительность: {total_s:.1f} с  ·  Блоков: {self._encoded_chunks}"
            )
            self.upload_btn.setEnabled(not self._uploading)
            self._play_idx = 0
            self._show_current_frame()
            if len(self._processed) > 1 and not self.play_btn.isChecked():
                self._play_timer.start(self._processed[0].delay_ms)
        else:
            self.upload_btn.setEnabled(False)

    def _show_current_frame(self) -> None:
        if self._pixmaps:
            idx = self._play_idx % len(self._pixmaps)
            self.preview.setPixmap(self._pixmaps[idx])

    def _advance_frame(self) -> None:
        if len(self._processed) <= 1 or self.play_btn.isChecked():
            return
        self._play_idx = (self._play_idx + 1) % len(self._processed)
        self._show_current_frame()
        self._play_timer.start(self._processed[self._play_idx].delay_ms)

    def _toggle_play(self) -> None:
        if self.play_btn.isChecked():
            self._play_timer.stop()
            self.play_btn.setText("Играть")
            self.play_btn.setIcon(make_icon("play", "#8db7ff", 15))
        else:
            self.play_btn.setText("Пауза")
            self.play_btn.setIcon(make_icon("pause", "#dce3f0", 15))
            if len(self._processed) > 1:
                self._play_timer.start(self._processed[self._play_idx].delay_ms)

    def refresh_encoding(self) -> None:
        if self._raw_frames:
            self._rebuild_processed()

    def build_payload(self) -> tuple[bytes, int]:
        raw_frames = [f.rgb565 for f in self._processed]
        delays = [f.delay_ms for f in self._processed]
        return encode_tft_payload(raw_frames, delays)

    def _on_upload_clicked(self) -> None:
        if not self._processed or self._uploading:
            return
        try:
            payload, _ = self.build_payload()
        except Exception as exc:
            self.status_lbl.setText(f"Ошибка подготовки: {exc}")
            return
        slot = int(self.slot_seg.current_data() or 1)
        label = Path(self._source_path).name if self._source_path else f"Слот {slot}"
        self._pending_upload = (
            slot,
            [(f.preview.copy(), f.delay_ms) for f in self._processed],
            label,
        )
        self.upload_requested.emit(payload, slot)

    def set_uploading(self, active: bool) -> None:
        self._uploading = active
        self.upload_btn.setEnabled(not active and bool(self._processed))
        self.switch_slot_btn.setEnabled(not active)
        self.open_btn.setEnabled(not active)
        self.cancel_btn.setVisible(active)
        self.progress.setVisible(active)
        if active:
            self.progress.setValue(0)
            self.status_lbl.setStyleSheet("")
            self.status_lbl.setText("Подготовка к отправке на экран…")

    def set_upload_progress(self, cur: int, total: int) -> None:
        if total > 0:
            self.progress.setMaximum(total)
            self.progress.setValue(cur)
            self.status_lbl.setText(f"Загрузка на экран: {cur} / {total}")

    def set_upload_result(self, ok: bool, msg: str) -> None:
        pending = self._pending_upload
        self._pending_upload = None
        if ok and pending is not None:
            slot, frames, label = pending
            try:
                meta = self.store.save_slot_preview(slot, frames, label)
                self.state.tft.setdefault("slots", {})[str(slot)] = meta
                self.state_changed.emit()
                self._refresh_slot_icons()
                self._has_unsent_media = False
                self.save_preset_btn.setEnabled(False)
            except Exception:
                pass
        self.set_uploading(False)
        self.status_lbl.setText(msg)
        self.status_lbl.setStyleSheet(
            "color: #4ade80; font-size: 12px;" if ok else "color: #fb7185; font-size: 12px;"
        )

    # Preset library
    def _save_to_library(self) -> None:
        if not self._source_path:
            return
        try:
            dst = self.store.save_preset(self._source_path)
            self.status_lbl.setText(f"Сохранено в библиотеку: {dst.name}")
            self._refresh_presets()
        except Exception as exc:
            self.status_lbl.setText(f"Не удалось сохранить: {exc}")

    def _delete_preset(self, path: Path) -> None:
        try:
            self.store.delete_preset(path)
            self._refresh_presets()
        except Exception as exc:
            self.status_lbl.setText(f"Ошибка удаления: {exc}")

    def _refresh_presets(self) -> None:
        while self.lib_layout.count() > 0:
            item = self.lib_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        presets = self.store.list_presets()
        self.lib_count_lbl.setText(f"Сохранено: {len(presets)}" if presets else "")
        if not presets:
            empty = QLabel("Пока пусто — сохраните любимые GIF, чтобы ставить их в один клик.")
            empty.setObjectName("muted")
            self.lib_layout.addWidget(empty)
            self.lib_layout.addStretch(1)
            return

        for p in presets:
            card = _PresetCard(p)
            card.clicked.connect(lambda _=False, pp=str(p): self.load_file(pp))
            card.delete_clicked.connect(self._delete_preset)
            self.lib_layout.addWidget(card)
        self.lib_layout.addStretch(1)

    def stop_timers(self) -> None:
        self._play_timer.stop()
        self._rebuild_timer.stop()
