"""Componentes visuales reutilizables."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QProgressBar, QSizePolicy, QTableWidget,
                               QTableWidgetItem, QAbstractItemView, QHeaderView, QVBoxLayout, QWidget)

from . import theme


def heading_font(size: int, weight: QFont.Weight = QFont.Weight.Bold) -> QFont:
    f = QFont(theme.HEADING_FAMILY)
    f.setPixelSize(size)
    f.setWeight(weight)
    return f


def label(text: str = "", name: str | None = None, wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb


def eyebrow(text: str, color: str = theme.TEXT_2, size: int = 11, spacing: float = 1.6) -> QLabel:
    lb = QLabel(text.upper())
    f = lb.font()
    f.setPixelSize(size)
    f.setWeight(QFont.Weight.DemiBold)
    f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    lb.setFont(f)
    lb.setStyleSheet(f"color: {color};")
    return lb


class ChromeLabel(QWidget):
    """Texto con degradé de cromo plateado."""

    def __init__(self, text: str = "", size: int = 40, weight: QFont.Weight = QFont.Weight.Bold,
                 spacing: float = 0.0, parent: QWidget | None = None):
        super().__init__(parent)
        self._font = heading_font(size, weight)
        if spacing:
            self._font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
        self._text = text
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self._update_size()

    def setText(self, text: str) -> None:
        self._text = text
        self._update_size()
        self.update()

    def text(self) -> str:
        return self._text

    def _update_size(self) -> None:
        fm = QFontMetrics(self._font)
        self.setMinimumHeight(fm.height() + 2)
        self.setMinimumWidth(min(fm.horizontalAdvance(self._text) + 4, 260))
        self.updateGeometry()

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self._font)
        return QSize(fm.horizontalAdvance(self._text) + 4, fm.height() + 2)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fm = QFontMetrics(self._font)
        text = fm.elidedText(self._text, Qt.TextElideMode.ElideRight, self.width() - 2)
        path = QPainterPath()
        path.addText(QPointF(1, fm.ascent() + 1), self._font, text)
        g = QLinearGradient(0, 0, 0, fm.height())
        g.setColorAt(0.0, QColor("#F5F7F9"))
        g.setColorAt(0.55, QColor("#C9CFD6"))
        g.setColorAt(1.0, QColor("#8E979F"))
        p.fillPath(path, g)


class Panel(QFrame):
    """Panel de acero: degradé, borde y brillo superior."""

    def __init__(self, parent: QWidget | None = None, radius: int = 14):
        super().__init__(parent)
        self._state = ""
        self._radius = radius
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def set_state(self, state: str) -> None:
        if state != self._state:
            self._state = state
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor(theme.PANEL_TOP))
        g.setColorAt(1, QColor(theme.PANEL_BOTTOM))
        path = QPainterPath()
        path.addRoundedRect(r, self._radius, self._radius)
        p.fillPath(path, g)
        p.setPen(QPen(QColor(theme.STATE_BORDER.get(self._state, theme.BORDER)), 1))
        p.drawPath(path)
        p.setPen(QPen(QColor(255, 255, 255, 16), 1))
        p.drawLine(QPointF(self._radius, 1.5), QPointF(self.width() - self._radius, 1.5))


class BrushedPanel(QWidget):
    """Fondo de acero cepillado para la barra lateral."""

    def paintEvent(self, _):
        p = QPainter(self)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor("#1B1F24"))
        g.setColorAt(1, QColor("#111418"))
        p.fillRect(self.rect(), g)
        p.setPen(QPen(QColor(255, 255, 255, 5), 1))
        for x in range(0, self.width(), 3):
            p.drawLine(x, 0, x, self.height())
        p.setPen(QPen(QColor("#23272D"), 1))
        p.drawLine(self.width() - 1, 0, self.width() - 1, self.height())


def paint_logo(p: QPainter, size: float) -> None:
    """Hexágono cromado con una T: el logo de Titanio."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 30
    g = QLinearGradient(0, 0, size, size)
    g.setColorAt(0, QColor("#F5F7F9"))
    g.setColorAt(0.5, QColor("#9AA3AD"))
    g.setColorAt(1, QColor("#E3E8ED"))
    pen = QPen(g, 2 * s)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    hexagon = [QPointF(15 * s, 2 * s), QPointF(27 * s, 9 * s), QPointF(27 * s, 21 * s),
               QPointF(15 * s, 28 * s), QPointF(3 * s, 21 * s), QPointF(3 * s, 9 * s)]
    p.drawPolygon(hexagon)
    p.drawLine(QPointF(9 * s, 11 * s), QPointF(21 * s, 11 * s))
    p.drawLine(QPointF(15 * s, 11 * s), QPointF(15 * s, 22 * s))


class LogoMark(QWidget):
    def __init__(self, size: int = 30, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, _):
        p = QPainter(self)
        paint_logo(p, self.width())


