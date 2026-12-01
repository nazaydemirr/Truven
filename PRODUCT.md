# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Truven is currently designed as a single-user workspace. The user signs in locally or enters the app, creates one or more companies, opens projects under those companies, uploads data, cleans it, analyzes it, reviews uncertain decisions, and produces insights or reports.

The primary user is not modeled as a separate enterprise role yet. The same person acts as project owner, data reviewer, analyst, and report consumer.

## Product Purpose

Truven turns raw business data into cleaner, analyzable, evidence-backed outputs. It helps one user organize work by company and project, import data sources, inspect and clean data, run analysis, review uncertain steps, publish verified insights, and export reports.

Success means the user can move from a messy source file to a trustworthy insight or report without losing the source context, without silent data mutation, and without treating AI text as a final answer.

## Positioning

Truven is not only a data-cleaning tool and not only an AI analytics tool. Its position is the workflow that connects data cleaning, analysis, human review, verified evidence, AI-assisted explanation, and report generation inside one project-scoped workspace.

The distinctive mechanism is the combination of:

- company and project context as the working boundary;
- immutable raw and clean versions;
- small async jobs instead of one large opaque task;
- deterministic calculations and verifiable evidence;
- human review for low-confidence or potentially risky changes;
- AI used for planning and explanation, not unverified final numbers.

## Operating Context

The core workflow is:

`Company -> Project -> Sources -> Cleaning -> Review -> Analysis -> Insight -> Report`

The user may work across multiple companies and projects, but the active project is always the boundary for visible data, reviews, insights, and reports.

Long-running work should continue in the background. The user should be able to navigate away, inspect progress, recover from failures, retry a failed step, and see what was preserved.

## Capabilities and Constraints

- The app imports structured sources and can represent document/image sources through extraction or reviewable table candidates.
- Raw data should be preserved; cleaning creates separate clean versions.
- Risky or uncertain transformations should not apply silently.
- Analysis should be broken into smaller jobs or stages.
- Backend work should become more asynchronous over time, with clear job states and retryable steps.
- AI may assist with understanding, planning, explaining, suggested questions, and reports, but it should not fabricate values or bypass deterministic evidence.
- The frontend should expose progress, lineage, and review status without overwhelming the user with implementation details.

## Brand Commitments

The product name is Truven. The interface language is Turkish. The current product promise is evidence-backed data cleaning and analysis, not a decorative dashboard or a generic chatbot.

## Evidence on Hand

Existing repository evidence:

- `README.md` describes the hierarchy as `Workspace -> Şirket -> Proje -> Veri setleri / İncelemeler / İçgörüler / Raporlar`.
- `DESIGN.md` defines an evidence-led enterprise workspace direction.
- `backend/app/main.py` contains project-scoped import, cleaning, review, analysis, insight, AI explanation, and report endpoints.
- `frontend/src/App.tsx` contains the current single-user app shell, company/project selector, Data Hub, Insights, Reports, and Review Queue navigation.

No external brand assets, customer proof, formal role matrix, or production multi-tenant user model are confirmed yet.

## Product Principles

- Keep the active company and project visible at all times.
- Break work into small, inspectable, retryable stages.
- Preserve raw data and show when a clean version or derived source was created.
- Present insights only with evidence, scope, confidence, and limitations.
- Ask for user review only when uncertainty or risk makes it meaningful.

## Accessibility & Inclusion

The product should remain usable as a dense web application in Turkish. Future UI work should preserve keyboard access, readable contrast, visible focus, non-color-only statuses, and responsive behavior for desktop-first data workflows.
