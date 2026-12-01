# Context-First Workspace Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace static/demo workspace UI with an accessible, context-first company/project experience across the application.

**Architecture:** Extract active company/project context and shell controls from `App.tsx`; all feature routes consume the same selected IDs. Home reads real project resources, while navigation stays concise and exposes specialized actions only in relevant contexts.

**Tech Stack:** React, TypeScript, Vitest, FastAPI API adapters, CSS design tokens.

## Global Constraints

- No sample insight, review count, job, or AI answer may be rendered as live data.
- Every label requiring explanation has an accessible tooltip; focus opens it.
- Selection and data must remain project-scoped across every destination.

---

### Task 1: Context switcher and safe company loading

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/App.test.tsx`
- Modify: `frontend/src/styles.css`

- [ ] Write a failing test asserting company load failure shows “Şirketler yüklenemedi”, a retry control, and no raw fetch error.
- [ ] Run `npm test -- App.test.tsx` and observe failure.
- [ ] Add loading/error/retry states; add company/project switchers with add actions; selecting a company resets the project and loads only its projects.
- [ ] Run `npm test -- App.test.tsx` and observe pass.

### Task 2: Purpose-led navigation and tooltips

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/App.test.tsx`
- Modify: `frontend/src/styles.css`

- [ ] Write failing tests for labels “Veri ve analiz” and “Karar bekleyenler”, focusable tooltip text, and absence of global “Kanıta sor”.
- [ ] Run the focused test and observe failure.
- [ ] Replace navigation with five destinations; route connections under Veri ve analiz; provide an accessible tooltip component for nav and title concepts.
- [ ] Run focused tests and production build.

### Task 3: Real home and verified insight boundary

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/features/insights/{InsightWorkspace,insightApi}.tsx`
- Modify: `frontend/src/App.test.tsx`
- Modify: `frontend/src/features/insights/InsightWorkspace.test.tsx`

- [ ] Write failing tests proving Home has no demo insight/review/job and renders explanatory empty states when no project insight exists.
- [ ] Run focused tests and observe failure.
- [ ] Load project resources through existing APIs, render verified insight only, move Ask AI to the verified insight detail action, and render unavailable guidance until an answer API exists.
- [ ] Run frontend suite and production build.

### Task 4: Bounded visual and integration QA

**Files:**
- Modify: `frontend/src/styles.css`
- Modify: `PLAN.md`
- Modify: `PROGRESS.md`

- [ ] Read `impeccable/reference/craft-floor.md` before UI edits.
- [ ] Apply desktop/mobile styles for switchers, error/empty states, tooltip placement, and five-item navigation.
- [ ] Run `npm test && npm run build`; inspect desktop and mobile in browser once, apply one batched correction pass, then rerun verification.
- [ ] Run `PYTHONPATH=backend python3 -m pytest backend/tests -q` and record actual results.
