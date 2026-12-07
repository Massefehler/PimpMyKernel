"""Glas, Weichzeichnung und Transparenz für das Hauptfenster.

Qt kann Fenster anderer Programme nicht weichzeichnen. Unter KWin übernimmt das
der Fenstermanager. Auf anderen Desktops mit Compositor sind Fenster und
Glasflächen getöntes Glas: Was wirklich dahinter liegt, der Desktop oder ein
anderes Fenster, scheint unverändert durch. Ein Abbild des Hintergrundbilds
malt die App nie, denn sie kann nicht wissen, ob gerade ein anderes Fenster
zwischen ihr und dem Desktop liegt. Ohne Compositor bleibt das Fenster deckend
und zeigt hinter den Glasflächen ein eigenes Farbmotiv.
"""

from __future__ import annotations

import ctypes
import random

from PyQt6.QtCore import QObject, QPoint, QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (QBrush, QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath,
                         QPaintEvent, QPen, QPixmap, QRadialGradient, QTransform)
from PyQt6.QtWidgets import QFrame, QGraphicsBlurEffect, QGraphicsScene, QWidget

from .desktop_blur import blur_backend, disable_blur, enable_blur


CANVAS_SCALE = 1 / 8        # The backdrop is blurred at an eighth of the window resolution.
BLUR_RADIUS = 7.0           # Canvas pixels, roughly 56 logical pixels on screen.
DEFAULT_TRANSPARENCY = 40
MAX_TRANSPARENCY = 90
SOLID_BACKGROUND = "#0e131c"
GLASS_BASE = (11, 17, 28)

# Solid colours reproduce the earlier opaque design when the glass effect is off.
PANE_STYLES = {
    "card": {"radius": 14, "solid": ("#161e2b", "#293449"), "tint": (13, 20, 33),
             "accent": None, "edge": (255, 255, 255)},
    "hero": {"radius": 16, "solid": ("#152b29", "#2b5046"), "tint": (12, 33, 33),
             "accent": (95, 226, 170), "edge": (165, 245, 210)},
    "notice": {"radius": 12, "solid": ("#242332", "#46415e"), "tint": (25, 21, 42),
               "accent": (150, 128, 255), "edge": (205, 192, 255)},
    "sidebar": {"radius": 18, "solid": ("#111823", "#243043"), "tint": (8, 13, 23),
                "accent": None, "edge": (255, 255, 255)},
}

ART_ORBS = ((0.90, 0.07, 0.36, "#63f0b8", "#167163"),
            (0.06, 0.94, 0.40, "#7f64ff", "#25236c"),
            (0.64, 0.74, 0.21, "#41b8f5", "#174a86"),
            (0.36, 0.13, 0.11, "#f07ac0", "#6b2867"))


def x11_compositing() -> bool:
    """True if an X11 compositing manager owns the _NET_WM_CM_S selection."""
    try:
        xlib = ctypes.CDLL("libX11.so.6")
    except OSError:
        return False
    xlib.XOpenDisplay.restype = ctypes.c_void_p
    xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
    xlib.XDefaultScreen.argtypes = [ctypes.c_void_p]
    xlib.XInternAtom.restype = ctypes.c_ulong
    xlib.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
    xlib.XGetSelectionOwner.restype = ctypes.c_ulong
    xlib.XGetSelectionOwner.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    xlib.XCloseDisplay.argtypes = [ctypes.c_void_p]
    display = xlib.XOpenDisplay(None)
    if not display:
        return False
    try:
        atom = xlib.XInternAtom(display, f"_NET_WM_CM_S{xlib.XDefaultScreen(display)}".encode(), 0)
        return bool(atom and xlib.XGetSelectionOwner(display, atom))
    finally:
        xlib.XCloseDisplay(display)


def translucency_supported(platform: str) -> bool:
    if platform == "xcb":
        return x11_compositing()
    return platform.startswith("wayland")


def blur(image: QImage, radius: float = BLUR_RADIUS) -> QImage:
    """Gaussian-like blur with extended edges, so borders do not darken."""
    # Qt's exponential blur has a long tail: a smaller margin lets transparency seep into the corners.
    pad = int(radius * 6) + 2
    padded = QImage(image.width() + 2 * pad, image.height() + 2 * pad, QImage.Format.Format_ARGB32_Premultiplied)
    padded.fill(Qt.GlobalColor.transparent)
    painter = QPainter(padded)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(QRectF(padded.rect()), image)
    painter.drawImage(pad, pad, image)
    painter.end()
    scene = QGraphicsScene()
    item = scene.addPixmap(QPixmap.fromImage(padded))
    effect = QGraphicsBlurEffect()
    effect.setBlurRadius(radius)
    effect.setBlurHints(QGraphicsBlurEffect.BlurHint.QualityHint)
    item.setGraphicsEffect(effect)
    result = QImage(padded.size(), QImage.Format.Format_ARGB32_Premultiplied)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    scene.render(painter, QRectF(result.rect()), QRectF(padded.rect()))
    painter.end()
    return result.copy(pad, pad, image.width(), image.height())


