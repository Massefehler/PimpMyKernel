import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPoint, QRectF, QSize, QSizeF, Qt
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMainWindow

from support import GermanTestCase
from pimpmykernel import glass
from pimpmykernel.glass import (Glass, Wallpaper, WallpaperImage, blur, desktop_wallpaper, gvariant_string,
                                image_rect, load_wallpaper, local_path, wallpaper_canvas)
from pimpmykernel.gui import PAGE_INSTALLED, MainWindow
import test_gui as gui_fixture


def settings_query(values):
    return lambda schema, key: values.get((schema, key))


class WallpaperTests(unittest.TestCase):
    def test_gsettings_strings_and_paths(self):
        self.assertEqual(gvariant_string("'file:///home/a/My%20Wall.jpg'\n"), "file:///home/a/My%20Wall.jpg")
        self.assertEqual(gvariant_string('"it\'s.png"'), "it's.png")
        for invalid in ("", "zoom", "@as []", "'unterminated", "42"):
            self.assertIsNone(gvariant_string(invalid))
        self.assertEqual(local_path("file:///home/a/My%20Wall.jpg"), Path("/home/a/My Wall.jpg"))
        self.assertEqual(local_path("/usr/share/backgrounds/a.png"), Path("/usr/share/backgrounds/a.png"))
        for invalid in ("file://server/share/a.jpg", "relative/a.jpg", "/tmp/a\0.jpg"):
            self.assertIsNone(local_path(invalid))

    def test_budgie_reads_only_the_light_uri_while_gnome_shell_honours_dark_mode(self):
        values = {("org.gnome.desktop.interface", "color-scheme"): "prefer-dark",
                  ("org.gnome.desktop.background", "picture-uri"): "file:///walls/light.jpg",
                  ("org.gnome.desktop.background", "picture-uri-dark"): "file:///walls/dark.jpg",
                  ("org.gnome.desktop.background", "picture-options"): "zoom",
                  ("org.gnome.desktop.background", "primary-color"): "#000000000000"}
        budgie = desktop_wallpaper({"XDG_CURRENT_DESKTOP": "Budgie:GNOME"}, settings_query(values))
        self.assertEqual(budgie, Wallpaper(Path("/walls/light.jpg"), "zoom", "#000000"))
        gnome = desktop_wallpaper({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}, settings_query(values))
        self.assertEqual(gnome.path, Path("/walls/dark.jpg"))
        values[("org.gnome.desktop.interface", "color-scheme")] = "default"
        self.assertEqual(desktop_wallpaper({"XDG_CURRENT_DESKTOP": "GNOME"}, settings_query(values)).path,
                         Path("/walls/light.jpg"))

    def test_other_desktops_solid_colours_and_unknown_sessions(self):
        cinnamon = {("org.cinnamon.desktop.background", "picture-uri"): "file:///c.png",
                    ("org.cinnamon.desktop.background", "picture-options"): "scaled"}
        self.assertEqual(desktop_wallpaper({"XDG_CURRENT_DESKTOP": "X-Cinnamon"}, settings_query(cinnamon)),
                         Wallpaper(Path("/c.png"), "scaled", "#000000"))
        mate = {("org.mate.background", "picture-filename"): "/m.jpg",
                ("org.mate.background", "primary-color"): "#3465a4"}
        self.assertEqual(desktop_wallpaper({"XDG_CURRENT_DESKTOP": "MATE"}, settings_query(mate)),
                         Wallpaper(Path("/m.jpg"), "zoom", "#3465a4"))
        solid = {("org.gnome.desktop.background", "picture-options"): "none",
                 ("org.gnome.desktop.background", "primary-color"): "#123456"}
        self.assertEqual(desktop_wallpaper({"XDG_CURRENT_DESKTOP": "GNOME"}, settings_query(solid)),
                         Wallpaper(None, "none", "#123456"))
        remote = {("org.gnome.desktop.background", "picture-uri"): "https://example.org/a.jpg"}
        self.assertIsNone(desktop_wallpaper({"XDG_CURRENT_DESKTOP": "GNOME"}, settings_query(remote)))
        for desktop in ("KDE", "", "sway"):
            self.assertIsNone(desktop_wallpaper({"XDG_CURRENT_DESKTOP": desktop}, settings_query({})))

    def test_wallpaper_placement_matches_desktop_modes(self):
        screen = QRectF(0, 0, 1600, 900)
        image = QSizeF(800, 800)
        self.assertEqual(image_rect(image, screen, "zoom"), QRectF(0, -350, 1600, 1600))
        self.assertEqual(image_rect(image, screen, "scaled"), QRectF(350, 0, 900, 900))
        self.assertEqual(image_rect(image, screen, "stretched"), screen)
        self.assertEqual(image_rect(image, screen, "centered"), QRectF(400, 50, 800, 800))
        self.assertEqual(image_rect(QSizeF(0, 0), screen, "zoom"), screen)


class ImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_wallpaper_is_decoded_at_reduced_size_and_failures_are_ignored(self):
        with tempfile.TemporaryDirectory(prefix="pmk-glass-test-") as folder:
            path = Path(folder) / "wall.png"
            image = QImage(3000, 1500, QImage.Format.Format_RGB32)
            image.fill(QColor("#336699"))
            self.assertTrue(image.save(str(path)))
            loaded = load_wallpaper(Wallpaper(path, "zoom", "#000000"))
            self.assertEqual(loaded.original, QSize(3000, 1500))
            self.assertEqual(loaded.image.size(), QSize(glass.IMAGE_LIMIT, glass.IMAGE_LIMIT // 2))
            (Path(folder) / "broken.jpg").write_bytes(b"no image")
            self.assertIsNone(load_wallpaper(Wallpaper(Path(folder) / "broken.jpg", "zoom", "#000000")))
            self.assertIsNone(load_wallpaper(Wallpaper(Path(folder) / "missing.jpg", "zoom", "#000000")))
        self.assertIsNone(load_wallpaper(None))
        self.assertIsNone(load_wallpaper(Wallpaper(None, "none", "#102030")).image)

    def test_blur_keeps_borders_bright_and_canvas_matches_screen(self):
        image = QImage(80, 50, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(QColor("#8040c0"))
        blurred = blur(image)
        self.assertEqual(blurred.size(), image.size())
        for x, y in ((0, 0), (79, 49), (40, 25)):
            self.assertLessEqual(abs(blurred.pixelColor(x, y).red() - 0x80), 2)
            self.assertEqual(blurred.pixelColor(x, y).alpha(), 255)
        source = WallpaperImage(Wallpaper(None, "none", "#204060"), None, QSize())
        canvas = wallpaper_canvas(source, QRectF(0, 0, 1600, 800), QRectF(0, 0, 1600, 800))
        self.assertEqual(canvas.size(), QSize(200, 100))
        self.assertEqual(canvas.pixelColor(100, 50).name(), "#204060")


class GlassModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_sources_follow_compositor_kwin_and_wallpaper(self):
        host = QMainWindow()
        self.addCleanup(host.deleteLater)
        controller = Glass(host)
        self.assertFalse(controller.translucent)
        self.assertEqual(controller.source, "art")
        self.assertEqual(controller.amount, 0.0)
        controller.canvases = [(QRectF(0, 0, 100, 100), QImage(10, 10, QImage.Format.Format_ARGB32_Premultiplied))]
        self.assertEqual(controller.source, "wallpaper")
        with patch("pimpmykernel.glass.translucency_supported", return_value=True), \
                patch("pimpmykernel.glass.blur_backend", return_value=None):
            translucent_host = QMainWindow()
            self.addCleanup(translucent_host.deleteLater)
            translucent = Glass(translucent_host, transparency=250)
        self.assertTrue(translucent_host.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
        self.assertEqual(translucent.transparency, glass.MAX_TRANSPARENCY)
        self.assertEqual(translucent.source, "tint")
        translucent.kwin = "/usr/bin/xprop"
        self.assertEqual(translucent.source, "kwin")

    def test_only_x11_compositors_and_wayland_allow_translucency(self):
        self.assertFalse(glass.translucency_supported("offscreen"))
        self.assertTrue(glass.translucency_supported("wayland"))
        with patch("pimpmykernel.glass.x11_compositing", return_value=False):
            self.assertFalse(glass.translucency_supported("xcb"))
        with patch("pimpmykernel.glass.ctypes.CDLL", side_effect=OSError):
            self.assertFalse(glass.x11_compositing())

    def test_kwin_blur_follows_the_glass_setting(self):
        host = QMainWindow()
        self.addCleanup(host.deleteLater)
        with patch("pimpmykernel.glass.translucency_supported", return_value=True), \
                patch("pimpmykernel.glass.blur_backend", return_value="/usr/bin/xprop"):
            controller = Glass(host)
        with patch("pimpmykernel.glass.enable_blur", return_value=True) as enable, \
                patch("pimpmykernel.glass.disable_blur", return_value=True) as disable:
            controller.start()
            enable.assert_called_once()
            controller.set_transparency(0)
            disable.assert_called_once()
            controller.set_transparency(30)
            controller.set_enabled(False)
        self.assertEqual(enable.call_count, 2)
        self.assertEqual(disable.call_count, 2)
        self.assertFalse(controller.kwin_active)


class AppearanceTests(GermanTestCase):
    """Main-window behaviour of the glass setting, transparency and focus."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = gui_fixture.GuiTests.setUp
    tearDown = gui_fixture.GuiTests.tearDown

    def test_glass_toggle_switches_style_immediately_and_survives_restart(self):
        self.assertTrue(self.window.glass.enabled)
        self.assertIn("rgba(255, 255, 255, 20)", self.window.styleSheet())
        self.assertFalse(self.window.transparency_slider.isEnabled())
        self.assertIn("eigenes Farbmotiv", self.window.appearance_notice.text())
        self.window.glass_box.setChecked(False)
        self.assertFalse(self.window.glass.enabled)
        self.assertIn("#202c3d", self.window.styleSheet())
        self.assertIn("deckende Darstellung", self.window.appearance_notice.text())
        self.assertFalse(self.settings.value("glass_effect", True, type=bool))
        reopened = MainWindow(auto_refresh=False)
        try:
            self.assertFalse(reopened.glass.enabled)
            self.assertFalse(reopened.glass_box.isChecked())
        finally:
            reopened.close()
            reopened.deleteLater()

    def test_transparency_is_saved_and_clamped(self):
        self.window.transparency_slider.setValue(65)
        self.assertEqual(self.window.glass.transparency, 65)
        self.assertEqual(int(self.settings.value("transparency")), 65)
        self.assertEqual(self.window.transparency_value.text(), "65 %")
        self.settings.setValue("transparency", "kaputt")
        reopened = MainWindow(auto_refresh=False)
        try:
            self.assertEqual(reopened.glass.transparency, glass.DEFAULT_TRANSPARENCY)
        finally:
            reopened.close()
            reopened.deleteLater()

    def test_rendering_in_every_mode_and_real_transparency_in_gaps(self):
        for enabled in (True, False):
            self.window.glass.set_enabled(enabled)
            image = self.window.grab().toImage()
            self.assertFalse(image.isNull())
            self.assertEqual(image.pixelColor(image.width() - 3, image.height() // 2).alpha(), 255)
        self.window.close()
        with patch("pimpmykernel.glass.translucency_supported", return_value=True):
            window = MainWindow(auto_refresh=False)
        self.addCleanup(window.deleteLater)
        canvas = QImage(400, 300, QImage.Format.Format_ARGB32_Premultiplied)
        canvas.fill(QColor("#402060"))
        window.glass.canvases = [(QRectF(-2000, -2000, 6000, 6000), canvas)]
        window.glass.set_transparency(60)
        window.show()
        QTest.qWait(20)
        image = window.grab().toImage()
        gap = image.pixelColor(image.width() - 3, image.height() // 2)
        sidebar = window.centralWidget().layout().itemAt(0).widget()
        inside = sidebar.mapTo(window, sidebar.rect().center())
        pane = image.pixelColor(inside.x(), inside.y())
        self.assertLess(gap.alpha(), 230)
        self.assertGreater(pane.alpha(), gap.alpha())
        window.glass.set_enabled(False)
        self.assertEqual(window.grab().toImage().pixelColor(image.width() - 3, image.height() // 2).alpha(), 255)
        window.close()

    def test_glass_panes_show_no_more_wallpaper_than_the_window_background(self):
        # The wallpaper is only a snapshot: another window may lie behind PimpMyKernel.
        self.window.close()
        with patch("pimpmykernel.glass.translucency_supported", return_value=True):
            window = MainWindow(auto_refresh=False)
        self.addCleanup(window.deleteLater)
        window.glass.set_transparency(40)
        window.show()
        QTest.qWait(20)
        sidebar = window.centralWidget().layout().itemAt(0).widget()
        inside = sidebar.mapTo(window, QPoint(6, sidebar.height() // 2))  # margin, no child widget

        def render(fill):
            canvas = QImage(40, 30, QImage.Format.Format_ARGB32_Premultiplied)
            canvas.fill(QColor(fill))
            window.glass.canvases = [(QRectF(-4000, -4000, 9000, 9000), canvas)]
            self.assertEqual(window.glass.source, "wallpaper")
            image = window.grab().toImage()
            return image.pixelColor(image.width() - 3, image.height() // 2), image.pixelColor(inside.x(), inside.y())

        def red(color):  # what the compositor adds on top of the real desktop
            return color.redF() * color.alphaF()

        (gap_red, pane_red), (gap_blue, pane_blue) = render("#ff0000"), render("#0000ff")
        self.assertGreater(red(gap_red) - red(gap_blue), 0.1)
        self.assertLess(red(pane_red) - red(pane_blue), red(gap_red) - red(gap_blue))
        self.assertLess(pane_red.alpha(), 255)  # The real desktop still shows through the pane.
        window.close()

    def test_transparency_value_is_the_share_of_desktop_shining_through(self):
        self.window.close()
        with patch("pimpmykernel.glass.translucency_supported", return_value=True):
            window = MainWindow(auto_refresh=False)
        self.addCleanup(window.deleteLater)
        window.resize(900, 640)
        for fill, brightness, sources in (("#201830", None, ("tint",)), ("#201830", 0.05, ("wallpaper",)),
                                          ("#f4f4f4", 0.95, ("wallpaper",))):
            canvas = QImage(40, 30, QImage.Format.Format_ARGB32_Premultiplied)
            canvas.fill(QColor(fill))
            window.glass.canvases = [] if brightness is None else [(QRectF(-4000, -4000, 9000, 9000), canvas)]
            window.glass.brightness = brightness or 0.0
            self.assertIn(window.glass.source, sources)
            for value in (0, 40, 90):
                window.glass.set_transparency(value)
                image = window.grab().toImage()
                alpha = image.pixelColor(image.width() - 3, image.height() // 2).alpha()
                expected = 1 - value / 100 * (0.5 if fill == "#f4f4f4" else 1.0)
                with self.subTest(fill=fill, source=window.glass.source, transparency=value):
                    self.assertAlmostEqual(alpha / 255, expected, delta=0.02)

    def test_navigation_moves_focus_out_of_hidden_pages_and_other_nav_entries(self):
        self.window.release_list.setFocus()
        self.window.navigate(1)
        self.assertIs(self.window.focusWidget(), self.window.config_combo)
        self.window.nav_group.button(3).setFocus()
        with patch.object(self.window, "refresh_installed_kernels"):
            self.window.navigate(1)
        self.assertIs(self.window.focusWidget(), self.window.config_combo)
        self.window.nav_group.button(2).setFocus()
        self.window.navigate(2)
        self.assertIs(self.window.focusWidget(), self.window.nav_group.button(2))

    def test_focus_returns_after_a_list_was_disabled_while_loading(self):
        self.window.kernels_stale = True
        self.window.release_list.setFocus()
        self.window.navigate(PAGE_INSTALLED)
        self.assertTrue(self.window.running)
        self.assertIsNot(self.window.focusWidget(), self.window.kernel_list)
        for _ in range(250):
            if not self.window.running:
                break
            QTest.qWait(20)
        self.assertFalse(self.window.running)
        self.assertIs(self.window.focusWidget(), self.window.kernel_list)

    def test_window_moves_repaint_only_when_the_wallpaper_is_aligned(self):
        self.window.glass.window_moved()
        self.assertFalse(self.window.glass.repaint_timer.isActive())
        self.window.glass.canvases = [(QRectF(0, 0, 10, 10), QImage(2, 2, QImage.Format.Format_ARGB32_Premultiplied))]
        self.window.move(self.window.pos().x() + 5, self.window.pos().y())
        self.window.glass.window_moved()
        self.assertTrue(self.window.glass.repaint_timer.isActive())


if __name__ == "__main__":
    unittest.main()
