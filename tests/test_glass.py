import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor, QGuiApplication, QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMainWindow

from support import GermanTestCase
from pimpmykernel import glass
from pimpmykernel.glass import Glass, blur
from pimpmykernel.gui import PAGE_INSTALLED, MainWindow
import test_gui as gui_fixture


class ImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_blur_of_the_built_in_backdrop_keeps_borders_bright(self):
        image = QImage(80, 50, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(QColor("#8040c0"))
        blurred = blur(image)
        self.assertEqual(blurred.size(), image.size())
        for x, y in ((0, 0), (79, 49), (40, 25)):
            self.assertLessEqual(abs(blurred.pixelColor(x, y).red() - 0x80), 2)
            self.assertEqual(blurred.pixelColor(x, y).alpha(), 255)


class GlassModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_sources_follow_compositor_and_kwin(self):
        host = QMainWindow()
        self.addCleanup(host.deleteLater)
        controller = Glass(host)
        self.assertFalse(controller.translucent)
        self.assertEqual(controller.source, "art")
        self.assertEqual(controller.amount, 0.0)
        with patch("pimpmykernel.glass.translucency_supported", return_value=True), \
                patch("pimpmykernel.glass.blur_backend", return_value=None):
            translucent_host = QMainWindow()
            self.addCleanup(translucent_host.deleteLater)
            translucent = Glass(translucent_host, transparency=250)
        self.assertTrue(translucent_host.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
        self.assertEqual(translucent.transparency, glass.MAX_TRANSPARENCY)
        self.assertEqual(translucent.source, "tint")
        self.assertEqual(translucent.amount, glass.MAX_TRANSPARENCY / 100)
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
        self.assertIn("getönt durch", window.appearance_notice.text())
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

    def test_desktop_wallpaper_never_appears_in_the_window(self):
        # Regression: on Budgie, GNOME, Cinnamon and MATE under X11 the window background used to
        # contain a blurred copy of the wallpaper. A window between PimpMyKernel and the desktop then
        # showed the wallpaper instead of itself. Simulate such a session with a readable wallpaper.
        self.window.close()
        folder = self.root / "desktop"
        folder.mkdir()
        wallpaper = folder / "wall.png"
        gsettings = folder / "gsettings"
        gsettings.write_text("#!/bin/sh\n"
                             'case "$3" in\n'
                             f"  picture-uri|picture-uri-dark) echo \"'file://{wallpaper}'\" ;;\n"
                             "  picture-options) echo \"'zoom'\" ;;\n"
                             "  *) exit 1 ;;\n"
                             "esac\n")
        gsettings.chmod(0o755)
        session = {"PATH": f"{folder}{os.pathsep}{os.environ.get('PATH', '')}", "XDG_CURRENT_DESKTOP": "Budgie:GNOME"}
        samples = []
        for fill in ("#ff0000", "#0000ff"):
            picture = QImage(64, 40, QImage.Format.Format_RGB32)
            picture.fill(QColor(fill))
            self.assertTrue(picture.save(str(wallpaper)))
            with patch.dict(os.environ, session), \
                    patch.object(QGuiApplication, "platformName", return_value="xcb"), \
                    patch("pimpmykernel.glass.translucency_supported", return_value=True), \
                    patch("pimpmykernel.glass.blur_backend", return_value=None):
                window = MainWindow(auto_refresh=False)
                self.addCleanup(window.deleteLater)
                self.assertEqual(window.glass.source, "tint")
                window.glass.set_transparency(40)
                window.show()
                QTest.qWait(300)  # Time enough for background work to load a wallpaper.
                image = window.grab().toImage()
                sidebar = window.centralWidget().layout().itemAt(0).widget()
                points = (QPoint(3, 3), QPoint(image.width() - 3, image.height() // 2),  # gaps
                          sidebar.mapTo(window, QPoint(6, sidebar.height() // 2)))  # pane margin
                samples.append([image.pixelColor(point).getRgb() for point in points])
                window.close()
        self.assertEqual(samples[0], samples[1])
        *gaps, _pane = samples[0]
        for gap in gaps:  # Pure tint: exactly 40 % of the window behind shows through.
            self.assertAlmostEqual(gap[3] / 255, 0.60, delta=0.01)
        for red, _green, blue, _alpha in samples[0]:
            self.assertLessEqual(red, blue)
            self.assertLessEqual(blue, 60)

    def test_transparency_value_is_the_share_of_what_lies_behind_shining_through(self):
        self.window.close()
        with patch("pimpmykernel.glass.translucency_supported", return_value=True):
            window = MainWindow(auto_refresh=False)
        self.addCleanup(window.deleteLater)
        window.resize(900, 640)
        self.assertEqual(window.glass.source, "tint")
        for value in (0, 40, 90):
            window.glass.set_transparency(value)
            image = window.grab().toImage()
            alpha = image.pixelColor(image.width() - 3, image.height() // 2).alpha()
            with self.subTest(transparency=value):
                self.assertAlmostEqual(alpha / 255, 1 - value / 100, delta=0.02)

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


if __name__ == "__main__":
    unittest.main()
