"""Spotify-style integrated dark titlebar with native Windows 11 frameless frame."""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

from PyQt5.QtCore import QEvent, QPoint, QSize, Qt
from PyQt5.QtGui import QCursor
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
)

from .widgets import make_icon, render_app_icon_pixmap

# Win32 constants
_GWL_STYLE = -16
_WS_CAPTION = 0x00C00000
_WS_THICKFRAME = 0x00040000
_WS_MINIMIZEBOX = 0x00020000
_WS_MAXIMIZEBOX = 0x00010000
_WS_SYSMENU = 0x00080000

_SWP_NOMOVE = 0x0002
_SWP_NOSIZE = 0x0001
_SWP_NOZORDER = 0x0004
_SWP_FRAMECHANGED = 0x0020

_WM_NCCALCSIZE = 0x0083
_WM_NCHITTEST = 0x0084

_HTCAPTION = 2
_HTLEFT = 10
_HTRIGHT = 11
_HTTOP = 12
_HTTOPLEFT = 13
_HTTOPRIGHT = 14
_HTBOTTOM = 15
_HTBOTTOMLEFT = 16
_HTBOTTOMRIGHT = 17

_MONITOR_DEFAULTTONEAREST = 0x00000002
_ABM_GETSTATE = 0x00000004
_ABS_AUTOHIDE = 0x00000001

_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_WINDOW_CORNER_PREFERENCE = 33
_DWMWA_BORDER_COLOR = 34
_DWMWCP_ROUND = 2
_BORDER_COLORREF_DARK = 0x0032241E  # BGR for #1e2432


class _MARGINS(ctypes.Structure):
    _fields_ = [
        ("cxLeftWidth", ctypes.c_int),
        ("cxRightWidth", ctypes.c_int),
        ("cyTopHeight", ctypes.c_int),
        ("cyBottomHeight", ctypes.c_int),
    ]


class _NCCALCSIZE_PARAMS(ctypes.Structure):
    _fields_ = [
        ("rgrc", wintypes.RECT * 3),
        ("lppos", ctypes.c_void_p),
    ]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


class _APPBARDATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uCallbackMessage", wintypes.UINT),
        ("uEdge", wintypes.UINT),
        ("rc", wintypes.RECT),
        ("lParam", ctypes.c_ssize_t),
    ]


