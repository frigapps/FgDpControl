"""Shared modern dark QSS theme for FgDpControl."""
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPainter, QPen, QPixmap

from .storage import get_data_dir


def _ensure_arrow_icon() -> str:
    path = get_data_dir() / "chevron_down.png"
    pix = QPixmap(24, 16)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(QPen(QColor("#8e99b0"), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawLine(5, 5, 12, 11)
    p.drawLine(12, 11, 19, 5)
    p.end()
    pix.save(str(path), "PNG")
    return path.as_posix()


def build_dark_qss() -> str:
    arrow = _ensure_arrow_icon()
    return DARK_QSS.replace("__ARROW_DOWN__", arrow)


DARK_QSS = """
QWidget {
    background-color: #12151c;
    color: #e6ebf5;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}

QMainWindow {
    background-color: #12151c;
}

/* Integrated dark title bar */
QFrame#titleBar {
    background-color: #0d0f14;
    border: none;
    border-bottom: 1px solid #1e2432;
}

QLabel#titleBarText {
    font-size: 13px;
    font-weight: 700;
    color: #eef2fa;
    letter-spacing: 0.2px;
    padding-bottom: 1px;
}

QPushButton#winBtn, QPushButton#winCloseBtn {
    background-color: transparent;
    border: none;
    border-radius: 0px;
    min-height: 0px;
    padding: 0px;
}
QPushButton#winBtn:hover {
    background-color: #1c2230;
}
QPushButton#winBtn:pressed {
    background-color: #252d40;
}
QPushButton#winCloseBtn:hover {
    background-color: #c42b1c;
}
QPushButton#winCloseBtn:pressed {
    background-color: #a62216;
}

QLabel {
    background-color: transparent;
}

/* Sidebar */
QFrame#sidebar {
    background-color: #0d0f14;
    border: none;
    border-right: 1px solid #1e2432;
}

QLabel#brandTitle {
    font-size: 15px;
    font-weight: 700;
    color: #f3f6fc;
}

QLabel#brandSub {
    font-size: 11px;
    color: #7c879e;
    font-weight: 500;
}

QLabel#sidebarHeader {
    font-size: 10px;
    font-weight: 700;
    color: #5e687e;
    letter-spacing: 0.8px;
    padding-left: 4px;
}

QPushButton#deviceCard {
    background-color: #141821;
    border: 1px solid #202736;
    border-radius: 10px;
    padding: 0px;
    text-align: left;
    min-height: 54px;
}
QPushButton#deviceCard:hover {
    background-color: #191f2b;
    border-color: #2f3a52;
}
QPushButton#deviceCard:checked {
    background-color: #18233a;
    border: 1px solid #3c6dd1;
}

QPushButton#deviceSubCard {
    background-color: #12151e;
    border: 1px solid #1d2331;
    border-radius: 8px;
    padding: 0px;
    text-align: left;
    min-height: 34px;
}
QPushButton#deviceSubCard:hover {
    background-color: #181d29;
    border-color: #2e3850;
}
QPushButton#deviceSubCard:checked {
    background-color: #18233a;
    border: 1px solid #3c6dd1;
}

QPushButton#navBtn {
    background-color: transparent;
    color: #9ba5ba;
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 8px 12px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
    min-height: 22px;
}
QPushButton#navBtn:hover {
    background-color: #161b25;
    color: #e6ebf5;
}
QPushButton#navBtn:checked {
    background-color: #1b2842;
    color: #f3f6fc;
    border: 1px solid #29406b;
    font-weight: 600;
}

/* Main surface & cards */
QFrame#card, QGroupBox {
    background-color: #181c26;
    border: 1px solid #242b3b;
    border-radius: 12px;
}

QFrame#subcard {
    background-color: #11141c;
    border: 1px solid #202736;
    border-radius: 10px;
}

QFrame#bezel {
    background-color: #0b0d12;
    border: 1px solid #272f42;
    border-radius: 14px;
}

QFrame#segmented {
    background-color: #0f1219;
    border: 1px solid #222938;
    border-radius: 9px;
}

QFrame#statusStrip {
    background-color: #0d0f14;
    border: none;
    border-top: 1px solid #1e2432;
}

QFrame#card QWidget#transparent,
QWidget#transparent {
    background-color: transparent;
}

QLabel#pageTitle {
    font-size: 20px;
    font-weight: 700;
    color: #f3f6fc;
}

QLabel#title {
    font-size: 17px;
    font-weight: 700;
    color: #f3f6fc;
}

QLabel#sectionTitle {
    font-size: 12px;
    font-weight: 700;
    color: #9ba7bf;
    letter-spacing: 0.3px;
}

QLabel#muted {
    color: #8490a6;
    font-size: 12px;
}

QLabel#badgeOk {
    background-color: #122b22;
    color: #4ade80;
    border: 1px solid #1f543d;
    border-radius: 11px;
    padding: 4px 11px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#badgeOff {
    background-color: #2b181d;
    color: #fb7185;
    border: 1px solid #592632;
    border-radius: 11px;
    padding: 4px 11px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#infoPill {
    background-color: #161b26;
    color: #bcc6da;
    border: 1px solid #262e40;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
}

QLabel#hintPill {
    background-color: #182236;
    color: #91b6ff;
    border: 1px solid #293d63;
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 500;
}

/* Buttons */
QPushButton {
    background-color: #202634;
    color: #e6ebf5;
    border: 1px solid #2e3649;
    border-radius: 8px;
    min-height: 22px;
    padding: 6px 14px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #293142;
    border-color: #3f4a63;
}
QPushButton:pressed {
    background-color: #1c222e;
}
QPushButton:disabled {
    color: #566075;
    background-color: #161a23;
    border-color: #222836;
}

QPushButton#accent {
    background-color: #4f8cff;
    color: #ffffff;
    border: 1px solid #5c95ff;
    font-weight: 600;
    min-height: 24px;
    padding: 6px 18px;
}
QPushButton#accent:hover {
    background-color: #639bff;
    border-color: #70a3ff;
}
QPushButton#accent:pressed {
    background-color: #3b78e8;
}
QPushButton#accent:disabled {
    background-color: #22304c;
    border-color: #283857;
    color: #6e81a6;
}

QPushButton#danger {
    background-color: #3a1a22;
    color: #ff99a8;
    border: 1px solid #5e2734;
}
QPushButton#danger:hover {
    background-color: #4d222c;
}

QPushButton#segBtn {
    background-color: transparent;
    color: #8f9bb3;
    border: 1px solid transparent;
    border-radius: 6px;
    min-height: 20px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 500;
}
QPushButton#segBtn:hover {
    color: #dce3f0;
    background-color: #1a202d;
}
QPushButton#segBtn:checked {
    background-color: #27324a;
    color: #ffffff;
    border: 1px solid #3c5482;
    font-weight: 600;
}

QPushButton#pillToggle {
    background-color: #151922;
    color: #9ba5ba;
    border: 1px solid #283042;
    border-radius: 7px;
    min-height: 20px;
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#pillToggle:hover {
    border-color: #3f4c69;
    color: #e6ebf5;
}
QPushButton#pillToggle:checked {
    background-color: #1d3156;
    color: #8db7ff;
    border-color: #4f8cff;
}

QPushButton:checked {
    background-color: #1d3156;
    color: #8db7ff;
    border-color: #4f8cff;
}

QPushButton#libCard {
    background-color: #181c26;
    border: 1px solid #242b3b;
    border-radius: 10px;
    padding: 0px;
}
QPushButton#libCard:hover {
    background-color: #1f2533;
    border-color: #4f8cff;
}

QPushButton#libDel {
    background-color: rgba(15, 18, 25, 220);
    color: #ff8c9b;
    border: 1px solid #3a232a;
    border-radius: 10px;
    min-height: 0px;
    padding: 0px;
    font-size: 12px;
    font-weight: 700;
}
QPushButton#libDel:hover {
    background-color: #5c222e;
    color: #ffffff;
}

/* Inputs */
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QPlainTextEdit {
    background-color: #10131a;
    color: #e6ebf5;
    border: 1px solid #2a3142;
    border-radius: 8px;
}
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
    min-height: 24px;
    padding: 3px 10px;
}
QPlainTextEdit {
    padding: 8px 10px;
    font-family: "Consolas", "Cascadia Mono", monospace;
    font-size: 12px;
}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover, QLineEdit:hover {
    border-color: #4f8cff;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border: none;
    background: transparent;
}
QComboBox::down-arrow {
    image: url("__ARROW_DOWN__");
    width: 12px;
    height: 8px;
}
QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    width: 20px;
}
QComboBox QAbstractItemView {
    background-color: #181c26;
    color: #e6ebf5;
    border: 1px solid #2f384d;
    border-radius: 6px;
    selection-background-color: #263d68;
    padding: 4px;
}

/* Sliders */
QSlider {
    background: transparent;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #252c3c;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #4f8cff;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #f3f6fc;
    border: 2px solid #4f8cff;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 8px;
}

/* Progress bar */
QProgressBar {
    background-color: #10131a;
    border: 1px solid #262e40;
    border-radius: 7px;
    text-align: center;
    height: 22px;
    font-size: 12px;
    color: #e6ebf5;
}
QProgressBar::chunk {
    background-color: #4f8cff;
    border-radius: 6px;
}

/* Lists */
QListWidget {
    background-color: #181c26;
    border: 1px solid #242b3b;
    border-radius: 12px;
    padding: 6px;
    outline: none;
}
QListWidget::item {
    padding: 8px 12px;
    border-radius: 7px;
    margin: 1px 0px;
    color: #b7c1d6;
}
QListWidget::item:hover {
    background-color: #212838;
    color: #eef2fa;
}
QListWidget::item:selected {
    background-color: #1e3156;
    color: #ffffff;
    font-weight: 600;
}

/* Scrollbars */
QScrollArea {
    border: none;
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #2c3447;
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #3e4963;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
    height: 0px;
}
QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: #2c3447;
    border-radius: 4px;
    min-width: 28px;
}
QScrollBar::handle:horizontal:hover {
    background: #3e4963;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
    width: 0px;
}

QToolTip {
    background-color: #1f2534;
    color: #f3f6fc;
    border: 1px solid #3c4863;
    border-radius: 6px;
    padding: 4px 8px;
    font-size: 12px;
}

QCheckBox, QRadioButton {
    spacing: 8px;
    background: transparent;
}
QCheckBox::indicator, QRadioButton::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid #3d465c;
    background-color: #10131a;
}
QRadioButton::indicator {
    border-radius: 8px;
}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {
    background-color: #4f8cff;
    border-color: #4f8cff;
}
"""
