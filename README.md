# WorkLens

Lightweight background service that logs work activity using Cloud VLMs.

Captures your screen every few seconds, sends it to a vision model (GPT-4o) for analysis, and stores structured work logs — discarding non-work activity automatically.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) package manager
- macOS (for active window title detection)
- OpenAI-compatible API key

## Setup

```bash
# Install dependencies
uv sync

# Configure environment
cp .env.example .env
# Edit .env with your API key
```

### `.env` variables

| Variable          | Description                           | Default         |
| :---------------- | :------------------------------------ | :-------------- |
| `OPENAI_API_KEY`  | API key for the vision model          | *(required)*    |
| `OPENAI_BASE_URL` | Custom API endpoint (e.g. OpenRouter) | OpenAI default  |
| `VLM_MODEL`       | Model identifier                      | `openai/gpt-4o` |
| `INTERVAL`        | Capture interval in seconds           | `5`             |
| `BLOCKLIST`       | Pipe-separated app names to skip      | *(empty)*       |
| `LOG_LEVEL`       | Logging verbosity                     | `INFO`          |

## Usage

```bash
uv run python -m src.main
```

Press `Ctrl+C` to stop. A session summary is printed on exit:

```
WorkLens stopped. Session stats:
  Cycles: 142 | Work: 98 | Non-Work: 31 | Skipped: 8 | Errors: 5
```

Work logs are appended to `worklens.jsonl`.

## Architecture

```
Screen Capture (mss) → VLM Analysis (GPT-4o) → JSON Storage
```

- **Protocol-first** — interfaces in `src/interfaces.py`, implementations in `src/impl/`
- **Images never touch disk** — all encoding is in-memory
- **Error philosophy** — log and skip, no retries

## Project Structure

```
src/
  interfaces.py       # Protocol definitions
  models.py           # Data models (WorkLog, ImageType)
  main.py             # Orchestration loop + bootstrap
  impl/
    mss_capture.py    # Screen capture + macOS window title
    openai_vlm.py     # Vision model integration
    json_storage.py   # JSONL persistence
```
