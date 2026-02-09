# WorkLens Architecture

## 1. System Overview

WorkLens is a **Protocol-Driven** Python application. It defines strict interfaces for its three main components—Capture, Analysis, Storage—and wires them together in a simple orchestration loop.

## 2. Directory Structure

The project follows a flat, modular structure designed for readability.

```text
worklens/
├── src/
│   ├── interfaces.py       # The 3 Core Protocols (ScreenCapturer, ContentAnalyzer, DataStorage)
│   ├── main.py             # Entry point & Orchestration Loop
│   ├── types.py            # Data Models (dataclasses/TypedDict)
│   └── impl/               # Concrete Implementations
│       ├── __init__.py
│       ├── mss_capture.py  # mss implementation
│       ├── openai_vlm.py   # OpenAI/Gemini implementation
│       └── json_storage.py # .jsonl file implementation
├── .env                    # Config (API Keys)
└── ARCHITECTURE.md
```

## 3. Core Protocols

The system relies on inversion of control. `main.py` does not know about `mss` or `openai`.

*   `ScreenCapturer`: `capture() -> Optional[Image]`
*   `ContentAnalyzer`: `analyze(image) -> AnalysisResult`
*   `DataStorage`: `save(data)`

## 4. System Data Flow

```mermaid
graph TD
    A[Timer Loop] -->|Trigger| B(ScreenCapturer)
    B -->|Image| C(ContentAnalyzer - VLM)
    C -->|AnalysisResult| D{Is Work?}
    D -->|Yes| E(DataStorage)
    D -->|No| F[Discard]
    E -->|Append| G[worklens.jsonl]
```

## 5. Technology Stack

*   **Runtime:** Python 3.12+
*   **Capture:** `mss`
*   **AI:** `openai` (or `google-generativeai`)
*   **Config:** `python-dotenv`
*   **Validation:** Standard `dataclasses` (No heavy Pydantic usage unless necessary for JSON parsing).

## 6. Configuration (`.env`)

| Variable         | Type   | Default      | Description                                                     |
| :--------------- | :----- | :----------- | :-------------------------------------------------------------- |
| `OPENAI_API_KEY` | string | _(required)_ | API key for the Cloud VLM provider                              |
| `INTERVAL`       | int    | `5`          | Seconds between each capture cycle                              |
| `BLOCKLIST`      | string | `""`         | Pipe-delimited window titles to skip (e.g. `"TikTok\|YouTube"`) |

## 7. VLM Prompt & Expected Response

### Prompt Template

The following prompt is sent to the VLM alongside the captured screenshot:

```text
You are a work activity classifier. Analyze the screenshot and respond ONLY with valid JSON.

Classify the activity as "WORK" or "NON_WORK".
- WORK: coding, professional communication, documentation, research for a task.
- NON_WORK: social media scrolling, entertainment, gaming.

If WORK, extract details. If NON_WORK, set all fields to null except category.

Respond with this exact JSON structure:
{
  "category": "WORK" | "NON_WORK",
  "application": "<app name or null>",
  "task": "<brief task summary or null>",
  "context": "<extracted text/code snippet or null>",
  "confidence": <0.0-1.0>
}
```

### Example Response (WORK)

```json
{
  "category": "WORK",
  "application": "VS Code",
  "task": "Implementing WorkLens capture module",
  "context": "class MSSCapturer: def capture(self)...",
  "confidence": 0.92
}
```

### Example Response (NON_WORK)

```json
{
  "category": "NON_WORK",
  "application": null,
  "task": null,
  "context": null,
  "confidence": 0.88
}
```
