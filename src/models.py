from dataclasses import dataclass
from typing import Optional, Any

# Using Any for Image to avoid tight coupling to Pillow/numpy in types
ImageType = Any


@dataclass
class WorkLog:
    """Standard schema for a recorded work unit."""
    timestamp: str          # ISO 8601
    application: str        # e.g. "VS Code"
    task: str               # e.g. "Refactoring API"
    # e.g. "Editing the get_users endpoint in users.py, adding pagination support"
    detail: str
    # e.g. "worklens", "my-app" (repo/project name if visible)
    project: str
    technologies: list[str]  # e.g. ["Python", "FastAPI"]
    context: str            # e.g. "def get_users(): ..."
    # e.g. ["Consider extracting helper fn", "PR has merge conflicts"]
    notes: list[str]
    confidence: float       # 0.0 - 1.0
