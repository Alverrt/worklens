from typing import Protocol, Optional, Any
from .models import WorkLog, ImageType


class ScreenCapturer(Protocol):
    """Protocol for capturing the screen content."""

    def capture(self) -> Optional[ImageType]:
        """Captures the primary monitor. Returns None if capture fails or is blocked."""
        ...

    def get_active_window_title(self) -> str:
        """Returns the title of the currently active window."""
        ...


class ContentAnalyzer(Protocol):
    """Protocol for analyzing screen content using AI."""

    async def analyze(self, image: ImageType) -> Optional[WorkLog]:
        """
        Sends image to VLM.
        Returns WorkLog if 'WORK'.
        Returns None if 'NON_WORK' or error.
        """
        ...

    async def summarize_session(self, logs: list[WorkLog]) -> str:
        """
        Generate a rich end-of-session summary from collected work logs.
        Returns a markdown-formatted string with insights, timeline, and notes.
        """
        ...


class DataStorage(Protocol):
    """Protocol for persisting work logs."""

    async def save(self, log: WorkLog) -> None:
        """Appends the log to storage."""
        ...
