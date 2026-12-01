# Truven Design System and Experience Specification

> **Product:** Truven  
> **Tagline:** Karmaşık veriden, kanıtlanmış içgörüye.  
> **Source of truth:** `Agentic_Data_Intelligence_Platform_PRD_v1.1`  
> **Document purpose:** Define the visual language, information architecture, interaction patterns, states, and acceptance criteria for the MVP interface.

---

## 1. Design Direction

Truven is a trustworthy data workspace, not a generic AI chatbot and not a decorative BI dashboard. The interface must help non-technical decision-makers move from messy source files to traceable conclusions without hiding uncertainty or technical evidence.

### 1.1 Product character

The experience should feel:

- **Trustworthy:** every automated action can be inspected, explained, and reversed where applicable.
- **Calm:** long-running workflows and complex data are presented without visual noise or artificial urgency.
- **Precise:** numbers, versions, filters, dates, confidence, and lineage are unambiguous.
- **Professional but not cold:** restrained color and strong typography are balanced with plain language and helpful guidance.
- **Data-first:** tables, comparisons, evidence, and state are prioritized over decorative cards.
- **Human-controlled:** the system acts autonomously only when confidence is sufficient and asks for input at true decision points.

### 1.2 Chosen visual approach

Use a **light, evidence-led enterprise workspace**:

- Warm off-white page background and white working surfaces.
- Deep teal as the primary action and brand color.
- Ink navy for authority, navigation, and high-emphasis text.
- Muted gold only for evidence/provenance emphasis, never as a general CTA color.
- Dense but breathable layouts with tables, split views, drawers, and progressive disclosure.
- Borders and tonal surfaces before shadows.
- Light mode only for the MVP; semantic tokens must keep a future dark theme possible.

### 1.3 Rejected directions

1. **Generic blue SaaS dashboard:** familiar but too interchangeable and weakens Truven's distinctive identity.
2. **Dark AI laboratory:** visually dramatic but tiring for long table sessions and likely to reinforce an opaque “AI magic” perception.
3. **Card-heavy analytics portal:** easy to generate but fragments relationships, wastes space, and performs poorly for dense data review.

---

## 2. Core Experience Principles

### 2.1 Evidence before eloquence

An insight is never presented as an unsupported paragraph. Its scope, sample, period, confidence, limitations, and evidence access must be visible in the first view or one clear interaction away.

### 2.2 Progressive disclosure, not hidden complexity

Show the decision first, supporting detail second, and full trace third:

1. **Summary:** what was found and why it matters.
2. **Evidence:** metrics, chart/table slice, sample, period, and limitations.
3. **Trace:** dataset version, filters, join conditions, run ID, step ID, and calculation lineage.

### 2.3 Interrupt only for uncertainty

High-confidence transformations run automatically and appear in Changes. Low-confidence or safety-sensitive decisions enter Review Queue. Do not turn the entire workflow into a wizard that requires confirmation at every stage.

### 2.4 State is always visible

The user must always know whether a job is queued, running, waiting for review, paused, failed, cancelled, or completed. Closing the browser must not visually imply cancellation.

### 2.5 Preserve context across transitions

Opening Review Queue from Data Hub must retain the originating workspace, dataset, tab, filters, and scroll context. After a decision, “Return to Data Hub” restores that context.

### 2.6 Never communicate meaning with color alone

Statuses and confidence classes always combine color with a label, icon, shape, or pattern. Charts must use direct labels or legends and offer exact values through accessible tables/tooltips.

---

## 3. Information Architecture

### 3.1 Global navigation

Use a persistent left sidebar on desktop:

1. **Home**
2. **New Analysis**
3. **Data Hub**
4. **Insights**
5. **Reports**
6. **Connections**
7. **Ask AI**
8. **Review Queue**

Navigation is organized by data and analysis activity, never by department. Review Queue includes a count badge only when action is required. Avoid badges on every item.

### 3.2 App shell

- **Desktop sidebar:** 248 px expanded; 72 px collapsed.
- **Top bar:** 56 px; workspace switcher, current job status, help, and account controls.
- **Main content:** fluid, max 1600 px on overview pages; full-width mode for tables and split review.
- **Page header:** breadcrumb when nested, page title, concise context, and one primary action maximum.
- **Optional context rail/drawer:** 360–440 px for evidence, filters, details, and lineage.