class TitleBar(QFrame):
    """Flat dark integrated header bar with app icon, title, and window controls."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("titleBar")
        self.setFixedHeight(38)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 0, 0)
        lay.setSpacing(9)
        lay.setAlignment(Qt.AlignVCenter)

        ico_pix = render_app_icon_pixmap(44)
        ico_pix.setDevicePixelRatio(2.0)
        self.icon_lbl = QLabel()
        self.icon_lbl.setPixmap(ico_pix)
        self.icon_lbl.setFixedSize(22, 22)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lay.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        self.title_lbl = QLabel("FG Dark Project Control")
        self.title_lbl.setObjectName("titleBarText")
        self.title_lbl.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lay.addWidget(self.title_lbl, 0, Qt.AlignVCenter)

        lay.addStretch(1)

        self.min_btn = QPushButton()
        self.min_btn.setObjectName("winBtn")
        self.min_btn.setFixedSize(46, 38)
        self.min_btn.setFocusPolicy(Qt.NoFocus)
        self.min_btn.setIcon(make_icon("win_min", "#cbd5e1", 12))
        self.min_btn.setIconSize(QSize(12, 12))
        self.min_btn.setToolTip("Свернуть")

        self.max_btn = QPushButton()
        self.max_btn.setObjectName("winBtn")
        self.max_btn.setFixedSize(46, 38)
        self.max_btn.setFocusPolicy(Qt.NoFocus)
        self.max_btn.setIcon(make_icon("win_max", "#cbd5e1", 12))
        self.max_btn.setIconSize(QSize(12, 12))
        self.max_btn.setToolTip("Развернуть")

        self.close_btn = QPushButton()
        self.close_btn.setObjectName("winCloseBtn")
        self.close_btn.setFixedSize(46, 38)
        self.close_btn.setFocusPolicy(Qt.NoFocus)
        self.close_btn.setIcon(make_icon("win_close", "#cbd5e1", 12))
        self.close_btn.setIconSize(QSize(12, 12))
        self.close_btn.setToolTip("Закрыть")

        lay.addWidget(self.min_btn)
        lay.addWidget(self.max_btn)
        lay.addWidget(self.close_btn)

    def set_title(self, text: str) -> None:
        self.title_lbl.setText(text)

    def set_maximized(self, maximized: bool) -> None:
        if maximized:
            self.max_btn.setIcon(make_icon("win_restore", "#cbd5e1", 12))
            self.max_btn.setToolTip("Восстановить")
        else:
            self.max_btn.setIcon(make_icon("win_max", "#cbd5e1", 12))
            self.max_btn.setToolTip("Развернуть")

    def is_draggable_at(self, local_pos: QPoint) -> bool:
        if not self.rect().contains(local_pos):
            return False
        for btn in (self.min_btn, self.max_btn, self.close_btn):
            if btn.geometry().contains(local_pos):
                return False
        return True


def _is_real_windows_qpa() -> bool:
    if sys.platform != "win32":
        return False
    app = QApplication.instance()
    return app is not None and app.platformName().lower() == "windows"


class _Win32Api:
    """64-bit-safe lazy ctypes bindings for Win32/DWM frameless support."""

    _ready = False
    user32 = None
    dwmapi = None
    shell32 = None
    get_window_long_ptr = None
    set_window_long_ptr = None

    @classmethod
    def ensure(cls) -> None:
        if cls._ready:
            return
        cls.user32 = ctypes.windll.user32
        cls.dwmapi = ctypes.windll.dwmapi
        cls.shell32 = ctypes.windll.shell32

        if ctypes.sizeof(ctypes.c_void_p) == 8:
            cls.get_window_long_ptr = cls.user32.GetWindowLongPtrW
            cls.set_window_long_ptr = cls.user32.SetWindowLongPtrW
        else:
            cls.get_window_long_ptr = cls.user32.GetWindowLongW
            cls.set_window_long_ptr = cls.user32.SetWindowLongW

        cls.get_window_long_ptr.argtypes = [wintypes.HWND, ctypes.c_int]
        cls.get_window_long_ptr.restype = ctypes.c_ssize_t
        cls.set_window_long_ptr.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        cls.set_window_long_ptr.restype = ctypes.c_ssize_t

        cls.user32.SetWindowPos.argtypes = [
            wintypes.HWND,
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        ]
        cls.user32.SetWindowPos.restype = wintypes.BOOL

        cls.user32.IsZoomed.argtypes = [wintypes.HWND]
        cls.user32.IsZoomed.restype = wintypes.BOOL

        cls.user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        cls.user32.GetWindowRect.restype = wintypes.BOOL

        cls.user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        cls.user32.MonitorFromWindow.restype = wintypes.HMONITOR

        cls.user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MONITORINFO)]
        cls.user32.GetMonitorInfoW.restype = wintypes.BOOL

        cls.dwmapi.DwmSetWindowAttribute.argtypes = [
            wintypes.HWND,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        cls.dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long

        cls.dwmapi.DwmExtendFrameIntoClientArea.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(_MARGINS),
        ]
        cls.dwmapi.DwmExtendFrameIntoClientArea.restype = ctypes.c_long

        cls.shell32.SHAppBarMessage.argtypes = [wintypes.DWORD, ctypes.POINTER(_APPBARDATA)]
        cls.shell32.SHAppBarMessage.restype = ctypes.c_size_t

        cls._ready = True


class FramelessMainWindow(QMainWindow):
    """QMainWindow with integrated TitleBar and native Windows 11 snap/shadow/resize."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint)
        self._native_frame_applied = False

        self.title_bar = TitleBar(self)
        self.title_bar.min_btn.clicked.connect(self.showMinimized)
        self.title_bar.max_btn.clicked.connect(self._toggle_maximize)
        self.title_bar.close_btn.clicked.connect(self.close)

    def _toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def setWindowTitle(self, title: str) -> None:
        super().setWindowTitle(title)
        if hasattr(self, "title_bar"):
            self.title_bar.set_title(title)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._native_frame_applied and _is_real_windows_qpa():
            self._native_frame_applied = True
            self._apply_native_frame()

    def _apply_native_frame(self) -> None:
        try:
            _Win32Api.ensure()
            hwnd = int(self.winId())
            style = _Win32Api.get_window_long_ptr(hwnd, _GWL_STYLE)
            needed = _WS_CAPTION | _WS_THICKFRAME | _WS_MINIMIZEBOX | _WS_MAXIMIZEBOX | _WS_SYSMENU
            _Win32Api.set_window_long_ptr(hwnd, _GWL_STYLE, style | needed)

            try:
                dark = ctypes.c_int(1)
                _Win32Api.dwmapi.DwmSetWindowAttribute(
                    hwnd, _DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(dark), ctypes.sizeof(dark)
                )
            except Exception:
                pass

            try:
                pref = ctypes.c_int(_DWMWCP_ROUND)
                _Win32Api.dwmapi.DwmSetWindowAttribute(
                    hwnd, _DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(pref), ctypes.sizeof(pref)
                )
            except Exception:
                pass

            try:
                border_col = ctypes.c_uint32(_BORDER_COLORREF_DARK)
                _Win32Api.dwmapi.DwmSetWindowAttribute(
                    hwnd, _DWMWA_BORDER_COLOR, ctypes.byref(border_col), ctypes.sizeof(border_col)
                )
            except Exception:
                pass

            try:
                margins = _MARGINS(0, 0, 0, 1)
                _Win32Api.dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
            except Exception:
                pass

            _Win32Api.user32.SetWindowPos(
                hwnd, 0, 0, 0, 0, 0, _SWP_NOMOVE | _SWP_NOSIZE | _SWP_NOZORDER | _SWP_FRAMECHANGED
            )
        except Exception:
            pass

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.WindowStateChange and hasattr(self, "title_bar"):
            self.title_bar.set_maximized(self.isMaximized())
        super().changeEvent(event)

    def nativeEvent(self, eventType, message):
        if eventType == b"windows_generic_MSG" and _is_real_windows_qpa():
            try:
                _Win32Api.ensure()
                msg = wintypes.MSG.from_address(int(message))
                hwnd = msg.hWnd

                if msg.message == _WM_NCCALCSIZE:
                    if msg.wParam:
                        if _Win32Api.user32.IsZoomed(hwnd):
                            params = _NCCALCSIZE_PARAMS.from_address(msg.lParam)
                            mon = _Win32Api.user32.MonitorFromWindow(hwnd, _MONITOR_DEFAULTTONEAREST)
                            mi = _MONITORINFO()
                            mi.cbSize = ctypes.sizeof(_MONITORINFO)
                            if _Win32Api.user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
                                rc = mi.rcWork
                                abd = _APPBARDATA()
                                abd.cbSize = ctypes.sizeof(_APPBARDATA)
                                state = _Win32Api.shell32.SHAppBarMessage(_ABM_GETSTATE, ctypes.byref(abd))
                                bottom = rc.bottom - 1 if (state & _ABS_AUTOHIDE) else rc.bottom
                                params.rgrc[0].left = rc.left
                                params.rgrc[0].top = rc.top
                                params.rgrc[0].right = rc.right
                                params.rgrc[0].bottom = bottom
                        return True, 0
                    return True, 0

                if msg.message == _WM_NCHITTEST:
                    x = ctypes.c_short(msg.lParam & 0xFFFF).value
                    y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value

                    if not _Win32Api.user32.IsZoomed(hwnd):
                        rect = wintypes.RECT()
                        if _Win32Api.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                            border = max(6, int(round(6 * self.devicePixelRatioF())))
                            on_left = rect.left <= x < rect.left + border
                            on_right = rect.right - border <= x <= rect.right
                            on_top = rect.top <= y < rect.top + border
                            on_bottom = rect.bottom - border <= y <= rect.bottom

                            if on_top and on_left:
                                return True, _HTTOPLEFT
                            if on_top and on_right:
                                return True, _HTTOPRIGHT
                            if on_bottom and on_left:
                                return True, _HTBOTTOMLEFT
                            if on_bottom and on_right:
                                return True, _HTBOTTOMRIGHT
                            if on_left:
                                return True, _HTLEFT
                            if on_right:
                                return True, _HTRIGHT
                            if on_top:
                                return True, _HTTOP
                            if on_bottom:
                                return True, _HTBOTTOM

                    local_pos = self.title_bar.mapFromGlobal(QCursor.pos())
                    if self.title_bar.is_draggable_at(local_pos):
                        return True, _HTCAPTION
                    return False, 0
            except Exception:
                return super().nativeEvent(eventType, message)
        return super().nativeEvent(eventType, message)
