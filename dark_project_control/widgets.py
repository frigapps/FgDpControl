"""Reusable modern HiDPI UI primitives: vector icons, ToggleSwitch, SegmentedControl."""
from __future__ import annotations

from pathlib import Path

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt5.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


def make_icon(name: str, color: str = "#cbd5e1", size: int = 18) -> QIcon:
    """Render a crisp 2x HiDPI line icon using QPainter (no external asset files)."""
    scale = 2
    px = size * scale
    pix = QPixmap(px, px)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing, True)
    # Work in normalized 24x24 coordinate space.
    s = px / 24.0
    p.scale(s, s)

    c = QColor(color)
    pen = QPen(c, 1.9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    if name == "brand":
        grad = QLinearGradient(2, 2, 22, 22)
        grad.setColorAt(0.0, QColor("#5d9bff"))
        grad.setColorAt(1.0, QColor("#7c5cff"))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(QRectF(1.5, 1.5, 21, 21), 6, 6)
        p.setPen(QPen(QColor("#ffffff"), 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(6, 7.5, 12, 9), 2, 2)
        p.drawLine(QPointF(9, 11), QPointF(9, 11.2))
        p.drawLine(QPointF(12, 11), QPointF(12, 11.2))
        p.drawLine(QPointF(15, 11), QPointF(15, 11.2))
        p.drawLine(QPointF(9.5, 14), QPointF(14.5, 14))
    elif name == "screen":
        p.drawRoundedRect(QRectF(2.5, 4.5, 19, 13), 2.5, 2.5)
        p.drawLine(QPointF(8.5, 20), QPointF(15.5, 20))
        p.drawLine(QPointF(12, 17.5), QPointF(12, 20))
        # Tiny mountain/sun inside
        path = QPainterPath()
        path.moveTo(5.5, 14.5)
        path.lineTo(9.5, 10)
        path.lineTo(13, 13.5)
        path.lineTo(15.5, 11.2)
        path.lineTo(18.5, 14.5)
        p.drawPath(path)
    elif name == "sparkle":
        path = QPainterPath()
        path.moveTo(12, 2.5)
        path.quadTo(12, 10.5, 20, 12)
        path.quadTo(12, 13.5, 12, 21.5)
        path.quadTo(12, 13.5, 4, 12)
        path.quadTo(12, 10.5, 12, 2.5)
        p.drawPath(path)
        p.drawLine(QPointF(19, 4.5), QPointF(19, 7.5))
        p.drawLine(QPointF(17.5, 6), QPointF(20.5, 6))
    elif name == "palette":
        p.drawEllipse(QRectF(3, 3, 18, 18))
        p.setBrush(c)
        p.drawEllipse(QPointF(9, 9.5), 1.4, 1.4)
        p.drawEllipse(QPointF(14, 8), 1.4, 1.4)
        p.drawEllipse(QPointF(16.2, 12.5), 1.4, 1.4)
        p.drawEllipse(QPointF(10.5, 15.5), 1.4, 1.4)
    elif name == "keyboard":
        p.drawRoundedRect(QRectF(2, 5.5, 20, 13), 2.5, 2.5)
        for x in (6, 9.5, 13, 16.5):
            p.drawPoint(QPointF(x, 9.5))
            p.drawPoint(QPointF(x, 12.5))
        p.drawLine(QPointF(8, 15.5), QPointF(16, 15.5))
    elif name == "numpad":
        p.drawRoundedRect(QRectF(5, 2.5, 14, 19), 2.5, 2.5)
        for y in (7, 11, 15):
            for x in (9, 12, 15):
                p.drawPoint(QPointF(x, y))
        p.drawLine(QPointF(9, 18.2), QPointF(12.2, 18.2))
        p.drawPoint(QPointF(15, 18.2))
    elif name == "sliders":
        for y, knob in ((7, 9), (12, 15), (17, 10)):
            p.drawLine(QPointF(4, y), QPointF(20, y))
            p.setBrush(QColor("#181c26"))
            p.drawEllipse(QPointF(knob, y), 2.2, 2.2)
            p.setBrush(Qt.NoBrush)
    elif name == "clock":
        p.drawEllipse(QRectF(3, 3, 18, 18))
        p.drawLine(QPointF(12, 7), QPointF(12, 12.5))
        p.drawLine(QPointF(12, 12.5), QPointF(15.8, 14.5))
    elif name == "upload":
        p.drawLine(QPointF(12, 15.5), QPointF(12, 4.5))
        p.drawLine(QPointF(7.5, 9), QPointF(12, 4.5))
        p.drawLine(QPointF(16.5, 9), QPointF(12, 4.5))
        p.drawLine(QPointF(4.5, 16), QPointF(4.5, 19))
        p.drawLine(QPointF(4.5, 19), QPointF(19.5, 19))
        p.drawLine(QPointF(19.5, 19), QPointF(19.5, 16))
    elif name == "folder":
        path = QPainterPath()
        path.moveTo(3, 7)
        path.lineTo(9.5, 7)
        path.lineTo(11.5, 9.5)
        path.lineTo(21, 9.5)
        path.lineTo(21, 18.5)
        path.lineTo(3, 18.5)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "bookmark":
        path = QPainterPath()
        path.moveTo(6, 4)
        path.lineTo(18, 4)
        path.lineTo(18, 20)
        path.lineTo(12, 15.5)
        path.lineTo(6, 20)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "play":
        path = QPainterPath()
        path.moveTo(7, 5)
        path.lineTo(19, 12)
        path.lineTo(7, 19)
        path.closeSubpath()
        p.setBrush(c)
        p.drawPath(path)
    elif name == "pause":
        p.setBrush(c)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(6.5, 5, 4, 14), 1.2, 1.2)
        p.drawRoundedRect(QRectF(13.5, 5, 4, 14), 1.2, 1.2)
    elif name == "refresh":
        p.drawArc(QRectF(4, 4, 16, 16), 35 * 16, 275 * 16)
        p.drawLine(QPointF(17.5, 4.5), QPointF(19.5, 8.5))
        p.drawLine(QPointF(19.5, 8.5), QPointF(15.2, 8.8))
    elif name == "trash":
        p.drawLine(QPointF(4.5, 6.5), QPointF(19.5, 6.5))
        p.drawLine(QPointF(9, 6.5), QPointF(9, 4))
        p.drawLine(QPointF(9, 4), QPointF(15, 4))
        p.drawLine(QPointF(15, 4), QPointF(15, 6.5))
        p.drawRoundedRect(QRectF(6.5, 6.5, 11, 13.5), 1.5, 1.5)
    elif name == "eraser":
        p.drawLine(QPointF(5, 16), QPointF(13, 6))
        p.drawLine(QPointF(13, 6), QPointF(19, 11))
        p.drawLine(QPointF(19, 11), QPointF(12, 19))
        p.drawLine(QPointF(5, 16), QPointF(10, 19))
        p.drawLine(QPointF(10, 19), QPointF(19, 19))
    elif name == "download":
        p.drawLine(QPointF(12, 4.5), QPointF(12, 15.5))
        p.drawLine(QPointF(7.5, 11), QPointF(12, 15.5))
        p.drawLine(QPointF(16.5, 11), QPointF(12, 15.5))
        p.drawLine(QPointF(4.5, 16), QPointF(4.5, 19))
        p.drawLine(QPointF(4.5, 19), QPointF(19.5, 19))
        p.drawLine(QPointF(19.5, 19), QPointF(19.5, 16))
    elif name == "check":
        p.drawLine(QPointF(5, 12.5), QPointF(9.5, 17))
        p.drawLine(QPointF(9.5, 17), QPointF(19, 7))
    elif name == "reset":
        p.drawArc(QRectF(4.5, 4.5, 15, 15), 40 * 16, 260 * 16)
        p.drawLine(QPointF(4.5, 5.5), QPointF(4.5, 10))
        p.drawLine(QPointF(4.5, 10), QPointF(9, 10))
    elif name == "win_min":
        p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.FlatCap))
        p.drawLine(QPointF(5, 12), QPointF(19, 12))
    elif name == "win_max":
        p.setPen(QPen(c, 1.7, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
        p.drawRect(QRectF(5.5, 5.5, 13, 13))
    elif name == "win_restore":
        p.setPen(QPen(c, 1.6, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
        p.drawRect(QRectF(5, 8.5, 10.5, 10.5))
        back = QPainterPath()
        back.moveTo(8.5, 8.5)
        back.lineTo(8.5, 5)
        back.lineTo(19, 5)
        back.lineTo(19, 15.5)
        back.lineTo(15.5, 15.5)
        p.drawPath(back)
    elif name == "win_close":
        p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(6, 6), QPointF(18, 18))
        p.drawLine(QPointF(18, 6), QPointF(6, 18))

    p.end()
    pix.setDevicePixelRatio(scale)
    return QIcon(pix)


def render_app_icon_pixmap(size: int) -> QPixmap:
    """Render the dark-toned FgDpControl icon at the requested pixel size."""
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing, True)
    s = size / 64.0
    p.scale(s, s)

    # Outer obsidian rounded-square squircle.
    squircle = QPainterPath()
    squircle.addRoundedRect(QRectF(2.0, 2.0, 60.0, 60.0), 14.5, 14.5)
    bg_grad = QLinearGradient(0, 2, 0, 62)
    bg_grad.setColorAt(0.0, QColor("#161c29"))
    bg_grad.setColorAt(0.55, QColor("#0f131c"))
    bg_grad.setColorAt(1.0, QColor("#0b0e14"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(bg_grad))
    p.drawPath(squircle)

    # Subtle electric-blue radial glow behind the keyboard chassis.
    p.save()
    p.setClipPath(squircle)
    glow = QRadialGradient(QPointF(42.0, 24.0), 28.0)
    glow.setColorAt(0.0, QColor(79, 140, 255, 82))
    glow.setColorAt(0.55, QColor(56, 189, 248, 28))
    glow.setColorAt(1.0, QColor(11, 14, 20, 0))
    p.setBrush(QBrush(glow))
    p.drawRect(QRectF(0, 0, 64, 64))
    p.restore()

    # Subtle slate hairline border on squircle.
    border_grad = QLinearGradient(0, 2, 0, 62)
    border_grad.setColorAt(0.0, QColor("#36435f"))
    border_grad.setColorAt(0.5, QColor("#252e42"))
    border_grad.setColorAt(1.0, QColor("#1b2232"))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QBrush(border_grad), 1.6))
    p.drawPath(squircle)

    # Keyboard chassis.
    chassis_rect = QRectF(8.5, 17.5, 47.0, 29.0)
    chassis_grad = QLinearGradient(0, 17.5, 0, 46.5)
    chassis_grad.setColorAt(0.0, QColor("#232c3f"))
    chassis_grad.setColorAt(1.0, QColor("#171c29"))
    p.setBrush(QBrush(chassis_grad))
    p.setPen(QPen(QColor("#36435f"), 1.3))
    p.drawRoundedRect(chassis_rect, 5.2, 5.2)

    # Top row keycaps (4 muted slate caps + Esc accent).
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#4f8cff"))
    p.drawRoundedRect(QRectF(12.2, 21.5, 6.2, 5.6), 1.5, 1.5)
    p.setBrush(QColor("#36425c"))
    for kx in (19.9, 27.6, 35.3):
        p.drawRoundedRect(QRectF(kx, 21.5, 6.2, 5.6), 1.5, 1.5)

    # Glowing mini TFT screen in top-right corner of chassis.
    tft_rect = QRectF(43.2, 21.0, 8.8, 6.6)
    tft_glow = QRadialGradient(tft_rect.center(), 9.0)
    tft_glow.setColorAt(0.0, QColor(56, 189, 248, 125))
    tft_glow.setColorAt(1.0, QColor(56, 189, 248, 0))
    p.setBrush(QBrush(tft_glow))
    p.drawEllipse(tft_rect.center(), 9.0, 7.5)

    tft_grad = QLinearGradient(tft_rect.topLeft(), tft_rect.bottomRight())
    tft_grad.setColorAt(0.0, QColor("#4f8cff"))
    tft_grad.setColorAt(1.0, QColor("#38bdf8"))
    p.setBrush(QBrush(tft_grad))
    p.setPen(QPen(QColor("#93dcff"), 0.8))
    p.drawRoundedRect(tft_rect, 1.6, 1.6)

    # Middle keycap row.
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#34405a"))
    for kx in (12.2, 19.9, 27.6, 35.3):
        p.drawRoundedRect(QRectF(kx, 29.2, 6.2, 5.6), 1.5, 1.5)
    # Enter accent cap.
    p.setBrush(QColor("#4f8cff"))
    p.drawRoundedRect(QRectF(43.2, 29.2, 8.8, 5.6), 1.5, 1.5)

    # Bottom row: modifier + spacebar + arrow hint.
    p.setBrush(QColor("#2c374e"))
    p.drawRoundedRect(QRectF(12.2, 36.9, 7.2, 5.6), 1.5, 1.5)
    p.setBrush(QColor("#3e4c6b"))
    p.drawRoundedRect(QRectF(21.1, 36.9, 20.4, 5.6), 1.6, 1.6)
    p.setBrush(QColor("#2c374e"))
    p.drawRoundedRect(QRectF(43.2, 36.9, 8.8, 5.6), 1.5, 1.5)

    p.end()
    return pix


def make_app_icon() -> QIcon:
    """Build a multi-size QIcon for taskbar, window, and titlebar."""
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(render_app_icon_pixmap(sz))
    return icon


def save_app_ico(dest_path: str | Path) -> Path:
    """Export the FgDpControl icon as a crisp multi-size Windows .ico file."""
    from PIL import Image

    out = Path(dest_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    pix = render_app_icon_pixmap(512)
    qimg = pix.toImage().convertToFormat(QImage.Format_RGBA8888)
    ptr = qimg.bits()
    ptr.setsize(qimg.byteCount())
    img = Image.frombytes("RGBA", (qimg.width(), qimg.height()), ptr.asstring())
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    img.save(str(out), format="ICO", sizes=sizes)
    return out


def color_swatch_icon(r: int, g: int, b: int, size: int = 16) -> QIcon:
    scale = 2
    px = size * scale
    pix = QPixmap(px, px)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setBrush(QColor(int(r), int(g), int(b)))
    p.setPen(QPen(QColor(255, 255, 255, 85), 1.5 * scale))
    margin = 1.5 * scale
    p.drawEllipse(QRectF(margin, margin, px - margin * 2, px - margin * 2))
    p.end()
    pix.setDevicePixelRatio(scale)
    return QIcon(pix)


class ToggleSwitch(QAbstractButton):
    """Crisp pill-shaped toggle switch safe at any Windows HighDPI scale."""

    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(44, 24)
        self.setFocusPolicy(Qt.NoFocus)

    def sizeHint(self) -> QSize:
        return QSize(44, 24)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        r = h / 2.0

        if not self.isEnabled():
            track = QColor("#1e2330")
            border = QColor("#2a3142")
            knob = QColor("#5d667a")
        elif self.isChecked():
            track = QColor("#4f8cff")
            border = QColor("#669cff")
            knob = QColor("#ffffff")
        else:
            track = QColor("#232938")
            border = QColor("#353e52")
            knob = QColor("#cbd5e1")

        p.setPen(QPen(border, 1.0))
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), r, r)

        knob_d = h - 6
        kx = (w - knob_d - 3) if self.isChecked() else 3
        p.setPen(Qt.NoPen)
        p.setBrush(knob)
        p.drawEllipse(QRectF(kx, 3, knob_d, knob_d))
        p.end()


