"""Oberflächenstil: Glasdarstellung oder klassisch deckende Darstellung.

Karten, Seitenleiste und Fensterhintergrund zeichnet ``glass.py`` selbst.
Dieses Stylesheet gestaltet nur die Bedienelemente darauf.
"""

BASE = """
QWidget { color: #eef4fa; font-family: 'Noto Sans', 'DejaVu Sans'; font-size: 13px; }
QMainWindow#mainWindow { background: transparent; }
QDialog { background: #121a27; }
QLabel { background: transparent; }
QLabel#brand { font-size: 19px; font-weight: 700; }
QLabel#pageTitle { font-size: 29px; font-weight: 700; }
QLabel#heading { font-size: 17px; font-weight: 600; }
QLabel#heroVersion { font-size: 42px; font-weight: 700; color: #a6f5cf; }
QLabel#eyebrow { font-size: 11px; color: #b4ecd4; font-weight: 700; }
QLabel#muted { color: #c3d0dc; }
QLabel#small { font-size: 11px; color: #adc1d3; }
QLabel#value { font-size: 19px; font-weight: 600; }
QLabel#emphasis { font-weight: 600; }
QLabel#error { color: #ffb4b4; }
QLabel#success { color: #a6f5cf; }
QLabel#warning { color: #ffdb9c; }
QPushButton { border-radius: 8px; padding: 10px 16px; font-weight: 600; }
QPushButton#primary { background: #85e8b9; color: #10231b; border: 1px solid #85e8b9; }
QPushButton#primary:hover { background: #a0f3cd; border-color: #a0f3cd; }
QPushButton#primary:focus { border: 1px solid #f1fffa; }
QPushButton#danger:hover:enabled { color: #260d16; background: #ff7a92; border-color: #ffc1ce; }
QPushButton#danger:pressed:enabled { color: #260d16; background: #f45c79; border-color: #ff9db1; }
QPushButton#nav { text-align: left; padding: 11px 12px; }
QPushButton#disclosure { text-align: left; padding: 8px 12px; }
QComboBox, QLineEdit { border-radius: 8px; padding: 9px 12px; min-height: 19px; selection-background-color: #356d57; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox::down-arrow { image: url(__ARROW_ICON__); width: 12px; height: 12px; }
QCheckBox { spacing: 9px; padding: 3px 0; }
QCheckBox::indicator, QListWidget::indicator { width: 17px; height: 17px; border-radius: 4px; }
QCheckBox::indicator:checked, QListWidget::indicator:checked { background: #85e8b9; border: 1px solid #85e8b9;
    image: url(__CHECK_ICON__); }
QCheckBox::indicator:focus { border-color: #bdf8dd; }
QRadioButton { spacing: 8px; }
QRadioButton::indicator { width: 14px; height: 14px; border: 2px solid #516680; border-radius: 9px; }
QRadioButton::indicator:checked { background: #85e8b9; border-color: #85e8b9; }
QListWidget { background: transparent; border: 1px solid transparent; border-radius: 9px; outline: none; }
QListWidget::item { border-radius: 9px; padding: 12px 14px; margin-bottom: 5px; }
QListWidget#releaseList::item { padding: 9px 14px; }
QPlainTextEdit { border-radius: 10px; padding: 12px; font-family: 'DejaVu Sans Mono'; font-size: 11px; color: #b9c8db; }
QProgressBar { border: none; border-radius: 4px; height: 8px; min-height: 8px; max-height: 8px; }
QProgressBar::chunk { background: #85e8b9; border-radius: 4px; }
QProgressBar#downloadProgress { height: 24px; min-height: 24px; max-height: 24px;
                               border-radius: 6px; color: #ffffff; font-weight: 700; }
QProgressBar#downloadProgress::chunk { background: #356d57; border-radius: 6px; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 0; }
QScrollBar::handle:vertical { border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QSlider::groove:horizontal { height: 4px; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #85e8b9; border-radius: 2px; }
QSlider::handle:horizontal { background: #eef4fa; border: 1px solid #85e8b9; width: 16px; height: 16px;
                             margin: -7px 0; border-radius: 9px; }
QSlider::handle:horizontal:focus { border: 2px solid #bdf8dd; }
QSlider::sub-page:horizontal:disabled { background: #4a5a6e; }
QSlider::handle:horizontal:disabled { background: #7d8ca0; border-color: #4a5a6e; }
QToolTip { background: #243149; color: #e8eef7; border: 1px solid #455977; padding: 8px; }
QMessageBox { background: #161e2b; }
QMessageBox QLabel { min-width: 360px; }
QSplitter::handle { background: #263449; }
"""

