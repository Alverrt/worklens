# Feature: Core Pipeline v1 — End-to-End Implementation

**Status**: In Progress
**Owner**: Agent

## Overview

Bring the WorkLens core pipeline from scaffold to fully functional. This covers every gap between the current stub state and a working `Screen Capture → VLM Analysis → Storage` loop: project dependency setup, real macOS window title detection, OpenAI Vision API integration (encoding, calling, parsing), and production hardening.

## Current State Audit

| Component      | File                       | State  | Gap |
| -------------- | -------------------------- | ------ | --- |
| Interfaces     | `src/interfaces.py`        | ✅ Done | —   |
| Data Models    | `src/models.py`            | ✅ Done | —   |
| Orchestration  | `src/main.py`              | ✅ Done | —   |
| Screen Capture | `src/impl/mss_capture.py`  | ✅ Done | —   |
| VLM Analysis   | `src/impl/openai_vlm.py`   | ✅ Done | —   |
| JSON Storage   | `src/impl/json_storage.py` | ✅ Done | —   |
| Dependencies   | `pyproject.toml`           | ✅ Done | —   |

---

## Implementation Phases

### Phase 1: Project Dependencies & Environment ✅
**Goal**: Establish a reproducible dev environment so `uv sync && uv run python src/main.py` actually resolves all imports.

- [x] Create `pyproject.toml` with metadata and all dependencies:
  - `mss` — screen capture
  - `Pillow` — image manipulation
  - `openai` — VLM API client
  - `python-dotenv` — `.env` loading
  - `aiofiles` — async file I/O (used by `json_storage.py`)
  - `pyobjc-framework-Quartz` — macOS active window title (platform-specific)
- [x] Run `uv sync` and verify clean install
- [x] Run `uv run python -c "from src.interfaces import ScreenCapturer; print('OK')"` — verify import chain works

**Definition of Done**: `uv sync` exits 0, all imports resolve without `ModuleNotFoundError`.

---

### Phase 2: Screen Capture — Real Active Window Title (macOS) ✅
**Goal**: Replace the hardcoded placeholder in `MSSCapturer.get_active_window_title()` with a real macOS implementation using Quartz.

- [x] Implement `get_active_window_title()` using `Quartz.CGWindowListCopyWindowInfo` to get the frontmost app's window title
- [x] Return `"Unknown"` as fallback if the API call fails (log & skip philosophy)
- [x] Test manually: run the method, switch between apps, verify titles are correct
- [x] Verify blocklist filtering works with real titles (e.g., add `"Safari"` to blocklist, open Safari, confirm capture returns `None`)

**Implementation Notes**:
- Use `Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements`
- The frontmost window is the one with `kCGWindowLayer == 0` and highest `kCGWindowNumber` (or use `NSWorkspace` for active app name)
- Keep it simple: app name + window title concatenated, e.g. `"VS Code — main.py — worklens"`

**Definition of Done**: Switching to different apps and calling the method returns their actual window titles.

---

### Phase 3: VLM Integration — Image Encoding & Compression ✅
**Goal**: Prepare captured PIL Images for the OpenAI Vision API by encoding to base64 with sensible size constraints.

- [x] Add a private method `_encode_image(self, image: ImageType) -> str` to `OpenAIVLM`
- [x] Resize the image: cap the longest edge at **1920px** (maintain aspect ratio) — this balances detail vs. API cost
- [x] Compress to JPEG with quality=75 into an in-memory `BytesIO` buffer (never touch disk — per FR-04)
- [x] Base64-encode the JPEG bytes and return as a `data:image/jpeg;base64,...` URI string
- [x] Test: capture a screenshot, encode it, verify the base64 string is valid and under ~1MB

**Implementation Notes**:
- `Image.thumbnail((1920, 1920))` for resize (mutates in-place, preserves aspect ratio)
- `io.BytesIO` for in-memory JPEG buffer
- `base64.b64encode(buf.getvalue()).decode("utf-8")` for encoding
- The `detail` parameter on the OpenAI API should be `"auto"` (let the model decide tile count)

**Definition of Done**: A real screenshot round-trips through `_encode_image()` and produces a valid base64 string.

---

### Phase 4: VLM Integration — OpenAI API Call ✅
**Goal**: Make a real `gpt-4o` Vision API call with the prompt defined in `ARCHITECTURE.md`.

- [x] Initialize `openai.AsyncOpenAI(api_key=...)` client in `__init__`
- [x] Implement the `analyze()` method body:
  1. Encode image via `_encode_image()`
  2. Build the message payload with the system prompt from `ARCHITECTURE.md` Section 7
  3. Call `client.chat.completions.create()` with:
     - `model="gpt-4o"`
     - `messages` containing the system prompt + user message with `image_url`
     - `max_tokens=300` (JSON response is small)
     - `temperature=0.1` (we want deterministic classification)
  4. Extract `response.choices[0].message.content`
- [x] Handle API errors: `openai.APIError`, `openai.RateLimitError`, network errors → log and return `None` (per AGENTS.md: log & skip, no retries)
- [x] Store the prompt as a class constant `SYSTEM_PROMPT` for readability

**Implementation Notes**:
- The prompt is the exact text from `ARCHITECTURE.md` Section 7 "Prompt Template"
- Use `response_format={"type": "json_object"}` to enable JSON mode on the API — this guarantees valid JSON output
- This phase does NOT parse the JSON yet, just gets the raw string back

**Definition of Done**: A real screenshot is sent to GPT-4o and a raw JSON string is returned. API errors are caught and logged.

---