def canvas_size(area: QRectF) -> QSize:
    return QSize(max(1, round(area.width() * CANVAS_SCALE)), max(1, round(area.height() * CANVAS_SCALE)))


def paint_art(painter: QPainter, area: QRectF) -> None:
    """The built-in backdrop: a deep blue base with luminous, clearly edged shapes."""
    base = QLinearGradient(area.topLeft(), area.bottomRight())
    base.setColorAt(0.0, QColor("#0c1628"))
    base.setColorAt(0.55, QColor("#0b1120"))
    base.setColorAt(1.0, QColor("#0a1c24"))
    painter.fillRect(area, base)
    unit = min(area.width(), area.height())
    painter.setPen(Qt.PenStyle.NoPen)
    for x, y, size, inner, outer in ART_ORBS:
        center = QPointF(area.left() + x * area.width(), area.top() + y * area.height())
        radius = size * unit
        gradient = QRadialGradient(center - QPointF(radius * 0.35, radius * 0.4), radius * 1.45)
        gradient.setColorAt(0.0, QColor(inner))
        gradient.setColorAt(1.0, QColor(outer))
        painter.setBrush(gradient)
        painter.drawEllipse(center, radius, radius)


def noise_tile(size: int = 96, strength: int = 9) -> QImage:
    """Fine grain keeps blurred dark gradients from banding."""
    generator = random.Random(1729)
    data = bytearray(size * size * 4)
    for offset in range(0, len(data), 4):
        alpha = generator.randrange(strength + 1)
        value = alpha * generator.randrange(2)  # premultiplied white or black grain
        data[offset:offset + 4] = bytes((value, value, value, alpha))
    return QImage(bytes(data), size, size, QImage.Format.Format_ARGB32_Premultiplied).copy()


def rgba(rgb: tuple[int, int, int], alpha: float) -> QColor:
    color = QColor(*rgb)
    color.setAlphaF(max(0.0, min(1.0, alpha)))
    return color


