"""Optionale Unschärfe hinter einem Qt-Fenster unter X11."""

import shutil
import subprocess


BLUR_PROPERTY = "_KDE_NET_WM_BLUR_BEHIND_REGION"


def blur_backend(platform: str) -> str | None:
    xprop = shutil.which("xprop") if platform == "xcb" else None
    if not xprop:
        return None
    try:
        root_property = subprocess.run([xprop, "-root", "-notype", BLUR_PROPERTY],
                                       capture_output=True, text=True, timeout=1, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    name, separator, _ = root_property.partition("=")
    return xprop if separator and name.strip() == BLUR_PROPERTY else None


def enable_blur(xprop: str, window_id: int) -> bool:
    try:
        # A single cardinal requests blur for the whole client area, including after resizing.
        subprocess.run([xprop, "-id", hex(window_id), "-f", BLUR_PROPERTY, "32c",
                        "-set", BLUR_PROPERTY, "0"], capture_output=True, timeout=1, check=True)
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def disable_blur(xprop: str, window_id: int) -> bool:
    try:
        subprocess.run([xprop, "-id", hex(window_id), "-remove", BLUR_PROPERTY],
                       capture_output=True, timeout=1, check=True)
    except (OSError, subprocess.SubprocessError):
        return False
    return True
