import logging
import mss
import mss.tools
from typing import Optional
from PIL import Image

from ..interfaces import ScreenCapturer
from ..models import ImageType

logger = logging.getLogger(__name__)

# macOS-specific imports for active window title detection
try:
    from Quartz import (
        CGWindowListCopyWindowInfo,
        kCGNullWindowID,
        kCGWindowListOptionOnScreenOnly,
        kCGWindowListExcludeDesktopElements,
    )

    _HAS_QUARTZ = True
except ImportError:
    _HAS_QUARTZ = False
    logger.warning(
        "pyobjc-framework-Quartz not available — window titles will be 'Unknown'")


def _get_active_window_title_macos() -> str:
    """Use Quartz APIs to get the frontmost window's owner name and title."""
    try:
        options = kCGWindowListOptionOnScreenOnly | kCGWindowListExcludeDesktopElements
        window_list = CGWindowListCopyWindowInfo(options, kCGNullWindowID)

        for window in window_list:
            # Layer 0 = normal windows (not menubar, dock, etc.)
            if window.get("kCGWindowLayer", -1) != 0:
                continue

            owner = window.get("kCGWindowOwnerName", "")
            title = window.get("kCGWindowName", "")

            # Skip windows with no owner (system artifacts)
            if not owner:
                continue

            # The first layer-0 window in the list is the frontmost
            if title:
                return f"{owner} — {title}"
            return owner

    except Exception as exc:
        logger.error("Quartz window title lookup failed: %s", exc)

    return "Unknown"


class MSSCapturer:
    def __init__(self, blocklist: list[str]):
        self.blocklist = blocklist
        self.sct = mss.mss()

    def close(self) -> None:
        """Release the mss screen capture context."""
        try:
            self.sct.close()
        except Exception as exc:
            logger.warning("Error closing mss context: %s", exc)

    def get_active_window_title(self) -> str:
        """Returns the title of the currently active window (macOS)."""
        if _HAS_QUARTZ:
            return _get_active_window_title_macos()
        return "Unknown"

    def capture(self) -> Optional[ImageType]:
        title = self.get_active_window_title()

        # Simple blocklist check
        for blocked in self.blocklist:
            if blocked.lower() in title.lower():
                return None

        # Capture primary monitor
        monitor = self.sct.monitors[1]
        sct_img = self.sct.grab(monitor)

        # Convert to PIL Image
        img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        return img
