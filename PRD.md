# Product Requirements Document (PRD): Local AI Screen Monitor

**Project Name:** WorkLens (Internal Prototype)
**Version:** 1.0
**Status:** Draft
**Type:** Desktop Application / Background Service

---

## 1. Executive Summary
WorkLens is a locally hosted screen monitoring tool designed to autonomously track, analyze, and categorize user screen activity. Unlike traditional activity trackers that rely on URL logging or mouse movement, WorkLens uses **Computer Vision (VLM)** and **Large Language Models (LLM)** to "see" and "understand" screen content.

The system captures screen data every 5 seconds, extracts visible text/context, and filters it through an AI logic layer. Work-related activities (e.g., coding, professional outreach) are analyzed and stored with context. Non-work activities (e.g., social media scrolling) are identified and immediately discarded to ensure efficiency and relevance.

**Key Differentiator:** Semantic Content Understanding & Modular AI Architecture (Cloud/Local Hybrid).

---

## 2. Goals & Objectives
* **Build a functional pipeline:** Screen Capture $\rightarrow$ VLM Analysis $\rightarrow$ LLM Filtering $\rightarrow$ Database.
* **Achieve granular context:** Differentiate between "Browsing LinkedIn for leads" (Work) and "Browsing TikTok" (Non-Work).
* **Extract actionable data:** Capture specific code snippets or message drafts from the screen imagery.
* **Demonstrate intelligent filtering:** Prove the system minimizes storage bloat by discarding irrelevant data.

---

## 3. Functional Requirements

### 3.1 Screen Capture Module ("The Eye")
* **FR-01:** The system must capture the primary display content.
* **FR-02:** Capture interval shall be set to **5 seconds** (configurable).
* **FR-03:** Capture mechanism must use `mss` for high-performance, in-memory capture.
* **FR-04:** Images must be buffered in RAM only and never written to disk during processing.

### 3.2 Visual Analysis Engine ("The Vision")
* **FR-05:** Integrate a Cloud VLM Interface (e.g., OpenAI GPT-4o, Gemini). Architecture must allow swapping for local models later, but priority is Cloud accuracy.
* **FR-07:** The VLM input prompt must perform both **Analysis** and **Classification**.
* **FR-08:** The VLM must output a structured JSON containing:
    1. Classification (`WORK` / `NON_WORK`).
    2. Active Application Name.
    3. Task Summary.
    4. Extracted Context (Text/Code).

### 3.3 Validation Layer
* **FR-09:** Validate the VLM's JSON output using standard `dataclasses` and simple checks.
* **FR-10:** Check the VLM's classification field.
* **FR-11:**
    *   **If NON_WORK:** Trigger a "Discard" action.
    *   **If WORK:** Validate JSON structure and trigger "Save".

### 3.4 Data Storage
* **FR-13:** Use structured file storage (JSON Lines - `.jsonl`) for simplicity and append-only performance.
* **FR-14:** Storage must only occur for activities classified as `WORK`.
* **FR-15:** Data schema must include: Timestamp, App Name, Summary, Extracted Context (Text/Code), and Classification Confidence.

### 3.5 Future Scope (Out of v1.0)
> The following requirements are deferred. v1.0 focus is the core pipeline only.

* **FR-16:** _(Deferred)_ Provide a Command Line Interface (CLI) for user interaction.
* **FR-17:** _(Deferred)_ Implement command `worklens status` to check service health.
* **FR-18:** _(Deferred)_ Implement command `worklens summary` to view a text-based report of captured work logs.

---

## 4. Technical Architecture

### Pipeline Flow
1.  **Trigger (Every 5s):**
    *   Check **Window Title** (Blocklist/Allowlist).
    *   Capture screen frame (Memory only).
2.  **Processing (Cloud VLM):**
    *   Send frame to Cloud API (e.g., OpenAI).
    *   *Prompt:* "Classify as WORK/NON_WORK. If WORK, extract app, task, and context."
3.  **Validation & Storage:**
    *   Parse and Validate JSON response (dataclasses).
    *   If `WORK`: Append to `work_logs.jsonl`
**Scenario: Coding (Saved)**
```json
{
  "timestamp": "2026-02-09T14:30:05Z",
  "application": "VS Code",
  "task": "Python Backend Development",
  "context": "def process_image(img): ... return json_response",
  "confidence": 0.93
}