### 3.3 Navigation behavior

- Active destination uses a tinted teal surface, left indicator, and semibold text.
- Collapsed navigation must preserve accessible labels through tooltips and `aria-label`.
- Destructive or account actions do not sit among primary navigation items.
- On smaller screens, navigation becomes an overlay drawer; it does not shrink the data table to an unusable width.

---

## 4. Primary User Flow

The product flow is represented as a persistent, resumable workflow rather than a one-time linear wizard:

`Source → Understand → Structure → Clean → Quality → Review → Analyze → Verify → Insight → Export`

### 4.1 Flow presentation

- During New Analysis, show a compact stepper with the current stage, completed stages, and blocked stages.
- Once a workspace exists, move detailed progress into a **Job Status panel** so the application remains navigable while work continues.
- Completed steps are inspectable; future steps are not presented as clickable promises.
- A waiting-for-review state links directly to the exact pending item count.
- Estimated time is shown only when based on measured data; otherwise use “Processing” with completed operations and current stage.

### 4.2 New Analysis

Use a focused three-part start screen:

1. Optional analysis goal in plain language.
2. Source selection: device or Google Drive.
3. File queue with type, size, sheet count where known, validation state, and remove/retry controls.

The initial screen should not expose agent architecture, model names, or technical pipeline details. File limits and supported formats remain visible near the upload control.

### 4.3 Long-running jobs

- A global job indicator persists in the top bar.
- A job drawer lists current stage, completed stages, elapsed time, warnings, and safe cancellation.
- Navigating away shows a non-blocking message: “Analiz arka planda devam ediyor.”
- Cancellation requires confirmation and explains what will be preserved.
- Retry is tied to the failed step and must not appear as “start over” unless no checkpoint exists.

---

## 5. Screen Specifications

### 5.1 Home

Purpose: help the user resume work or start a new analysis.

Layout:

- Small welcome line and primary **New Analysis** action.
- “Needs your attention” section for Review Queue and failed/paused jobs.
- Recent workspaces in a compact table/list, not a repetitive card grid.
- Recent verified insights with confidence, dataset, and time scope.
- No decorative KPI tiles without a decision-making purpose.

### 5.2 New Analysis

Purpose: collect a goal and valid data sources with minimal friction.

Required states:

- Drag-over, uploading, validation, accepted, rejected, duplicate, limit exceeded, password protected, unsupported format, encoding ambiguity, and partial-import choice.
- Each rejected file shows a safe error message, exact reason, and next action.
- Multiple Excel sheets are listed as dataset candidates after discovery.

### 5.3 Data Hub

Purpose: inspect source data, cleaned versions, changes, issues, and analysis in one stable workspace.

Required tab order:

1. **Original Data**
2. **Cleaned Data**
3. **Changes**
4. **Quality Issues**
5. **Analysis**

Layout:

- Dataset selector and version selector remain visible above tabs.
- Main area uses a virtualized/paginated data table.
- Sticky column headers and optional pinned identifier column.
- Toolbar contains search, filter, column visibility, density, and export.
- Row counts always distinguish total, visible, excluded, and selected records.
- Original Data is visually read-only.
- Cleaned Data shows its parent version and last transformation time.
- Changes group operations by transformation type and show affected record counts.
- Quality Issues support `Exclude`, `Keep as-is`, and `Review` with bulk actions only when the consequences are identical and previewable.

### 5.4 Review Queue

Purpose: make uncertain decisions fast without encouraging careless approval.

Use the PRD-required split view:

- **Left pane:** queue, transformation proposal, reason, confidence, issue type, and affected record count.
- **Right pane:** before/after comparison, representative samples, impact summary, and related dataset/version.
- **Sticky action bar:** Approve, Reject, Edit; keyboard shortcuts may be added only with visible help and conflict checks.

Rules:

- Do not use a green “Approve all” button by default.
- Bulk approval is allowed only for homogeneous items with an impact preview.
- Edit opens structured controls rather than a raw JSON/text editor.
- Decision confirmation shows the resulting dataset version/checkpoint update.
- Waiting time is metadata, not an alarm unless an actual SLA exists.