class Glass(QObject):
    """Shared state for the window background and all glass panes."""

    changed = pyqtSignal()

    def __init__(self, host: QWidget, *, enabled: bool = True, transparency: int = DEFAULT_TRANSPARENCY):
        super().__init__(host)
        self.host = host
        self.enabled = enabled
        self.transparency = max(0, min(MAX_TRANSPARENCY, int(transparency)))
        self.platform = QGuiApplication.platformName()
        self.translucent = translucency_supported(self.platform)
        self.kwin = blur_backend(self.platform) if self.translucent else None
        self.kwin_active = False
        self.art_size = QSize()
        self.art_pixmap: QPixmap | None = None
        self.art_canvas: QImage | None = None
        self.noise = QBrush(noise_tile())
        if self.translucent:
            # Must happen before the native window exists.
            host.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    # Configuration -------------------------------------------------------
    def start(self) -> None:
        """Ask KWin for its blur once the native window exists."""
        self.apply_kwin()

    def set_enabled(self, enabled: bool) -> None:
        if enabled != self.enabled:
            self.enabled = enabled
            self.apply_kwin()
            self.changed.emit()
            self.host.update()

    def set_transparency(self, value: int) -> None:
        value = max(0, min(MAX_TRANSPARENCY, int(value)))
        if value != self.transparency:
            self.transparency = value
            self.apply_kwin()
            self.host.update()

    def apply_kwin(self) -> None:
        if not self.kwin:
            return
        wanted = self.enabled and self.transparency > 0
        if wanted == self.kwin_active:
            return
        window_id = int(self.host.winId())
        if wanted:
            self.kwin_active = enable_blur(self.kwin, window_id)
        elif disable_blur(self.kwin, window_id):
            self.kwin_active = False

    # State -----------------------------------------------------------------
    @property
    def source(self) -> str:
        """kwin (KWin blurs what lies behind), tint (translucent without blur) or art (opaque)."""
        if not self.translucent:
            return "art"
        return "kwin" if self.kwin else "tint"

    @property
    def amount(self) -> float:
        """Share of what lies behind that shows through the window background, 0 … 1.

        It equals the chosen transparency.
        """
        return self.transparency / 100 if self.translucent else 0.0

    # Painting --------------------------------------------------------------
    def paint_background(self, widget: QWidget, painter: QPainter, area: QRectF) -> None:
        if not self.enabled:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            painter.fillRect(area, QColor(SOLID_BACKGROUND))
            return
        source = self.source
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(area, Qt.GlobalColor.transparent)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        if source == "art":
            self.paint_art(widget, painter, area)
            alpha = 0.18
        else:
            # Only a tint: the desktop or another window behind shows through as it is,
            # blurred where KWin offers that.
            alpha = 1.0 - self.amount
        gradient = QLinearGradient(area.topLeft(), area.bottomRight())
        gradient.setColorAt(0.0, rgba((16, 30, 48), alpha))
        gradient.setColorAt(1.0, rgba(GLASS_BASE, alpha))
        painter.fillRect(area, gradient)

    def paint_art(self, widget: QWidget, painter: QPainter, area: QRectF) -> None:
        self.ensure_art(widget)
        if self.art_pixmap is not None:
            painter.drawPixmap(area, self.art_pixmap, QRectF(
                area.left() * self.art_pixmap.devicePixelRatio(), area.top() * self.art_pixmap.devicePixelRatio(),
                area.width() * self.art_pixmap.devicePixelRatio(), area.height() * self.art_pixmap.devicePixelRatio()))

    def ensure_art(self, surface: QWidget) -> None:
        size = surface.size()
        ratio = surface.devicePixelRatioF()
        if self.art_pixmap is not None and size == self.art_size and self.art_pixmap.devicePixelRatio() == ratio:
            return
        self.art_size = size
        pixmap = QPixmap(round(size.width() * ratio), round(size.height() * ratio))
        pixmap.setDevicePixelRatio(ratio)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_art(painter, QRectF(0, 0, size.width(), size.height()))
        painter.end()
        self.art_pixmap = pixmap
        canvas = QImage(canvas_size(QRectF(0, 0, size.width(), size.height())), QImage.Format.Format_ARGB32_Premultiplied)
        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_art(painter, QRectF(0, 0, canvas.width(), canvas.height()))
        painter.end()
        self.art_canvas = blur(canvas)

    def paint_pane(self, pane: QWidget, painter: QPainter, kind: str) -> None:
        style = PANE_STYLES[kind]
        radius = style["radius"]
        rect = QRectF(pane.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.enabled:
            fill, border = style["solid"]
            painter.fillPath(path, QColor(fill))
            painter.setPen(QPen(QColor(border), 1))
            painter.drawPath(path)
            return
        source = self.source
        amount = self.amount
        if source == "art":
            surface = self.host.centralWidget() if hasattr(self.host, "centralWidget") else None
            if surface is not None:
                self.ensure_art(surface)
                origin = pane.mapTo(surface, QPoint(0, 0))
                brush = QBrush(self.art_canvas)
                brush.setTransform(QTransform().translate(-origin.x(), -origin.y())
                                   .scale(1 / CANVAS_SCALE, 1 / CANVAS_SCALE))
                painter.save()
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                painter.fillPath(path, brush)
                painter.restore()
            alpha = 0.40
        elif source == "kwin":
            alpha = 0.42 - 0.15 * amount
        else:
            # Tinted glass over what really lies behind the window, possibly another window.
            alpha = 0.80 - 0.25 * amount
        tint = style["tint"]
        gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        gradient.setColorAt(0.0, rgba(tint, alpha * 0.86))
        gradient.setColorAt(1.0, rgba(tint, alpha))
        painter.fillPath(path, gradient)
        accent = style["accent"]
        if accent is not None:
            glow = QLinearGradient(rect.topLeft(), rect.bottomRight())
            glow.setColorAt(0.0, rgba(accent, 0.20))
            glow.setColorAt(0.7, rgba(accent, 0.05))
            glow.setColorAt(1.0, rgba(accent, 0.02))
            painter.fillPath(path, glow)
        sheen = QLinearGradient(rect.topLeft(), QPointF(rect.left(), rect.top() + min(rect.height(), 140)))
        sheen.setColorAt(0.0, QColor(255, 255, 255, 20))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillPath(path, sheen)
        painter.fillPath(path, self.noise)
        edge = style["edge"]
        stroke = QLinearGradient(rect.topLeft(), rect.bottomRight())
        stroke.setColorAt(0.0, rgba(edge, 0.30))
        stroke.setColorAt(0.5, rgba(edge, 0.10))
        stroke.setColorAt(1.0, rgba(edge, 0.16))
        painter.setPen(QPen(QBrush(stroke), 1))
        painter.drawPath(path)


class GlassSurface(QWidget):
    """Window background: tinted glass, the built-in backdrop or a solid colour."""

    def paintEvent(self, event: QPaintEvent) -> None:
        glass = getattr(self.window(), "glass", None)
        painter = QPainter(self)
        if glass is None:
            painter.fillRect(event.rect(), QColor(SOLID_BACKGROUND))
        else:
            glass.paint_background(self, painter, QRectF(event.rect()))
        painter.end()


class GlassPane(QFrame):
    """A frosted pane; without a glass controller it falls back to the solid design."""

    def __init__(self, kind: str = "card", parent: QWidget | None = None):
        super().__init__(parent)
        self.kind = kind
        self.setObjectName(kind)

    def paintEvent(self, event: QPaintEvent) -> None:
        glass = getattr(self.window(), "glass", None)
        painter = QPainter(self)
        if glass is None:
            style = PANE_STYLES[self.kind]
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            path = QPainterPath()
            path.addRoundedRect(rect, style["radius"], style["radius"])
            painter.fillPath(path, QColor(style["solid"][0]))
            painter.setPen(QPen(QColor(style["solid"][1]), 1))
            painter.drawPath(path)
        else:
            glass.paint_pane(self, painter, self.kind)
        painter.end()