# The opaque look of earlier releases, used when the glass effect is switched off.
SOLID = """
QLabel#badge { background: #284b3e; color: #a0f3cb; border-radius: 8px; padding: 5px 10px;
               font-size: 11px; font-weight: 600; }
QPushButton { background: #202c3d; border: 1px solid #34445e; }
QPushButton:hover { background: #2b3b52; border-color: #6a83a7; }
QPushButton:pressed { background: #172336; }
QPushButton:focus, QComboBox:focus, QLineEdit:focus { border: 1px solid #9af4cd; }
QPlainTextEdit:focus { border-color: #4f7d6f; }
QPushButton:disabled { color: #607087; background: #182131; border-color: #273348; }
QPushButton#primary:disabled { background: #2a4c40; color: #86a296; border-color: #2a4c40; }
QPushButton#danger { color: #ffb8b8; border-color: #7b444c; background: #362330; }
QPushButton#danger:disabled { color: #75636a; background: #241c25; border-color: #40313c; }
QPushButton#nav { background: transparent; border: 1px solid transparent; color: #a9b8cb; }
QPushButton#nav:hover { background: #1b2535; }
QPushButton#nav:checked { background: #1f3833; border-color: #2f5a4c; color: #a0f3cb; }
QPushButton#nav:focus { border-color: #6a83a7; }
QPushButton#nav:checked:focus { border-color: #9af4cd; }
QPushButton#disclosure { background: transparent; color: #c1e7db; border: 1px solid #34445e; }
QPushButton#disclosure:hover { background: #1b2535; }
QComboBox, QLineEdit { background: #101722; border: 1px solid #34415a; }
QLineEdit:disabled, QComboBox:disabled { color: #75839a; }
QComboBox QAbstractItemView { background: #1b2638; selection-background-color: #305646; border: 1px solid #40506b; }
QCheckBox::indicator, QListWidget::indicator { border: 1px solid #50647f; background: #101722; }
QCheckBox::indicator:disabled, QListWidget::indicator:disabled { background: #1b2b3c; border-color: #44566b; }
QListWidget:focus { border-color: #4f7d6f; }
QListWidget::item { border: 1px solid #2c3a50; background: #1b2636; }
QListWidget::item:selected { background: #1b3731; border-color: #6ccd9f; }
QListWidget::item:hover { border-color: #6a83a7; }
QListWidget::item:disabled { color: #77869b; background: #131b27; }
QPlainTextEdit { background: #0b111a; border: 1px solid #29364b; }
QProgressBar { background: #253248; }
QProgressBar#downloadProgress { background: #253248; }
QScrollBar::handle:vertical { background: #34455e; }
QSlider::groove:horizontal { background: #253248; }
"""

# Translucent controls on frosted panes. Text-heavy areas stay nearly opaque.
GLASS = """
QLabel#badge { background: rgba(133, 232, 185, 34); color: #c2f7de; border: 1px solid rgba(133, 232, 185, 95);
               border-radius: 8px; padding: 5px 10px; font-size: 11px; font-weight: 600; }
QPushButton { background: rgba(255, 255, 255, 20); border: 1px solid rgba(255, 255, 255, 46); }
QPushButton:hover { background: rgba(255, 255, 255, 36); border-color: rgba(255, 255, 255, 96); }
QPushButton:pressed { background: rgba(0, 0, 0, 60); }
QPushButton:focus, QComboBox:focus, QLineEdit:focus { border: 1px solid #9af4cd; }
QPlainTextEdit:focus { border-color: rgba(133, 232, 185, 90); }
QPushButton:disabled { color: rgba(238, 244, 250, 95); background: rgba(255, 255, 255, 9);
                       border-color: rgba(255, 255, 255, 22); }
QPushButton#primary:disabled { background: rgba(133, 232, 185, 48); color: rgba(225, 245, 235, 120);
                               border-color: rgba(133, 232, 185, 40); }
QPushButton#danger { color: #ffc7d1; background: rgba(255, 110, 140, 30); border: 1px solid rgba(255, 140, 165, 100); }
QPushButton#danger:disabled { color: rgba(255, 199, 209, 90); background: rgba(255, 110, 140, 10);
                              border-color: rgba(255, 140, 165, 35); }
QPushButton#nav { background: transparent; border: 1px solid transparent; color: #c0cfdd; }
QPushButton#nav:hover { background: rgba(255, 255, 255, 22); }
QPushButton#nav:checked { background: rgba(133, 232, 185, 40); border-color: rgba(133, 232, 185, 105);
                          color: #d2fae7; }
QPushButton#nav:focus { border-color: rgba(255, 255, 255, 120); }
QPushButton#nav:checked:focus { border-color: #b4f6d8; }
QPushButton#disclosure { background: rgba(255, 255, 255, 12); color: #cdeee2; border: 1px solid rgba(255, 255, 255, 40); }
QPushButton#disclosure:hover { background: rgba(255, 255, 255, 26); }
QComboBox, QLineEdit { background: rgba(5, 9, 16, 165); border: 1px solid rgba(255, 255, 255, 46); }
QLineEdit:disabled, QComboBox:disabled { color: #8494aa; background: rgba(5, 9, 16, 90); }
QComboBox QAbstractItemView { background: #182233; selection-background-color: #305646; border: 1px solid #45566f; }
QCheckBox::indicator, QListWidget::indicator { border: 1px solid rgba(255, 255, 255, 105); background: rgba(5, 9, 16, 150); }
QCheckBox::indicator:disabled, QListWidget::indicator:disabled { background: rgba(255, 255, 255, 12);
                                                                 border-color: rgba(255, 255, 255, 40); }
QListWidget:focus { border-color: rgba(133, 232, 185, 90); }
QListWidget::item { border: 1px solid rgba(255, 255, 255, 30); background: rgba(255, 255, 255, 13); }
QListWidget::item:selected { background: rgba(133, 232, 185, 40); border-color: rgba(133, 232, 185, 175); }
QListWidget::item:hover { border-color: rgba(255, 255, 255, 90); }
QListWidget::item:disabled { color: #8a99ad; background: rgba(255, 255, 255, 6); }
QPlainTextEdit { background: rgba(4, 7, 13, 222); border: 1px solid rgba(255, 255, 255, 34); }
QProgressBar { background: rgba(255, 255, 255, 30); }
QProgressBar#downloadProgress { background: rgba(255, 255, 255, 26); }
QScrollBar::handle:vertical { background: rgba(255, 255, 255, 62); }
QSlider::groove:horizontal { background: rgba(255, 255, 255, 40); }
"""


def stylesheet(glass: bool, check_icon: str, arrow_icon: str) -> str:
    return (BASE + (GLASS if glass else SOLID)).replace("__CHECK_ICON__", check_icon).replace("__ARROW_ICON__", arrow_icon)