### 5.5 Connections

Purpose: explain whether two datasets can be joined reliably without implying causation.

Layout:

- Dataset pair selector at top.
- Suggested join keys in a comparison table.
- Coverage, cardinality, type compatibility, value overlap, and time granularity shown as separate measures.
- Use a compact relationship diagram only to show datasets and keys; do not simulate a knowledge graph.
- Low-confidence proposals require review and explain exactly which test failed.
- Persistent copy: “Bağlantı, nedensellik anlamına gelmez.”

### 5.6 Insights

Purpose: turn verified analyses into decision-ready but inspectable findings.

Each insight is a structured **evidence panel**, not a decorative card:

1. Finding title written as a cautious factual statement.
2. One-sentence business interpretation.
3. Key metric or compact chart.
4. Confidence score and class.
5. Scope: record count, period, coverage, datasets, and versions.
6. Exceptions and alternative explanations.
7. Limitations and recommended additional data.
8. Primary secondary action: **Show your work**.
9. Feedback: useful / misleading, with optional reason.

Low confidence must not be visually shamed. “Insufficient data” is a distinct hard-stop state with guidance, not a zero score.

### 5.7 Show Your Work

Purpose: prove how an insight was produced.

Open in a wide drawer or dedicated page, depending on trace depth:

- Evidence summary.
- Deterministic calculation method.
- Input dataset versions.
- Filters and joins.
- Record/sample coverage.
- Run ID, step ID, tool and version, timestamp.
- Supporting slices and downloadable trace where allowed.
- Limitations and verifier checks.

Technical IDs use monospaced text and copy controls. Raw logs are secondary and collapsed by default.

### 5.8 Ask AI

Purpose: let users ask natural-language questions while preserving the verified evidence model.

Rules:

- Do not mimic a consumer chatbot as the entire page.
- Start with dataset scope and suggested evidence-based questions.
- Every answer uses the same Insight structure: answer, evidence, confidence, scope, limitations, and Show Your Work.
- Loading copy describes the actual stage: “Hipotezler test ediliyor,” “Kanıt doğrulanıyor,” etc.
- If evidence is insufficient, the interface refuses clearly and recommends the missing data.
- AI-generated prose must be marked subtly with “Generated from verified evidence,” not sparkles or neon AI badges.

### 5.9 Reports

Purpose: organize verified outputs and export them.

- List/table of reports with workspace, datasets, period, author, status, and updated time.
- Report preview preserves evidence, confidence, limitations, and sources.
- Export actions clearly distinguish PDF, Excel/CSV, and Google Drive destination.
- Export progress and failure state remain available after navigation.

---

## 6. Color System

### 6.1 Brand palette

| Token | Value | Use |
|---|---:|---|
| `brand-primary` | `#0F766E` | Primary buttons, selected controls, links, active navigation |
| `brand-primary-hover` | `#115E59` | Hover/pressed emphasis |
| `brand-dark` | `#17324D` | Brand mark, navigation emphasis, high-authority surfaces |
| `brand-accent` | `#D6A85F` | Rare evidence/provenance highlight |
| `brand-accent-soft` | `#FFF7E8` | Evidence callout background |

### 6.2 Neutral palette

| Token | Value | Use |
|---|---:|---|
| `background-page` | `#F6F8F7` | Application background |
| `surface-primary` | `#FFFFFF` | Main working surfaces |
| `surface-secondary` | `#EEF4F2` | Selected rows, secondary groups |
| `surface-raised` | `#FFFFFF` | Drawer/modal surfaces |
| `text-primary` | `#172B2D` | Main text |
| `text-secondary` | `#5B6B6D` | Supporting text |
| `text-inverse` | `#FFFFFF` | Text on dark/primary surfaces |
| `border-subtle` | `#DCE5E2` | Dividers and non-essential boundaries |
| `border-strong` | `#9AAEAA` | Inputs and meaningful boundaries when required |

### 6.3 Semantic states

| State | Foreground | Soft background | Required companion |
|---|---:|---:|---|
| Success | `#166534` | `#F0FDF4` | Check icon + label |
| Warning | `#B45309` | `#FFFBEB` | Warning icon + label |
| Error | `#B91C1C` | `#FEF2F2` | Error icon + action |
| Information | `#1D4ED8` | `#EFF6FF` | Info icon + label |
| Neutral/paused | `#52606D` | `#F1F5F9` | Pause/neutral icon + label |

