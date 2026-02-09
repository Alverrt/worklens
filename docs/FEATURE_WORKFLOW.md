# Feature Planning Workflow

This document outlines the standard procedure for planning and implementing new features in `worklens`.

## 1. When to Create a Plan

Whenever a new feature is proposed or requested that involves more than a simple bug fix or minor tweak, a dedicated feature plan MUST be created. This ensures clarity, tracks progress, and prevents scope creep.

## 2. Where to Store the Plan

All feature plans reside in the `docs/features/` directory.

- **Naming Convention**: `docs/features/[feature_name].md` (snake_case)
- **Example**: `docs/features/invoice_ocr_integration.md`

## 3. The "Small Phases" Philosophy

**Divide and Conquer.**
Do not attempt to plan a massive feature as a single monolithic block. Break it down into **small, verifiable phases**.

- **Phase Duration**: Each phase should be implementable in 1-2 coding sessions.
- **Verifiability**: Each phase must have a clear "Definition of Done".
- **Checklists**: Use `- [ ]` markdown checklists to track granular tasks.

## 4. Feature Plan Template

Copy the structure below when creating a new feature plan.

```markdown
# Feature: [Feature Name]

**Status**: [Planning | In Progress | Completed]
**Owner**: [Ideally a human or specific agent role]

## Overview
A brief, 2-3 sentence description of what this feature does and why it provides value.

## Implementation Phases

### Phase 1: [Name - e.g., Interface & Data Model]
**Goal**: Get the skeleton working.
- [ ] Define Protocol in `src/interfaces.py` (if new)
- [ ] Create/update data models in `src/types.py`
- [ ] Create stub implementation in `src/impl/`
- [ ] Wire into `main.py` bootstrap
- [ ] Manual verification: run `uv run python src/main.py` and check output

### Phase 2: [Name - e.g., Core Logic Implementation]
**Goal**: Make it functional.
- [ ] Implement real logic in `src/impl/` class
- [ ] Handle error cases (log & skip)
- [ ] Manual verification with real data

### Phase 3: [Name - e.g., Polish & Integration]
**Goal**: Make it production-ready.
- [ ] Add logging for observability
- [ ] Optimize performance (if needed)
- [ ] Final manual E2E verify

## Notes & Constraints
- Must follow Protocol-First architecture (see `AGENTS.md`)
- Concrete implementations only in `src/impl/`
```

## 5. Execution Workflow

1.  **Create** the plan file in `docs/features/`.
2.  **Review** the plan (Human + Agent).
3.  **Execute** Phase 1.
4.  **Mark** items as done ` - [x]`.
5.  **Verify** Phase 1 manually.
6.  **Update Plan**: Add a brief "Implementation Details" note under the completed phase in the plan file.
7.  **Proceed** to Phase 2.
