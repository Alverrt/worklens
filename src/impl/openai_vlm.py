import json
import base64
import io
import logging
from typing import Optional
from datetime import datetime, timezone
from PIL import Image
from openai import AsyncOpenAI, APIError, RateLimitError
from ..interfaces import ContentAnalyzer
from ..models import WorkLog, ImageType

logger = logging.getLogger(__name__)

MAX_DIMENSION = 1920
JPEG_QUALITY = 75

SYSTEM_PROMPT = """You are an expert work activity analyst and personal productivity assistant. Your job is to deeply analyze screenshots of a user's work and extract maximum value — not just what they're doing, but WHY it matters and what's notable.

Classify the activity as "WORK" or "NON_WORK".
- WORK: coding, professional communication, documentation, design, research, DevOps, project management, learning.
- NON_WORK: social media scrolling, entertainment, gaming, personal browsing.

If WORK, extract rich, detailed information as if you're building a work journal for the user:

- **application**: Exact app name (e.g. "VS Code", "Chrome — GitHub PR Review", "Slack — #backend channel").
- **task**: A specific, actionable summary (e.g. "Implementing JWT token refresh logic in auth middleware" NOT "Writing code").
- **detail**: A thorough 2-4 sentence description of the visible work. Read everything on screen. Mention specific filenames, function/class names, variable names, error messages, URLs, PR titles, branch names, ticket numbers, email subjects, message content — anything concrete you can extract. Be a detective.
- **project**: The project or repository name if visible anywhere (title bar, sidebar, breadcrumb, terminal path, git status). Use "Unknown" if truly not visible.
- **technologies**: All programming languages, frameworks, libraries, tools, services visible (e.g. ["Python", "asyncio", "OpenAI API", "Docker", "PostgreSQL"]).
- **context**: The most important visible text verbatim — a code snippet being edited, an error message, a key paragraph, a chat message. Copy it exactly, up to 300 chars.
- **notes**: A list of 1-3 insightful observations a smart assistant would note for the user. These should be VALUABLE — things like:
  • "You're handling the error case for API timeouts but not for rate limits — might want to add that"
  • "This is the 3rd time this session you've been on this PR — consider breaking it into smaller reviews"
  • "The function `process_batch` is getting long (~80 lines visible) — could benefit from extraction"
  • "You have 4 unread Slack DMs visible in the sidebar"
  • "The test at line 45 is asserting equality but the expected value looks wrong"
  • "You're researching OAuth2 PKCE flow — the RFC 7636 link in your tab might be useful to bookmark"
  Think: what would a senior colleague notice if they glanced at your screen?

If NON_WORK, set all fields to null except category.

Respond with this exact JSON structure:
{
  "category": "WORK" | "NON_WORK",
  "application": "<app name or null>",
  "task": "<specific task summary or null>",
  "detail": "<thorough 2-4 sentence description or null>",
  "project": "<project/repo name or null>",
  "technologies": ["<tech1>", "<tech2>"] | null,
  "context": "<verbatim key text from screen or null>",
  "notes": ["<insight 1>", "<insight 2>"] | null,
  "confidence": <0.0-1.0>
}"""