### 6.4 Confidence presentation

Confidence is quantitative evidence, not a marketing score. Do not map all levels directly to red–amber–green because “Low” may reflect limited data rather than failure.

| Class | Score | Color role | Visual treatment |
|---|---:|---|---|
| Low | `<50` | Muted amber | Label + score + explanation |
| Medium | `50–69` | Blue | Label + score |
| Strong | `70–84` | Teal | Label + score |
| Very Strong | `85–100` | Deep teal | Label + score |
| Insufficient data | None | Neutral gray | Stop icon + guidance; no score |

The score should appear as text and optionally a segmented horizontal meter. Do not use a speedometer/gauge.

### 6.5 Color usage rules

- Approximate interface balance: 80% neutral, 15% brand, 5% semantic/accent.
- Gold is never used for primary buttons, long text, warnings, or success.
- Red is reserved for errors, destructive actions, and failed checks.
- Green/teal must not imply verification unless the verifier actually passed.
- Gradients are prohibited in application chrome. They may be used only as a meaningful continuous data scale in a chart.
- All values are implemented as semantic design tokens; no component-level hardcoded colors.
- Normal text must meet WCAG AA 4.5:1; large text and meaningful non-text UI must meet at least 3:1.
- `#0F766E` with white is approximately 5.47:1; `#172B2D` with white is approximately 14.79:1; `#5B6B6D` with white is approximately 5.57:1.

---

## 7. Data Visualization

Charts answer a specific question; they do not decorate empty dashboard space.

### 7.1 Chart palette

Use a stable categorical palette on white:

1. Teal `#0F766E`
2. Blue `#2563EB`
3. Violet `#7C3AED`
4. Orange `#C2410C`
5. Mustard `#A16207`
6. Magenta `#BE185D`

Status colors must not be reused as arbitrary series colors when doing so would create semantic confusion.

### 7.2 Chart selection

- Trend over time: line chart.
- Category comparison: horizontal or vertical bar chart, starting at zero.
- Composition with a small number of categories: stacked bar; avoid pie/donut by default.
- Correlation: scatter plot with sample size and method.
- Distribution/outliers: histogram or box plot with plain-language help.
- Join/coverage quality: aligned bars or matrix, not decorative node webs.
- Exact, dense comparison: table first; chart only if a visual pattern materially helps.

### 7.3 Chart rules

- Titles state the question or finding, not merely the metric name.
- Axes, units, period, sample, filters, and data source are visible.
- Bar and area comparisons start at zero unless a justified analytical exception is disclosed.
- Use direct labels when practical; otherwise provide a clear legend.
- Tooltips show exact values but cannot contain the only available information.
- Provide a table alternative for important charts.
- Missing data, excluded records, and breaks in time series are visually explicit.
- Avoid 3D effects, gauges, decorative maps, oversized KPI numbers, and animated chart entrances.

---

## 8. Typography

### 8.1 Font families

- **Interface and body:** `Source Sans 3`, fallback `Segoe UI`, `Arial`, sans-serif.
- **Display/page headings:** `Manrope`, fallback `Source Sans 3`, sans-serif.
- **Data IDs/code:** `IBM Plex Mono`, fallback `ui-monospace`, monospace.

This pairing avoids the default Inter/SaaS look while retaining Turkish character support and dense-interface readability.

### 8.2 Type scale

| Role | Size / line height | Weight |
|---|---|---:|
| Page title | 28 / 36 px | 650 |
| Section title | 20 / 28 px | 650 |
| Panel title | 16 / 24 px | 600 |
| Body | 15 / 22 px | 400 |
| Compact table/body | 14 / 20 px | 400 |
| Supporting/meta | 13 / 18 px | 400–500 |
| Label/button | 14 / 20 px | 600 |
| Data ID/code | 12–13 / 18 px | 400–500 |

Rules:

- Sentence case for headings, buttons, tabs, and labels.
- Tabular numerals for tables, metrics, percentages, and dates.
- Never use font size below 12 px.
- Avoid long all-caps labels; abbreviations may remain uppercase.
- Numbers use locale-aware formatting and state their units.