def metric_bar(big: bool = False) -> QProgressBar:
    bar = QProgressBar()
    bar.setRange(0, 1000)
    bar.setTextVisible(False)
    if big:
        bar.setObjectName("Big")
    return bar


def set_bar(bar: QProgressBar, ratio: float, state: str = "") -> None:
    bar.setValue(int(max(0.0, min(1.0, ratio)) * 1000))
    theme.repolish(bar, state)


class KpiCard(Panel):
    def __init__(self, title: str, with_bar: bool = True, parent: QWidget | None = None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(eyebrow(title))
        top.addStretch(1)
        self.badge = label("", "Badge")
        self.badge.hide()
        top.addWidget(self.badge)
        lay.addLayout(top)
        self.value = label("—", "Value")
        lay.addWidget(self.value)
        self.bar = metric_bar() if with_bar else None
        if self.bar:
            lay.addWidget(self.bar)
        self.caption = label("", "Caption", wrap=True)
        lay.addWidget(self.caption)
        lay.addStretch(1)
        self.setMinimumHeight(132)

    def set_badge(self, text: str | None, state: str = "") -> None:
        if not text:
            self.badge.hide()
            return
        self.badge.setText(text)
        theme.repolish(self.badge, state)
        self.badge.show()


def icon(kind: str, color: str = theme.TEXT_2, size: int = 18) -> QIcon:
    """Íconos de trazo dibujados a mano (sin emojis ni archivos)."""
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    k = size / 24
    p.scale(k, k)
    if kind == "panel":
        for r in ((3, 3, 7, 9), (14, 3, 7, 5), (14, 12, 7, 9), (3, 16, 7, 5)):
            p.drawRoundedRect(QRectF(*r), 1.5, 1.5)
    elif kind == "gastos":
        for y, w in ((7, 16), (12, 16), (17, 10)):
            p.drawLine(QPointF(4, y), QPointF(4 + w, y))
    elif kind == "ingresos":
        p.drawLine(QPointF(12, 19), QPointF(12, 5))
        p.drawPolyline([QPointF(6, 11), QPointF(12, 5), QPointF(18, 11)])
    elif kind == "objetivo":
        for r in (8, 4):
            p.drawEllipse(QPointF(12, 12), r, r)
        p.drawPoint(QPointF(12, 12))
    elif kind == "ajustes":
        p.drawEllipse(QPointF(12, 12), 3, 3)
        for a, b in (((12, 2), (12, 5)), ((12, 19), (12, 22)), ((2, 12), (5, 12)), ((19, 12), (22, 12)),
                     ((4.9, 4.9), (7, 7)), ((17, 17), (19.1, 19.1)), ((4.9, 19.1), (7, 17)), ((17, 7), (19.1, 4.9))):
            p.drawLine(QPointF(*a), QPointF(*b))
    elif kind == "sync":
        path = QPainterPath()
        path.arcMoveTo(QRectF(4, 4, 16, 16), 30)
        path.arcTo(QRectF(4, 4, 16, 16), 30, 300)
        p.drawPath(path)
        p.drawPolyline([QPointF(20, 4), QPointF(20, 9), QPointF(15, 9)])
    p.end()
    return QIcon(pm)


class DataTable(QTableWidget):
    """Tabla de solo lectura con el estilo de la app."""

    def __init__(self, headers: list[str], stretch_col: int = 1, parent: QWidget | None = None):
        super().__init__(0, len(headers), parent)
        self.setHorizontalHeaderLabels([h.upper() for h in headers])
        self.verticalHeader().hide()
        self.setShowGrid(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.verticalHeader().setDefaultSectionSize(40)
        h = self.horizontalHeader()
        h.setHighlightSections(False)
        h.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(stretch_col, QHeaderView.ResizeMode.Stretch)
        h.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

    def set_rows(self, rows: list[list[tuple[str, dict]]]) -> None:
        """rows: lista de celdas (texto, opciones: color, align='right', bold, data)."""
        self.setRowCount(len(rows))
        for r, cells in enumerate(rows):
            for c, (text, opts) in enumerate(cells):
                it = QTableWidgetItem(text)
                if opts.get("color"):
                    it.setForeground(QColor(opts["color"]))
                if opts.get("align") == "right":
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if opts.get("bold"):
                    f = it.font()
                    f.setWeight(QFont.Weight.Medium)
                    it.setFont(f)
                if "data" in opts:
                    it.setData(Qt.ItemDataRole.UserRole, opts["data"])
                self.setItem(r, c, it)
        if getattr(self, "_fit", False):
            self.setFixedHeight(self.horizontalHeader().sizeHint().height() + 40 * max(len(rows), 1) + 4)

    def fit_to_rows(self, on: bool = True) -> None:
        self._fit = on
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff if on else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
