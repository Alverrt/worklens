import json
import aiofiles
from ..interfaces import DataStorage
from ..models import WorkLog


class JSONLineStorage:
    def __init__(self, filepath: str = "worklens.jsonl"):
        self.filepath = filepath

    async def save(self, log: WorkLog) -> None:
        entry = {
            "timestamp": log.timestamp,
            "application": log.application,
            "task": log.task,
            "detail": log.detail,
            "project": log.project,
            "technologies": log.technologies,
            "context": log.context,
            "notes": log.notes,
            "confidence": log.confidence
        }
        async with aiofiles.open(self.filepath, mode='a') as f:
            await f.write(json.dumps(entry) + "\n")