---

## 9. Spacing, Grid, and Shape

### 9.1 Spacing scale

Use a 4 px base with an 8 px primary rhythm:

`4, 8, 12, 16, 24, 32, 40, 48, 64`

- Page padding: 24 px desktop, 20 px tablet, 16 px mobile.
- Section gap: 24–32 px.
- Control gap: 8–12 px.
- Table cell padding: 12 px default, 8 px compact.

### 9.2 Grid

- 12-column responsive grid for overview and form pages.
- Data tables and review split views may use full-width layouts outside the centered content constraint.
- Minimum readable content column for prose: 560 px; maximum 760 px.

### 9.3 Radius and elevation

- Inputs and buttons: 6 px.
- Panels and dropdowns: 8 px.
- Modal/drawer: 10 px maximum.
- Pills only for tags, statuses, and compact filters—not for every button.
- Default panels use `1px` borders or tonal separation.
- Shadows are limited to overlays, menus, drawers, and drag states.
- No glow, glassmorphism, frosted panels, or floating card stacks.

---

## 10. Component Rules

### 10.1 Buttons

- One primary action per page or decision region.
- Primary: filled teal.
- Secondary: neutral outline or subtle surface.
- Tertiary: text/icon button.
- Destructive: red, only after intent is clear.
- Loading buttons preserve width and show both progress and label.
- Icon-only buttons require a tooltip and accessible name.

### 10.2 Tables

- Prefer tables over cards for repeatable records.
- Sticky headers, clear sorting state, resizable/visible columns where useful.
- Pagination or virtualization for large datasets.
- Selection is separate from row navigation.
- Bulk actions appear only after selection and state their scope.
- Never hide row counts or active filters.
- Horizontal scrolling is allowed on narrow screens; key identifiers remain pinned when feasible.

### 10.3 Tabs

- Tabs group peer views within the same dataset or object.
- Current tab is shown with text weight and an indicator, not color alone.
- Tab state is represented in the URL where feasible so views are shareable/restorable.
- Avoid nested tab levels; use a drawer, filter, or local segmented control instead.

### 10.4 Status and badges

- Use compact status labels with icon + text.
- Badge counts are reserved for actionable pending items.
- Avoid rainbow badge systems and decorative “AI-powered” labels.

### 10.5 Drawers and modals

- Use drawers for inspectable detail that benefits from retained page context.
- Use a dedicated page for deep lineage or multi-step editing.
- Use modals only for short, blocking decisions and destructive confirmation.
- Never put a long data table or full workflow inside a modal.

### 10.6 Empty states

Every empty state contains:

1. What this area is for.
2. Why it is empty.
3. One appropriate next action.

Avoid mascots, decorative AI illustrations, and generic “Nothing here yet” copy in operational views.

---

## 11. Workflow and System States

| Backend state | User-facing label | Required UI behavior |
|---|---|---|
| `QUEUED` | Sırada | Position/current stage if known; safe cancel |
| `RUNNING` | İşleniyor | Current stage, completed operations, background continuation message |
| `WAITING_FOR_REVIEW` | Onay bekliyor | Pending count and direct Review Queue action |
| `PAUSED` | Duraklatıldı | Reason, preserved checkpoint, resume action when allowed |
| `FAILED` | Tamamlanamadı | Safe reason, preserved work, retry/fix action |
| `CANCELLED` | İptal edildi | What was preserved and restart option |
| `COMPLETED` | Tamamlandı | Timestamp, outputs, next recommended action |

### 11.1 Loading

- Use skeletons only when the expected structure is known.
- Use progress stages for workflows; avoid fake percentages.
- Long tasks show elapsed time and continue in background.
- Optimistic updates are not used for review decisions that change dataset lineage.

### 11.2 Errors

Error messages follow this structure:

1. Plain-language title.
2. What happened.
3. What was not changed or what remains safe.
4. What the user can do next.
5. Optional technical code in secondary text.

Fail-closed states such as uncertain PII or unsupported files must look deliberate and safe, not like application crashes.

### 11.3 Success

Success feedback confirms the artifact or state created, for example: “Temizlenmiş veri seti v3 oluşturuldu.” Avoid generic confetti and “Great job!” messages in routine enterprise work.

