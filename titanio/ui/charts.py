"""Gráficos lineales (Qt Charts) con estilo metálico."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCharts import (QAreaSeries, QChart, QChartView, QDateTimeAxis, QLineSeries, QScatterSeries,
                              QValueAxis)
from PySide6.QtCore import QDate, QDateTime, QLocale, QMargins, Qt, QTime
from PySide6.QtGui import QBrush, QColor, QFont, QGradient, QLinearGradient, QPainter, QPen

from . import theme


def _ms(d: date) -> float:
    return float(QDateTime(QDate(d.year, d.month, d.day), QTime(12, 0)).toMSecsSinceEpoch())


def _base_chart() -> QChart:
    ch = QChart()
    ch.setBackgroundVisible(False)
    ch.setPlotAreaBackgroundVisible(False)
    ch.legend().hide()
    ch.setMargins(QMargins(0, 4, 4, 0))
    ch.layout().setContentsMargins(0, 0, 0, 0)
    ch.setLocale(QLocale(QLocale.Language.Spanish, QLocale.Country.Chile))
    ch.setLocalizeNumbers(True)
    ch.setAnimationOptions(QChart.AnimationOption.NoAnimation)
    return ch


def _style_axis(axis) -> None:
    f = QFont()
    f.setPixelSize(10)
    axis.setLabelsFont(f)
    axis.setLabelsColor(QColor(theme.TEXT_3))
    axis.setGridLineColor(QColor(theme.GRID))
    axis.setLinePen(QPen(Qt.PenStyle.NoPen))
    axis.setMinorGridLineVisible(False)


def _nice_max(v: float) -> float:
    if v <= 0:
        return 1
    for step in (0.5, 1, 2, 2.5, 5, 10, 20, 25, 50, 100, 200, 250, 500):
        if v <= step * 4:
            return step * 4
    return v * 1.1


class _View(QChartView):
    def __init__(self, chart: QChart):
        super().__init__(chart)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setStyleSheet("background: transparent; border: none;")
        self.setMinimumHeight(220)


class ProgressChart(_View):
    """Ahorro acumulado real (línea cromada con área) vs trayectoria ideal (punteada)."""

    def __init__(self):
        super().__init__(_base_chart())

    def update_data(self, real: list[tuple[date, int]], ideal: list[tuple[date, float]], goal: int) -> None:
        ch = self.chart()
        ch.removeAllSeries()
        for ax in ch.axes():
            ch.removeAxis(ax)
        if not real:
            return
        x0 = real[0][0]
        x1 = max(real[-1][0], x0 + timedelta(days=30))

        upper = QLineSeries()
        lower = QLineSeries()
        for d, v in real:
            upper.append(_ms(d), v / 1e6)
            lower.append(_ms(d), 0)
        area = QAreaSeries(upper, lower)
        # QAreaSeries no se queda con las series: sin esta referencia Python las libera y Qt se cae.
        self._area_lines = (upper, lower)
        g = QLinearGradient(0, 0, 0, 1)
        g.setCoordinateMode(QGradient.CoordinateMode.ObjectBoundingMode)
        g.setColorAt(0, QColor(201, 209, 217, 70))
        g.setColorAt(1, QColor(201, 209, 217, 0))
        area.setBrush(QBrush(g))
        area.setPen(QPen(Qt.PenStyle.NoPen))
        ch.addSeries(area)

        line = QLineSeries()
        for d, v in real:
            line.append(_ms(d), v / 1e6)
        pen = QPen(QColor("#ECEFF2"), 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        line.setPen(pen)
        ch.addSeries(line)

        series = [area, line]
        ideal_max = 0.0
        if len(ideal) == 2:
            (a, va), (b, vb) = ideal
            span = max(1, (b - a).days)
            at_end = va + (vb - va) * min(1.0, (x1 - a).days / span)
            ideal_line = QLineSeries()
            ideal_line.append(_ms(a), va / 1e6)
            ideal_line.append(_ms(x1), at_end / 1e6)
            dp = QPen(QColor(theme.STEEL), 2)
            dp.setStyle(Qt.PenStyle.DashLine)
            ideal_line.setPen(dp)
            ch.addSeries(ideal_line)
            series.append(ideal_line)
            ideal_max = at_end / 1e6

        last = QScatterSeries()
        last.append(_ms(real[-1][0]), real[-1][1] / 1e6)
        last.setMarkerSize(11)
        last.setColor(QColor(theme.BG))
        last.setBorderColor(QColor("#FFFFFF"))
        ch.addSeries(last)
        series.append(last)

        ax = QDateTimeAxis()
        ax.setFormat("d MMM")
        ax.setTickCount(6)
        ax.setRange(QDateTime.fromMSecsSinceEpoch(int(_ms(x0))), QDateTime.fromMSecsSinceEpoch(int(_ms(x1))))
        ay = QValueAxis()
        top = _nice_max(max(max(v for _, v in real) / 1e6, ideal_max) * 1.1)
        ay.setRange(0, top)
        ay.setTickCount(5)
        ay.setLabelFormat("%.1f M")
        for axis in (ax, ay):
            _style_axis(axis)
        ch.addAxis(ax, Qt.AlignmentFlag.AlignBottom)
        ch.addAxis(ay, Qt.AlignmentFlag.AlignLeft)
        for s in series:
            s.attachAxis(ax)
            s.attachAxis(ay)


class DailyChart(_View):
    """Gasto diario (línea plateada) vs límite diario (ámbar punteado); excesos en rojo."""

    def __init__(self):
        super().__init__(_base_chart())

    def update_data(self, history: list[tuple[date, int, float | None]]) -> None:
        ch = self.chart()
        ch.removeAllSeries()
        for ax in ch.axes():
            ch.removeAxis(ax)
        if not history:
            return
        spend, limit, over, today = QLineSeries(), QLineSeries(), QScatterSeries(), QScatterSeries()
        top = 1.0
        for d, s, lim in history:
            spend.append(_ms(d), s / 1e3)
            top = max(top, s / 1e3)
            if lim is not None:
                limit.append(_ms(d), lim / 1e3)
                top = max(top, lim / 1e3)
                if s > lim:
                    over.append(_ms(d), s / 1e3)
        d, s, _ = history[-1]
        today.append(_ms(d), s / 1e3)

        sp = QPen(QColor(theme.SILVER), 2.5)
        sp.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        spend.setPen(sp)
        lp = QPen(QColor(theme.WARN), 2)
        lp.setStyle(Qt.PenStyle.DashLine)
        limit.setPen(lp)
        over.setColor(QColor(theme.DANGER))
        over.setBorderColor(QColor(theme.DANGER))
        over.setMarkerSize(9)
        today.setColor(QColor(theme.BG))
        today.setBorderColor(QColor("#FFFFFF"))
        today.setMarkerSize(9)
        series = [limit, spend, over, today]
        for s in series:
            ch.addSeries(s)

        ax = QDateTimeAxis()
        ax.setFormat("d MMM")
        ax.setTickCount(min(5, max(2, len(history))))
        x0, x1 = history[0][0], history[-1][0]
        if x0 == x1:
            x0 = x1 - timedelta(days=1)
        ax.setRange(QDateTime.fromMSecsSinceEpoch(int(_ms(x0))), QDateTime.fromMSecsSinceEpoch(int(_ms(x1))))
        ay = QValueAxis()
        ay.setRange(0, _nice_max(top * 1.15))
        ay.setTickCount(5)
        ay.setLabelFormat("%.0fk")
        for axis in (ax, ay):
            _style_axis(axis)
        ch.addAxis(ax, Qt.AlignmentFlag.AlignBottom)
        ch.addAxis(ay, Qt.AlignmentFlag.AlignLeft)
        for s in series:
            s.attachAxis(ax)
            s.attachAxis(ay)