class SegmentedControl(QFrame):
    """Pill-style exclusive option bar."""

    changed = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("segmented")
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(3, 3, 3, 3)
        self._layout.setSpacing(3)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: list[tuple[object, QPushButton]] = []
        self._group.buttonClicked.connect(self._on_clicked)

    def add_option(self, label: str, data: object, tooltip: str = "") -> QPushButton:
        btn = QPushButton(label)
        btn.setObjectName("segBtn")
        btn.setCheckable(True)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        if tooltip:
            btn.setToolTip(tooltip)
        self._layout.addWidget(btn, 1)
        self._group.addButton(btn)
        self._buttons.append((data, btn))
        if len(self._buttons) == 1:
            btn.setChecked(True)
        return btn

    def _on_clicked(self, clicked_btn: QPushButton) -> None:
        for data, btn in self._buttons:
            if btn is clicked_btn:
                self.changed.emit(data)
                break

    def current_data(self) -> object:
        for data, btn in self._buttons:
            if btn.isChecked():
                return data
        return None

    def set_current_data(self, target: object, emit_signal: bool = False) -> None:
        for data, btn in self._buttons:
            if data == target:
                btn.setChecked(True)
                if emit_signal:
                    self.changed.emit(data)
                return

    def button_for(self, target: object) -> QPushButton | None:
        for data, btn in self._buttons:
            if data == target:
                return btn
        return None


class SettingRow(QWidget):
    """Clean horizontal row with title, optional subtitle, and right-aligned ToggleSwitch."""

    toggled = pyqtSignal(bool)

    def __init__(self, title: str, subtitle: str = "", checked: bool = False, parent=None):
        super().__init__(parent)
        self.setObjectName("transparent")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 4, 0, 4)
        row.setSpacing(12)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 500; color: #e8ecf4;")
        text_col.addWidget(self.title_lbl)
        if subtitle:
            self.sub_lbl = QLabel(subtitle)
            self.sub_lbl.setObjectName("muted")
            self.sub_lbl.setWordWrap(True)
            text_col.addWidget(self.sub_lbl)
        else:
            self.sub_lbl = None

        self.switch = ToggleSwitch(checked)
        self.switch.toggled.connect(self.toggled.emit)

        row.addLayout(text_col, 1)
        row.addWidget(self.switch, 0, Qt.AlignVCenter)

    def isChecked(self) -> bool:
        return self.switch.isChecked()

    def setChecked(self, val: bool) -> None:
        self.switch.setChecked(val)