---

## 12. Content and Terminology

### 12.1 Voice

- Clear, calm, specific, and non-promotional.
- Explain consequences before asking for irreversible decisions.
- Prefer plain Turkish; introduce technical terms only when they support trust.
- Avoid anthropomorphic claims such as “I understood everything.”
- Avoid certainty inflation: use “ilişkili görünüyor,” not “neden oldu,” without causal evidence.

### 12.2 Naming

- Product navigation may use Turkish labels in the localized interface, while internal routes/components remain English.
- The same object uses the same name across screens: workspace, dataset, dataset version, review item, analysis run, insight, evidence.
- Confidence labels always appear with numeric ranges in help text.
- “Show Your Work” should be localized consistently as **Kanıtı ve hesabı göster** or **Nasıl hesaplandı?**; choose one during product copy review and use it everywhere.

### 12.3 AI presence

AI is disclosed where it materially affects interpretation or user control:

- Generated explanations identify that they are based on verified evidence.
- Automated transformations state confidence and reason.
- Deterministic calculations are described as calculations, not “AI opinions.”
- Do not use sparkle icons, magic language, animated orbs, or model-centric branding.

---

## 13. Responsive Behavior

### 13.1 Breakpoints

- Mobile: `<768 px`
- Tablet: `768–1199 px`
- Desktop: `≥1200 px`

### 13.2 Adaptation rules

- Desktop is the primary working environment for MVP due to data density.
- Tablet supports all decision and review actions.
- Mobile supports monitoring, viewing insights, simple approvals, and report access; complex table editing may use a focused full-screen view.
- Review Queue split view becomes sequential: proposal → comparison → sticky actions.
- Side navigation becomes an overlay drawer.
- Wide tables preserve horizontal scroll and pinned key columns rather than collapsing every row into cards.
- No critical action or evidence is hover-only.

---

## 14. Accessibility Requirements

Target **WCAG 2.2 AA**.

- Normal text contrast: at least 4.5:1.
- Large text and meaningful UI graphics/components: at least 3:1.
- Minimum pointer target: 24 × 24 CSS px; target 40 × 40 px for primary controls.
- Visible keyboard focus using a 2 px blue/teal ring with sufficient contrast and offset.
- Full keyboard support for navigation, tabs, tables, dialogs, drawers, and Review Queue actions.
- Focus returns to the triggering control after modal/drawer closure.
- Headings, landmarks, labels, table headers, and error associations are semantic.
- Live workflow changes use restrained `aria-live` announcements; frequent progress ticks are not announced.
- Charts include text summaries and accessible data tables.
- Color is never the only indicator of status, confidence, selection, or error.
- Interface remains functional at 200% text zoom and browser reflow.
- Motion respects `prefers-reduced-motion`.

---

## 15. Motion

Motion explains state change, not brand personality.

- Micro-interactions: 120–180 ms.
- Drawers/overlays: 180–240 ms.
- Use standard ease-out/ease-in-out; no bounce or elastic easing.
- Animate opacity and transform where possible; avoid layout-heavy animation.
- Charts do not animate from zero on every load.
- Background jobs do not use continuous decorative motion; a compact progress indicator is enough.

---

## 16. Anti-Patterns: What Truven Must Not Look Like

- Purple-to-blue gradient backgrounds.
- Neon, glow, glassmorphism, or floating translucent panels.
- A giant chat box as the product's primary identity.
- A sparkle icon beside every AI-generated element.
- Nested cards or every section inside a rounded rectangle.
- Repetitive four-card KPI grids without a decision purpose.
- Oversized hero text inside the authenticated product.
- Excessive pill buttons, colored badges, and icon tiles.
- Decorative charts with no labels, scope, sample, or source.
- Speedometer confidence gauges.
- Fake real-time percentages or unsupported time estimates.
- Hidden errors behind toasts only.
- Approve-all flows that conceal affected records.
- Dark patterns that make rejection/cancel harder than approval.
- Lorem ipsum, generic sample names, or fabricated business metrics in production UI.

---

## 17. Design Tokens and Implementation Contract

Tokens must be defined centrally and consumed by every component:

