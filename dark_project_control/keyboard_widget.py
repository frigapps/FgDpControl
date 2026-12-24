"""Reusable custom-painted interactive keyboard widget (single or side-by-side KD-87A + Numpad)."""
from __future__ import annotations

from PyQt5.QtCore import QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt5.QtWidgets import QSizePolicy, QWidget

from .layout_kd87a import DeviceSpec, KD87A_SPEC, KeyDef, NUMPAD_SPEC

_PANEL_GAP = 18.0


def _normalize_specs(specs: DeviceSpec | tuple[DeviceSpec, ...]) -> tuple[DeviceSpec, ...]:
    if isinstance(specs, DeviceSpec):
        return (specs,)
    return tuple(specs)


class KeyboardWidget(QWidget):
    key_clicked = pyqtSignal(str, int)    # (dev_id, light_index)
    key_painted = pyqtSignal(str, int)    # (dev_id, light_index)
    paint_finished = pyqtSignal()

    def __init__(
        self,
        specs: DeviceSpec | tuple[DeviceSpec, ...] = (KD87A_SPEC, NUMPAD_SPEC),
        paint_mode: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.specs: tuple[DeviceSpec, ...] = _normalize_specs(specs)
        self.paint_mode = paint_mode
        self._key_colors: dict[tuple[str, int], QColor] = {}
        self._key_badges: dict[tuple[str, int], str] = {}
        self._key_tooltips: dict[tuple[str, int], str] = {}
        self._selected: tuple[str, int] | None = None
        self._hovered: tuple[str, int] | None = None
        self._dragging = False
        self._last_painted: tuple[str, int] | None = None

        self.setMouseTracking(True)
        self.setMinimumSize(460, 220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_specs(self, specs: DeviceSpec | tuple[DeviceSpec, ...]) -> None:
        self.specs = _normalize_specs(specs)
        self._selected = None
        self._hovered = None
        self._dragging = False
        self._last_painted = None
        self.setToolTip("")
        self.update()

    def set_colors(self, colors_by_key: dict[tuple[str, int], list[int] | tuple[int, int, int]]) -> None:
        self._key_colors = {
            (str(dev_id), int(idx)): QColor(int(v[0]), int(v[1]), int(v[2]))
            for (dev_id, idx), v in colors_by_key.items()
            if len(v) >= 3
        }
        self.update()

    def set_key_color(self, dev_id: str, light_index: int, color: QColor) -> None:
        self._key_colors[(str(dev_id), int(light_index))] = QColor(color)
        self.update()

    def set_badges(
        self,
        badges: dict[tuple[str, int], str],
        tooltips: dict[tuple[str, int], str] | None = None,
    ) -> None:
        self._key_badges = {(str(d), int(i)): v for (d, i), v in badges.items() if v}
        self._key_tooltips = {(str(d), int(i)): v for (d, i), v in (tooltips or {}).items() if v}
        self.update()

    def set_selected(self, key: tuple[str, int] | None) -> None:
        self._selected = key
        self.update()

    def _layout_panels(self) -> tuple[list[tuple[DeviceSpec, float, float, float, float]], float, float]:
        """Return ([(spec, panel_x, panel_y, panel_w, panel_h), ...], total_w, total_h)."""
        if len(self.specs) == 1:
            spec = self.specs[0]
            _x0, _y0, w, h = spec.src_bounds
            return [(spec, 0.0, 0.0, float(w), float(h))], float(w), float(h)

        # Side-by-side panels aligned vertically to the tallest chassis.
        max_h = max(float(s.src_bounds[3]) for s in self.specs)
        panels: list[tuple[DeviceSpec, float, float, float, float]] = []
        cursor_x = 0.0
        for i, spec in enumerate(self.specs):
            _x0, _y0, w, _h = spec.src_bounds
            if i > 0:
                cursor_x += _PANEL_GAP
            panels.append((spec, cursor_x, 0.0, float(w), max_h))
            cursor_x += float(w)
        return panels, cursor_x, max_h

    def _transform(self) -> tuple[list[tuple[DeviceSpec, float, float, float, float]], float, float, float]:
        panels, total_w, total_h = self._layout_panels()
        pad = 14.0
        avail_w = max(1.0, self.width() - pad * 2)
        avail_h = max(1.0, self.height() - pad * 2)
        scale = min(avail_w / total_w, avail_h / total_h)
        off_x = (self.width() - total_w * scale) / 2.0
        off_y = (self.height() - total_h * scale) / 2.0
        return panels, scale, off_x, off_y

    def _key_rect(
        self,
        spec: DeviceSpec,
        panel_x: float,
        panel_y: float,
        k: KeyDef,
        scale: float,
        off_x: float,
        off_y: float,
    ) -> QRectF:
        x0, y0, _src_w, _src_h = spec.src_bounds
        x = off_x + (panel_x + (k.x - x0)) * scale
        y = off_y + (panel_y + (k.y - y0)) * scale
        w = k.w * scale
        h = k.h * scale
        return QRectF(x, y, w, h)

    def _hit_test(self, pos) -> tuple[DeviceSpec, KeyDef] | None:
        panels, scale, off_x, off_y = self._transform()
        for spec, px, py, _pw, _ph in panels:
            for k in spec.keys:
                if self._key_rect(spec, px, py, k, scale, off_x, off_y).contains(pos):
                    return spec, k
        return None

    def mouseMoveEvent(self, event) -> None:
        hit = self._hit_test(event.pos())
        new_hover = (hit[0].id, hit[1].light_index) if hit else None
        if new_hover != self._hovered:
            self._hovered = new_hover
            if hit:
                spec, k = hit
                key_id = (spec.id, k.light_index)
                tip = self._key_tooltips.get(key_id, "")
                label = f"{k.name} ({spec.name})" if len(self.specs) > 1 else k.name
                self.setToolTip(f"{label} → {tip}" if tip else label)
            else:
                self.setToolTip("")
            self.update()
        if self.paint_mode and self._dragging and hit:
            key_id = (hit[0].id, hit[1].light_index)
            if key_id != self._last_painted:
                self._last_painted = key_id
                self.key_painted.emit(key_id[0], key_id[1])

    def leaveEvent(self, event) -> None:
        self._hovered = None
        self.setToolTip("")
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            return
        hit = self._hit_test(event.pos())
        if not hit:
            return
        key_id = (hit[0].id, hit[1].light_index)
        if self.paint_mode:
            self._dragging = True
            self._last_painted = key_id
            self.key_painted.emit(key_id[0], key_id[1])
        else:
            self._selected = key_id
            self.update()
            self.key_clicked.emit(key_id[0], key_id[1])

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self._last_painted = None
            self.paint_finished.emit()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)

        panels, scale, off_x, off_y = self._transform()

        base_pt = max(6, min(12, int(round(8.1 * scale))))
        small_pt = max(5, min(9, int(round(6.5 * scale))))
        badge_pt = max(5, min(10, int(round(6.7 * scale))))
        base_font = QFont("Segoe UI", base_pt, QFont.DemiBold)
        top_font = QFont("Segoe UI", small_pt, QFont.Medium)
        badge_font = QFont("Segoe UI", badge_pt, QFont.Bold)
        cap_radius = max(3.5, min(8.0, 5.0 * scale))

        for spec, px, py, pw, ph in panels:
            x0, y0, _src_w, _src_h = spec.src_bounds
            body = QRectF(off_x + px * scale, off_y + py * scale, pw * scale, ph * scale)

            # Subtle chassis shadow + sculpted body
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 75))
            p.drawRoundedRect(body.adjusted(0, 4, 0, 5), 14, 14)

            body_grad = QLinearGradient(body.topLeft(), body.bottomLeft())
            body_grad.setColorAt(0.0, QColor("#151923"))
            body_grad.setColorAt(1.0, QColor("#0d0f15"))
            p.setPen(QPen(QColor("#2c3448"), 1.5))
            p.setBrush(QBrush(body_grad))
            p.drawRoundedRect(body, 14, 14)

            # Inner bezel rim
            p.setPen(QPen(QColor(255, 255, 255, 14), 1.0))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(body.adjusted(2, 2, -2, -2), 12, 12)

            # Decorative TFT screen bezel on KD-87A
            if spec.has_tft:
                scr = QRectF(
                    off_x + (px + (646 - x0)) * scale,
                    off_y + (py + (23 - y0)) * scale,
                    110 * scale,
                    40 * scale,
                )
                scr_grad = QLinearGradient(scr.topLeft(), scr.bottomRight())
                scr_grad.setColorAt(0.0, QColor("#12192a"))
                scr_grad.setColorAt(1.0, QColor("#07090e"))
                p.setPen(QPen(QColor("#33415e"), 1.1))
                p.setBrush(QBrush(scr_grad))
                p.drawRoundedRect(scr, 6, 6)
                p.setPen(QColor("#6982b0"))
                f_scr = QFont("Segoe UI", max(7, int(8 * scale)), QFont.DemiBold)
                p.setFont(f_scr)
                p.drawText(scr, Qt.AlignCenter, "TFT")

            for k in spec.keys:
                key_id = (spec.id, k.light_index)
                rect = self._key_rect(spec, px, py, k, scale, off_x, off_y)
                col = self._key_colors.get(key_id)
                badge = self._key_badges.get(key_id, "")
                is_lit = (
                    self.paint_mode
                    and col is not None
                    and (col.red() > 8 or col.green() > 8 or col.blue() > 8)
                )

                if is_lit and col is not None:
                    glow = QColor(col)
                    glow.setAlpha(95)
                    p.setPen(Qt.NoPen)
                    p.setBrush(glow)
                    p.drawRoundedRect(rect.adjusted(-2.0, -1.5, 2.0, 2.4), cap_radius + 2, cap_radius + 2)

                if self.paint_mode and col is not None:
                    lum = 0.299 * col.red() + 0.587 * col.green() + 0.114 * col.blue()
                    fill = QColor(col)
                    skirt = fill.darker(155)
                    text_color = QColor("#0d0f14") if lum > 150 else QColor("#f4f6fb")
                elif badge:
                    fill = QColor("#1f3052")
                    skirt = QColor("#131d33")
                    text_color = QColor("#cfd8ea")
                else:
                    fill = QColor("#232937")
                    skirt = QColor("#161a24")
                    text_color = QColor("#e6ebf5")

                if key_id == self._hovered:
                    fill = fill.lighter(118)

                p.setPen(Qt.NoPen)
                p.setBrush(skirt)
                p.drawRoundedRect(rect.adjusted(0, 1.5, 0, 1.5), cap_radius, cap_radius)

                top_rect = rect.adjusted(0, 0, 0, -1.5)
                if key_id == self._selected:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(79, 140, 255, 65))
                    p.drawRoundedRect(rect.adjusted(-2.4, -2.4, 2.4, 2.4), cap_radius + 2, cap_radius + 2)
                    pen = QPen(QColor("#6ea8ff"), 2.1)
                elif badge and not self.paint_mode:
                    pen = QPen(QColor("#4f8cff"), 1.35)
                elif key_id == self._hovered:
                    pen = QPen(QColor("#78a8ff"), 1.4)
                else:
                    pen = QPen(QColor("#394257") if not is_lit else QColor(255, 255, 255, 70), 1.0)

                p.setPen(pen)
                p.setBrush(fill)
                p.drawRoundedRect(top_rect, cap_radius, cap_radius)

                if not is_lit:
                    p.setPen(QPen(QColor(255, 255, 255, 26), 1.0))
                    p.drawLine(
                        int(top_rect.left() + cap_radius),
                        int(top_rect.top() + 1),
                        int(top_rect.right() - cap_radius),
                        int(top_rect.top() + 1),
                    )

                if badge and not self.paint_mode:
                    lbl_rect = QRectF(top_rect.x(), top_rect.y() + 1, top_rect.width(), top_rect.height() * 0.46)
                    bdg_rect = QRectF(
                        top_rect.x() + 1,
                        top_rect.y() + top_rect.height() * 0.44,
                        top_rect.width() - 2,
                        top_rect.height() * 0.5,
                    )
                    p.setFont(top_font)
                    p.setPen(QColor("#a3b3cf"))
                    p.drawText(lbl_rect, Qt.AlignCenter, k.name)
                    p.setFont(badge_font)
                    p.setPen(QColor("#8cb9ff"))
                    p.drawText(bdg_rect, Qt.AlignCenter, badge)
                else:
                    p.setFont(base_font)
                    p.setPen(text_color)
                    label = k.name if len(k.name) <= 5 or top_rect.width() > 44 else k.name[:4]
                    p.drawText(top_rect, Qt.AlignCenter, label)
