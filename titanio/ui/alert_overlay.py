"""Alerta a pantalla completa: insistente a propósito.

- Ventana sin bordes, siempre encima y a pantalla completa, con viñeta que pulsa y franjas de advertencia.
- Alarma en bucle, el ícono rebota en el Dock y la ventana vuelve al frente cada pocos segundos.
- Solo se cierra escribiendo ENTIENDO (Esc y Cmd+W no la cierran).
- Al 100%: además, aviso por voz que se repite.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QEasingCurve, QPointF, QProcess, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QGuiApplication, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget

from .. import alerts as alert_rules
from ..alerts import Alert
from ..money import clp
from . import theme
from .widgets import ChromeLabel, eyebrow, label, metric_bar, set_bar

CONFIRM_WORD = "ENTIENDO"


class _Icon(QWidget):
    def __init__(self, color: str):
        super().__init__()
        self.color = QColor(color)
        self.setFixedSize(76, 76)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QColor(self.color)
        c.setAlpha(36)
        p.setBrush(c)
        p.setPen(QPen(self.color, 2))
        p.drawEllipse(QRectF(2, 2, 72, 72))
        pen = QPen(self.color, 3)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(38, 20)
        path.lineTo(56, 52)
        path.lineTo(20, 52)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(38, 31), QPointF(38, 41))
        p.drawPoint(QPointF(38, 46.5))


class AlertOverlay(QWidget):
    acknowledged = Signal(list)

    def __init__(self, voice: bool = True, goal_name: str = "tu objetivo"):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setWindowTitle("Titanio · Alerta de límite")
        self.voice = voice
        self.goal_name = goal_name
        self.alerts: list[Alert] = []
        self.level = 80
        self.color = QColor(theme.WARN)
        self._glow = 0.4
        self._can_close = False

        self.anim = QVariantAnimation(self)
        self.anim.setStartValue(0.25)
        self.anim.setKeyValueAt(0.5, 1.0)
        self.anim.setEndValue(0.25)
        self.anim.setDuration(1400)
        self.anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.anim.setLoopCount(-1)
        self.anim.valueChanged.connect(self._on_glow)

        self.sound_timer = QTimer(self, interval=1600)
        self.sound_timer.timeout.connect(self._play_sound)
        self.front_timer = QTimer(self, interval=2500)
        self.front_timer.timeout.connect(self._to_front)
        self.voice_timer = QTimer(self, interval=45000)
        self.voice_timer.timeout.connect(self._speak)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.card = QWidget()
        self.card.setFixedWidth(660)
        self.card.setObjectName("AlertCard")
        cl = QVBoxLayout(self.card)
        cl.setContentsMargins(44, 40, 44, 34)
        cl.setSpacing(16)
        cl.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.icon = _Icon(theme.WARN)
        cl.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignHCenter)
        self.eyebrow = eyebrow("", theme.WARN, 13)
        self.eyebrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cl.addWidget(self.eyebrow)
        self.pct = ChromeLabel("80%", 96)
        cl.addWidget(self.pct, 0, Qt.AlignmentFlag.AlignHCenter)
        self.spent = label("", "Body")
        self.spent.setStyleSheet("font-size: 20px; color: #E8ECF0;")
        self.spent.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cl.addWidget(self.spent)
        self.bar = metric_bar(big=True)
        cl.addWidget(self.bar)
        self.message = label("", "Body", wrap=True)
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setStyleSheet("font-size: 16px; color: #C9D1D9;")
        cl.addWidget(self.message)
        self.other = label("", "Caption", wrap=True)
        self.other.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cl.addWidget(self.other)
        cl.addSpacing(4)
        cl.addWidget(label(f"Para cerrar esta alerta escribe <b style='color:#F2F5F8'>{CONFIRM_WORD}</b>", "Caption"))
        ir = QHBoxLayout()
        ir.setSpacing(10)
        self.input = QLineEdit()
        self.input.setPlaceholderText(CONFIRM_WORD)
        self.input.setStyleSheet("min-height: 48px; font-size: 16px; font-weight: 600; letter-spacing: 2px;")
        self.input.textChanged.connect(self._check)
        self.input.returnPressed.connect(self._confirm)
        self.btn = QPushButton("Cerrar alerta")
        self.btn.setObjectName("Primary")
        self.btn.setMinimumHeight(48)
        self.btn.setEnabled(False)
        self.btn.clicked.connect(self._confirm)
        ir.addWidget(self.input, 1)
        ir.addWidget(self.btn)
        cl.addLayout(ir)
        self.footer = label("", "Muted")
        self.footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cl.addWidget(self.footer)
        row.addWidget(self.card)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addStretch(1)

    # --- datos -----------------------------------------------------------
    def show_alerts(self, alerts: list[Alert], goal_name: str | None = None, voice: bool | None = None) -> None:
        if not alerts:
            return
        if goal_name:
            self.goal_name = goal_name
        if voice is not None:
            self.voice = voice
        self.alerts = sorted(alerts, key=lambda a: (a.level, a.ratio), reverse=True)
        worst = self.alerts[0]
        self.level = worst.level
        self.color = QColor(theme.DANGER if worst.level >= 100 else theme.WARN)
        self.icon.color = self.color
        self.eyebrow.setStyleSheet(f"color: {self.color.name()};")
        self.eyebrow.setText((f"Límite {worst.label} superado" if worst.level >= 100
                              else f"Estás llegando a tu límite {worst.label}").upper())
        self.pct.setText(f"{round(min(worst.ratio, 9.99) * 100)}%")
        self.spent.setText(f"{clp(worst.spent)} gastados de {clp(worst.limit)}")
        set_bar(self.bar, worst.ratio, "danger" if worst.level >= 100 else "warn")
        goal = f"<b style='color:#F2F5F8'>{self.goal_name}</b>"
        if worst.level >= 100:
            self.message.setText(f"Te pasaste por {clp(-worst.remaining)}. Ese monto se descuenta de los próximos días "
                                 f"y te aleja de {goal}.")
        else:
            self.message.setText(f"Te quedan solo {clp(worst.remaining)}. Cada peso extra te aleja de {goal}.")
        rest = [a for a in self.alerts[1:]]
        self.other.setText(" · ".join(f"Límite {a.label}: {round(min(a.ratio, 9.99) * 100)}% "
                                      f"({clp(a.spent)} de {clp(a.limit)})" for a in rest))
        self.other.setVisible(bool(rest))
        self.footer.setText("Alarma en bucle · notificación de macOS · el ícono rebota en el Dock"
                            + (" · aviso por voz" if worst.level >= 100 and self.voice else ""))
        self.input.clear()
        self._can_close = False
        self._present()

    # --- presentación ----------------------------------------------------
    def _present(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen:
            self.setGeometry(screen.geometry())
        self.showFullScreen()
        self._to_front()
        self.input.setFocus()
        if self.anim.state() != QVariantAnimation.State.Running:
            self.anim.start()
        self.sound_timer.start()
        self.front_timer.start()
        self._play_sound()
        title, msg = alert_rules.headline(self.alerts)
        alert_rules.notify(title, msg)
        if self.level >= 100 and self.voice:
            self._speak()
            self.voice_timer.start()

    def _to_front(self) -> None:
        self.raise_()
        self.activateWindow()
        QApplication.alert(self, 0)   # el ícono rebota en el Dock hasta que se atienda

    def _play_sound(self) -> None:
        if sys.platform != "darwin":
            QApplication.beep()
            return
        path = alert_rules.DANGER_SOUND if self.level >= 100 else alert_rules.ALARM_SOUND
        QProcess.startDetached("afplay", [path])

    def _speak(self) -> None:
        worst = self.alerts[0] if self.alerts else None
        if worst:
            alert_rules.speak(f"Límite {worst.label} superado. Estás alejándote de: {self.goal_name}.")

    def _on_glow(self, v) -> None:
        self._glow = float(v)
        self.update()

    def _check(self, text: str) -> None:
        self.btn.setEnabled(text.strip().upper() == CONFIRM_WORD)

    def _confirm(self) -> None:
        if self.input.text().strip().upper() != CONFIRM_WORD:
            return
        self._can_close = True
        for t in (self.sound_timer, self.front_timer, self.voice_timer):
            t.stop()
        self.anim.stop()
        acked = list(self.alerts)
        self.hide()
        self.acknowledged.emit(acked)

    # --- bloqueo de cierre ------------------------------------------------
    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            e.ignore()
            return
        super().keyPressEvent(e)

    def closeEvent(self, e):
        if self._can_close:
            e.accept()
        else:
            e.ignore()

    # --- dibujo ------------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#0B0C0E"))
        g = QRadialGradient(QPointF(w / 2, h / 2), max(w, h) * 0.7)
        c0 = QColor(self.color)
        c0.setAlpha(0)
        c1 = QColor(self.color)
        c1.setAlpha(int(120 * self._glow))
        g.setColorAt(0.45, c0)
        g.setColorAt(1.0, c1)
        p.fillRect(self.rect(), g)
        # franjas de advertencia
        stripe = 22
        for y in (0, h - stripe):
            p.save()
            p.setClipRect(0, y, w, stripe)
            p.fillRect(0, y, w, stripe, QColor("#0B0C0E"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self.color)
            x = -stripe * 2
            while x < w + stripe:
                path = QPainterPath()
                path.moveTo(x, y + stripe)
                path.lineTo(x + 18, y + stripe)
                path.lineTo(x + 18 + stripe, y)
                path.lineTo(x + stripe, y)
                path.closeSubpath()
                p.drawPath(path)
                x += 36
            p.restore()
        # tarjeta
        r = QRectF(self.card.geometry()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, 20, 20)
        glow = QColor(self.color)
        for i in range(6, 0, -1):
            glow.setAlpha(int(10 * self._glow))
            p.setPen(QPen(glow, i * 6))
            p.drawPath(path)
        cg = QLinearGradient(0, r.top(), 0, r.bottom())
        cg.setColorAt(0, QColor("#1C1F24"))
        cg.setColorAt(1, QColor("#121418"))
        p.fillPath(path, cg)
        p.setPen(QPen(self.color, 1.2))
        p.drawPath(path)
