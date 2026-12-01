# Context-First Workspace Redesign

## Goal

Make every Truven screen operate in a visible active company and project context, replace technical navigation with user-oriented tasks, and prevent demo insights or inactive AI controls from being presented as live results.

## Navigation

The desktop sidebar contains five primary destinations: **Ana sayfa**, **Veri ve analiz**, **İçgörüler**, **Raporlar**, and **Karar bekleyenler**. “Karar bekleyenler” replaces “İnceleme kuyruğu” and shows a count only when action is required. Dataset connections move under Veri ve analiz. “Kanıta sor” is removed from global navigation and appears only from a verified insight.

## Context model

The app shell displays a company switcher and project switcher above navigation. Each keeps the active selection across destinations and offers “Yeni şirket ekle” or “Yeni proje oluştur” in its own menu. All pages request and render only resources belonging to the selected company/project. An empty selection has one guided next step, never a generic error.

## Home and states

Home answers one question: what should I do next? It shows a context-aware next action, real pending decisions, recent project work, and the last verified project insight. It never renders sample jobs, review counts, or sample insights. Loading has a skeleton; errors use a plain Turkish explanation, retry action, and no raw “Failed to fetch” text; zero data uses a guided company → project → data path.

## Tooltips and copy

Every navigation item has a focusable tooltip with purpose and use case. Page titles and data concepts have adjacent accessible info controls. Tooltips use `aria-describedby`, open by hover or keyboard focus, and do not hide critical instructions that must remain visible. Technical language is replaced with “Karar bekleyenler”, “Veri eşleştirmeleri”, “Kanıta soru sor”, and scope-specific explanations.

## Insights and Ask AI

Only real verified insight API responses appear in the insight list, Home feature, and evidence drawer. No verified insight produces an explanatory empty state. Ask AI is an insight-detail action, disabled/absent without evidence, and remains clearly marked as evidence-only until a real question-answer endpoint exists. No static response is presented as AI output.

## Verification

Unit/component tests cover active context propagation, empty/error/retry UI, navigation labels/tooltips, and absence of demo insight. API integration tests verify cross-project isolation, verified-only insight rendering, and query failure handling. A final bounded browser pass checks desktop and mobile context, menus, tooltips, and empty states.