### Phase 5: VLM Integration — Response Parsing & Validation ✅
**Goal**: Parse GPT-4o's JSON response into a `WorkLog` or `None`, handling all edge cases.

- [x] Add a private method `_parse_response(self, raw_json: str) -> Optional[WorkLog]`
- [x] Parse the raw string with `json.loads()`
- [x] Check `category` field:
  - If `"NON_WORK"` → return `None` (discard)
  - If `"WORK"` → extract fields and build `WorkLog`
- [x] Validate required fields for WORK: `application`, `task`, `context` must be non-null strings; `confidence` must be a float in `[0.0, 1.0]`
- [x] Handle malformed responses:
  - `json.JSONDecodeError` → log warning, return `None`
  - Missing `category` key → log warning, return `None`
  - Missing/null WORK fields → log warning, return `None`
  - Unexpected `category` value → log warning, return `None`
- [x] Set `timestamp` to `datetime.now(timezone.utc).isoformat()` at parse time (not from VLM)
- [x] Wire `_parse_response` into `analyze()`: call API → parse → return

**Completed**: All parsing, validation, and error handling implemented in `src/impl/openai_vlm.py`.

**Implementation Notes**:
- Keep validation simple: `isinstance()` checks + `if not field` guards
- No Pydantic for now — plain manual checks as per AGENTS.md "lightweight validation"
- If we find manual parsing too brittle after E2E testing, we can revisit the Pydantic decision in a follow-up

**Definition of Done**: `analyze()` returns a valid `WorkLog` for work screenshots and `None` for non-work, with zero crashes on malformed input.

---

### Phase 6: End-to-End Integration & Manual Verification ✅
**Goal**: Run the complete pipeline for the first time and verify the full loop works.

- [x] Ensure `.env` has a valid `OPENAI_API_KEY` (OpenRouter-compatible endpoint)
- [x] Run `uv run python -m src.main`
- [x] **Test Case 1 — WORK**: Have VS Code or a terminal open. Verify:
  - Console prints `[ANALYZING] <real window title>...`
  - Console prints `[WORK] VS Code: <task description>`
  - `worklens.jsonl` has a new entry with real extracted context
- [x] **Test Case 2 — NON_WORK**: Open a social media site / entertainment app. Verify:
  - Console prints `[NON-WORK] Discarded.`
  - No new entry in `worklens.jsonl`
- [x] **Test Case 3 — Blocklist**: Add current browser to `BLOCKLIST` in `.env`. Verify:
  - Console prints `[SKIP] Blocked or ignore: <title>`
  - No API call made (saves cost)
- [x] **Test Case 4 — Error Resilience**: Temporarily set an invalid API key. Verify:
  - Console prints `[ERROR] ...`
  - Loop continues to next cycle (no crash)
- [x] Fix any issues discovered during testing
  - Renamed `src/types.py` → `src/models.py` (stdlib `types` conflict)
  - Added `base_url` and `model` config for OpenRouter compatibility
  - Updated run command to `uv run python -m src.main`

**Definition of Done**: All 4 test cases pass. The pipeline runs for at least 60 seconds (12 cycles) without crashing.

---

### Phase 7: Logging & Observability ✅
**Goal**: Replace ad-hoc `print()` statements with Python's `logging` module for proper observability.

- [x] Add `import logging` and configure a basic formatter in `main.py` (timestamp + level + message)
- [x] Replace all `print()` calls in `main.py` with appropriate log levels:
  - `[SKIP]` → `logger.debug()`
  - `[ANALYZING]` → `logger.info()`
  - `[WORK]` → `logger.info()`
  - `[NON-WORK]` → `logger.info()`
  - `[ERROR]` → `logger.error()`
- [x] Add `logger.warning()` calls in `openai_vlm.py` for parse failures and API errors
- [x] Add startup banner log: Python version, interval, blocklist count, storage path
- [x] Keep console output as the only handler (no file logging in v1)

**Definition of Done**: All output goes through `logging`. Log level is configurable via `LOG_LEVEL` env var (default `INFO`).

---

### Phase 8: Graceful Shutdown & Cycle Stats ✅
**Goal**: Clean up resources properly and give the user a summary on exit.

- [x] Track basic counters in `main_loop`: `cycles`, `work_count`, `non_work_count`, `error_count`, `skip_count`
- [x] On `KeyboardInterrupt` (Ctrl+C), print a summary:
  ```
  WorkLens stopped. Session stats:
    Cycles: 142 | Work: 98 | Non-Work: 31 | Skipped: 8 | Errors: 5
  ```
- [x] Close the `mss` screen capture context cleanly (`self.sct.close()`)
- [x] Ensure no dangling async tasks on shutdown

**Definition of Done**: Ctrl+C produces a stats summary and exits cleanly with code 0. No resource warnings.

---

## Notes & Constraints

- **Protocol-First**: `main_loop()` must NOT import from `src/impl/`. Only the `main()` bootstrap does.
- **Error Philosophy**: Log and skip. No retries, no backoff, no circuit breakers.
- **Disk Policy**: Images never touch disk (FR-04). All encoding is in-memory.
- **Platform**: Phase 2 (window title) is macOS-specific. Linux/Windows support is out of scope for v1.
- **Cost Awareness**: Image compression in Phase 3 is critical — uncompressed 4K screenshots would burn API credits fast.
- **Pydantic Escape Hatch**: If Phase 5 manual parsing proves too fragile during Phase 6 testing, we can add `pydantic` as a targeted dependency for `WorkLog` JSON parsing only. Decision deferred until after E2E results.
- **Phase Tracking**: When a phase is completed, mark all its checklist items as `[x]` and append ` ✅` to the phase heading. Keep the state audit table in sync.