```text
color.background.*
color.surface.*
color.text.*
color.border.*
color.action.*
color.status.*
color.data.*
space.*
radius.*
shadow.*
type.family.*
type.size.*
type.weight.*
motion.duration.*
motion.easing.*
zIndex.*
```

Rules:

- Components consume semantic tokens, not raw hex values.
- Interaction states include default, hover, active, focus, disabled, loading, error, and selected.
- Shared components are documented in a component catalog/Storybook equivalent.
- A new one-off visual pattern requires justification before implementation.
- Design references guide hierarchy and density but are never copied pixel-for-pixel.

---

## 18. Design QA Checklist

Every screen must pass these checks before completion:

### Product clarity

- Is the user's current workspace, dataset, version, and job state clear?
- Is there one obvious primary action?
- Does automation explain what it changed and why?
- Can the user reach evidence and lineage from every insight?

### Visual quality

- Does the screen avoid generic AI/SaaS patterns listed above?
- Are tables used for repeated data instead of card grids?
- Is hierarchy created through layout and typography before color?
- Are spacing, radius, typography, and tokens consistent?

### State coverage

- Default, empty, loading, partial, success, warning, error, offline/reconnect, and permission-denied states exist where applicable.
- Long-running jobs survive navigation and explain background continuation.
- Error states identify what remains safe and what to do next.

### Data integrity

- Counts, units, date ranges, versions, filters, and data sources are visible.
- Charts have labels, legends/direct labels, and accessible alternatives.
- Confidence never appears without class, explanation, and scope.
- “Insufficient data” is not rendered as a normal low score.

### Accessibility

- WCAG 2.2 AA contrast checks pass.
- Keyboard navigation and focus order pass.
- 200% zoom/reflow and reduced motion pass.
- Status is not communicated by color alone.

### Responsive behavior

- Desktop, tablet, and mobile views are verified with real-length Turkish content.
- Wide tables remain usable without turning every row into a card.
- Sticky actions do not obscure content or keyboard focus.

---

## 19. PRD Traceability

| Design area | PRD requirements |
|---|---|
| Import and validation states | FR-1–FR-5e |
| Data Hub and versions | FR-13–FR-16 |
| Persistent job status | FR-19a–FR-19d |
| Connections experience | FR-20–FR-23 |
| Evidence-led insights | FR-24–FR-35b |
| Confidence presentation | FR-36–FR-38 |
| Navigation and Review Queue | FR-39, FR-40, FR-41, FR-41a, FR-41b, FR-41c |
| PII and fail-closed UX | FR-42–FR-45b |
| Trace and Show Your Work | MVP acceptance criteria; lineage contract 16.3 |

---

## 20. Definition of Done for Design

A frontend feature is not design-complete until:

1. It uses this document's navigation, tokens, typography, spacing, and component rules.
2. Its default, loading, empty, partial, failure, and success states are specified and implemented.
3. Desktop, tablet, and mobile behavior is verified.
4. Keyboard, focus, contrast, zoom, and screen-reader semantics meet WCAG 2.2 AA expectations.
5. Realistic Turkish content, long filenames, long column names, large counts, and technical IDs have been tested.
6. Evidence, confidence, limitations, dataset version, and lineage remain accessible wherever the feature presents an analytical claim.
7. The design QA checklist passes without introducing a listed anti-pattern.

---

## 21. Research Basis

This specification applies the following external guidance:

- [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/) — contrast, reflow, keyboard focus, target size, and non-color communication requirements.
- [IBM Carbon — Data table](https://carbondesignsystem.com/components/data-table/usage/) — dense data display, table controls, and pagination patterns.
- [IBM Carbon — Data visualization color palettes](https://carbondesignsystem.com/data-visualization/color-palettes/) — accessible categorical, sequential, and alert palettes.
- [IBM Carbon — Axes and labels](https://v10.carbondesignsystem.com/data-visualization/axes-and-labels/) — explicit labels and non-truncated comparison axes.
- [IBM Carbon — Chart anatomy](https://v10.carbondesignsystem.com/data-visualization/chart-anatomy/) — descriptive titles, direct labels, and legends.

These sources inform general interaction and accessibility principles. Truven's brand palette, workflow, evidence hierarchy, and screen structure are product-specific decisions derived from the PRD.