class OpenAIVLM:
    def __init__(self, api_key: str, base_url: Optional[str] = None, model: str = "google/gemini-3-flash-preview"):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        kwargs: dict = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        self.client = AsyncOpenAI(**kwargs)

    def _encode_image(self, image: ImageType) -> str:
        """Resize, compress to JPEG, and return as a base64 data URI string.

        - Caps longest edge at 1920px (preserves aspect ratio).
        - Compresses to JPEG quality=75 in-memory (never touches disk).
        - Returns ``data:image/jpeg;base64,...`` URI ready for the OpenAI API.
        """
        img: Image.Image = image.copy()
        img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.LANCZOS)

        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=JPEG_QUALITY)
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

        logger.debug(
            "Encoded image: %dx%d -> %dx%d, %d bytes base64",
            image.width, image.height, img.width, img.height, len(b64),
        )
        return f"data:image/jpeg;base64,{b64}"

    async def analyze(self, image: ImageType) -> Optional[WorkLog]:
        """Send screenshot to GPT-4o, parse response into WorkLog or None."""
        # 1. Encode image
        data_uri = self._encode_image(image)

        # 2. Build message payload and call API
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {"url": data_uri, "detail": "auto"},
                            }
                        ],
                    },
                ],
                max_tokens=800,
                temperature=0.1,
                response_format={"type": "json_object"},
            )
        except (APIError, RateLimitError) as e:
            logger.error("OpenAI API error: %s", e)
            return None
        except Exception as e:
            logger.error("Unexpected error calling OpenAI: %s", e)
            return None

        raw_json = response.choices[0].message.content
        logger.debug("VLM raw response: %s", raw_json)

        # 3. Parse response
        return self._parse_response(raw_json)

    def _parse_response(self, raw_json: str) -> Optional[WorkLog]:
        """Parse GPT-4o JSON into a WorkLog (WORK) or None (NON_WORK / error)."""
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError as e:
            logger.warning("Failed to parse VLM JSON: %s", e)
            return None

        category = data.get("category")
        if category not in ("WORK", "NON_WORK"):
            logger.warning("Unexpected category value: %r", category)
            return None

        if category == "NON_WORK":
            return None

        # Validate required WORK fields
        application = data.get("application")
        task = data.get("task")
        detail = data.get("detail", "")
        project = data.get("project", "Unknown")
        technologies = data.get("technologies") or []
        context = data.get("context")
        notes = data.get("notes") or []
        confidence = data.get("confidence")

        if not isinstance(application, str) or not application:
            logger.warning("Missing or invalid 'application' field")
            return None
        if not isinstance(task, str) or not task:
            logger.warning("Missing or invalid 'task' field")
            return None
        if not isinstance(context, str) or not context:
            logger.warning("Missing or invalid 'context' field")
            return None
        if not isinstance(confidence, (int, float)) or not (0.0 <= confidence <= 1.0):
            logger.warning("Invalid 'confidence' value: %r", confidence)
            return None

        # Ensure technologies is a list of strings
        if not isinstance(technologies, list):
            technologies = []
        technologies = [str(t) for t in technologies if t]

        # Ensure notes is a list of strings
        if not isinstance(notes, list):
            notes = []
        notes = [str(n) for n in notes if n]

        return WorkLog(
            timestamp=datetime.now(timezone.utc).isoformat(),
            application=application,
            task=task,
            detail=str(detail) if detail else "",
            project=str(project) if project else "Unknown",
            technologies=technologies,
            context=context,
            notes=notes,
            confidence=float(confidence),
        )

    async def summarize_session(self, logs: list) -> str:
        """Generate a rich end-of-session summary using the LLM."""
        if not logs:
            return "No work activity was recorded this session."

        # Build a compact representation of the session
        entries = []
        for log in logs:
            entry = (
                f"[{log.timestamp}] {log.application} — {log.task}\n"
                f"  Detail: {log.detail}\n"
                f"  Project: {log.project} | Tech: {', '.join(log.technologies)}\n"
                f"  Context: {log.context}\n"
                f"  Notes: {'; '.join(log.notes)}"
            )
            entries.append(entry)

        session_data = "\n\n".join(entries)

        summary_prompt = f"""You are a senior productivity coach reviewing a developer's work session. Below are chronological snapshots of their screen activity.

Write a comprehensive, valuable session report. Be specific — reference actual projects, files, functions, and tasks from the data. Do NOT be generic.

Structure your report as:

## Session Overview
A 2-3 sentence executive summary of what was accomplished.

## Work Timeline
A chronological narrative of what the user worked on, noting transitions between tasks and any patterns (e.g. context-switching, deep focus periods).

## Key Accomplishments
Bullet list of concrete things that were done or progressed.

## Insights & Observations
Smart observations a senior colleague would make:
- Patterns noticed (e.g. frequent context-switching, long debugging sessions)
- Suggestions for improvement
- Things that looked like they might need follow-up
- Any potential issues spotted in code/work visible on screen

## Projects Touched
List each project and what was done on it.

## Technologies Used
Consolidated list with brief context on how each was used.

---
SESSION DATA:
{session_data}"""

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a thoughtful productivity assistant that helps developers reflect on their work. Write detailed, specific, actionable summaries — never generic platitudes."},
                    {"role": "user", "content": summary_prompt},
                ],
                max_tokens=1500,
                temperature=0.3,
            )
            return response.choices[0].message.content or "Summary generation failed."
        except Exception as e:
            logger.error("Failed to generate session summary: %s", e)
            return f"Could not generate summary: {e}"
