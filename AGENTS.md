# AGENTS.md

> **Welcome, Agent.**
> This file is your primary source of truth for working effectively within the `worklens` repository.
> **Current Focus**: Simplicity, Modularity, and Speed.

## 1. Project Overview

**WorkLens** is a lightweight background service that logs work activity using Cloud VLMs.
**Philosophy**: "Protocol-First". We define interfaces, then implement them. No complex optimizations.

## 2. Build & Development

### Prerequisites
-   Python 3.12+
-   `uv` (Package Manager)
-   `.env` file with `OPENAI_API_KEY` (or equivalent)

### Core Commands

| Action      | Command                     |
| :---------- | :-------------------------- |
| **Install** | `uv sync`                   |
| **Run**     | `uv run python -m src.main` |

## 3. Code Style & Quality Guidelines

### 3.1. Protocol-First Architecture
*   **Rule**: `src/main.py`'s orchestration logic (`main_loop`) MUST NOT import from `src/impl/`.
*   **Rule**: The **only exception** is the `main()` bootstrap function, which wires concrete implementations via dependency injection.
*   **Rule**: It should only import from `src/interfaces.py` and accept implementations via dependency injection.
*   **Rule**: Concrete implementations reside strictly in `src/impl/`.

### 3.2. Simplicity
*   **Rule**: No premature optimization (e.g., custom caching, complex threading) unless specified.
*   **Rule**: Use standard libraries where possible.
*   **Rule**: Validation should be lightweight (standard dataclasses + simple checks).
*   **Rule**: On API or processing errors: **log the error and skip to the next interval**. No retry logic, no exponential backoff.

### 3.3. File Structure
*   `src/interfaces.py`: Abstract Protocol definitions.
*   `src/models.py`: Data models.
*   `src/impl/`: Concrete classes.
*   `src/main.py`: The orchestration loop.

## 4. Current State

| Component          | File                       | Status                                                             |
| :----------------- | :------------------------- | :----------------------------------------------------------------- |
| Interfaces         | `src/interfaces.py`        | ✅ Done                                                             |
| Data Models        | `src/models.py`            | ✅ Done                                                             |
| Orchestration Loop | `src/main.py`              | ✅ Done                                                             |
| Screen Capture     | `src/impl/mss_capture.py`  | ⚠️ Partial — `get_active_window_title()` is a hardcoded placeholder |
| VLM Analysis       | `src/impl/openai_vlm.py`   | ✅ Done                                                             |
| JSON Storage       | `src/impl/json_storage.py` | ✅ Done                                                             |

## 5. Development Workflow
1.  Read `PRD.md` and `ARCHITECTURE.md`.
2.  Define `Protocol`s in `src/interfaces.py`.
3.  Implement concrete classes in `src/impl/`.
4.  Wire them in `src/main.py`.
