# Solution Hypothesis

## Core Idea

Build a **graph of markdown pages** — one page per entity, with inline links as edges. An LLM agent navigates this graph the way a human navigates Wikipedia: search for an entry point, read the page, follow links to go deeper, stop when it has enough context.

Two pipelines:
1. **Hydration** (offline): raw data -> entity extraction -> create/update markdown pages with inline links
2. **Query** (online): question -> keyword search for entry page -> read -> follow links -> synthesize answer

## Iteration One: Simple Graph

### How It Works

Each entity is a markdown file. Frontmatter has structured fields for search/filtering. Body has natural language content with inline links to other pages.

```markdown
---
title: Aguirre LLC
type: Organization
industry: Healthcare
status: accepted
last_updated: 2025-01-15
---

Client since 2025-05-16. We're helping them build a direct-to-consumer channel.

Currently running a Personalization Engine POC (accepted).

Managed by [Aryan Mishra](/Person/emp_0047.md) (Business Development).
External contact: Ashley Vega (fjohnson@hall.com).
```

```markdown
---
title: Aryan Mishra
type: Person
department: Business Development
role: Associate
level: EN6
status: active
---

Reports to [Don Anderson](/Person/emp_0592.md).

Manages clients: [Aguirre LLC](/Organization/aguirre-llc.md),
[Henderson, Brown and James](/Organization/henderson-brown-james.md), ...

Recent activity:
- 2022-12-17: conversation with [Arvind](/Person/emp_0609.md) re: strategic planning
- 2022-08-01: conversation with [Aditya](/Person/emp_0356.md) re: resource allocation
```

### Query-Time Retrieval

The agent works like a human on Wikipedia:

1. **Search** — keyword match against page titles and frontmatter to find the entry page
2. **Read** — scan the page content
3. **Follow links** — if the answer isn't fully here, pick a link and read that page
4. **Repeat or stop** — when enough context is gathered (bounded at ~3 hops)

### Entity Types

Seven types. Frontmatter fields are the **base schema** — fields any B2B org will have.

**Person**: `title`, `type`, `department`, `role`, `level`, `status`
**Organization**: `title`, `type`, `industry`, `status`, `last_updated`
**Product**: `title`, `type`, `category`, `price`, `rating`
**Communication**: `title`, `type`, `date`, `subject`, `thread_id`
**Ticket**: `title`, `type`, `priority`, `status`, `created_date`
**Repository**: `title`, `type`, `language`, `license`, `created_date`
**Knowledge**: `title`, `type`, `date`, `tags`

The body of each page contains the detail and — crucially — the **inline links** that form the graph edges. The LLM reads these links in context and decides whether to follow them, just like clicking a Wikipedia link.

### Hydration

For each raw data source:
1. **Schema detection** — LLM maps source fields to our entity types (e.g. `emp_id` -> Person, `business_name` -> Organization). This is what makes it format-agnostic.
2. **Entity extraction** — create a page per entity with frontmatter + body content + inline links to related entities.
3. **Activity feed** — append recent events to entity pages (capped at last ~20). For Communications, write a one-line topic summary instead of the full transcript.

On incremental updates (new email, new ticket):
1. Identify which entity pages are affected
2. Append to their activity feeds
3. Update any changed frontmatter fields

Cost: one LLM call per new Communication (to generate topic summary). Other updates are deterministic field writes.

### What This Answers

**Graph traversal questions (7/7):**
- "What is the latest status on Aguirre LLC?" — search -> read Organization page. Done.
- "Who manages the relationship and who do they report to?" — Organization -> follow Person link -> follow reports_to link. 3 reads.
- "What has Ravi Anand been working on?" — Person page activity feed + follow Communication/Ticket/Repo links.
- "What is the current status of Project Alpha?" — search Communications for "Project Alpha", read most recent first. Temporal awareness from dates.
- "Revenue goals for next quarter?" — search finds partial signals, no definitive answer -> HITL (suggest who to ask from Person pages with high reportee counts).
- "What happened with vendor delays?" — search Communications for keywords, follow links.
- "M&A impact on engineering timelines?" — same pattern, keyword search into Communications.

**Some grey area questions (3/7):**
- "What should I know before meeting with client X?" — start at Organization page, follow links to recent Communications, rep's Person page, related Tickets.
- "Who's the best person to ask about Kubernetes?" — search Knowledge/Communication pages for "Kubernetes", follow Person links from authors.
- "What happened with vendor delays last quarter?" — search Communications with keyword + date filter in frontmatter.

### What This Cannot Answer

**Aggregation questions (0/8):** anything starting with "how many", "which are the most", "what's the average". These require scanning an entire entity class and computing statistics. The graph has no mechanism for this — you'd need to read hundreds of pages.

- "What are our most selling products?"
- "How do our clients differ by industry?"
- "How many employees are in Engineering?"
- "What are the most urgent open IT issues?"
- etc.

**Full-scan inference questions (4/7 grey area):** questions that need to read ALL entities of a type and make a judgment per entity.

- "Which clients are at risk?" — would need to read all 400 Organization pages + their linked Communications.
- "Is anyone overloaded?" — scan all Person pages + activity volumes.
- "Which vendors are underperforming?" — scan all vendor Organizations + their Communications.
- "What are the most common support complaints?" — scan all Tickets + read free text to extract themes.

**Score: 10/22 questions answerable.**

---

## Iteration Two: Computed Signals + Summary Pages

To cover the blind spots, we add two things at hydration time: **computed signals** on entity pages and **summary pages** per entity type.

### Computed Signals

Additional fields written to entity pages during hydration. Each must justify its ingestion cost.

**`topic` on Communication pages**

Already included in iteration one (one-line summary of what a conversation/email is about). This is the most important signal — it's what makes keyword search work without reading full transcripts.

- Ingestion cost: 1 LLM call per Communication at creation time. Write-once, never recomputed.
- Answers: every search-based query ("Project Alpha status", "vendor delays", "M&A impact").

**`expertise_areas` on Person pages**

A list of topics this person has demonstrated knowledge in, inferred from their repos, overflow posts, tickets worked on, and conversation topics.

- Ingestion cost: 1 LLM call per Person, reading their linked Communications/Repos/Knowledge pages. Recompute periodically (weekly or monthly), not on every new event.
- Answers: "Who should I ask about Kubernetes?", "Who knows about VPN issues?"
- Maintenance: append-only in practice. New expertise rarely invalidates old expertise.

**`health_signal` on Organization pages (clients only)**

One-line assessment: engagement recency + any negative signals from recent Communications.

- Ingestion cost: 1 LLM call per Organization, reading last ~5 linked Communications. Recompute when a new Communication touches this org (bounded — only orgs with new activity get updated).
- Answers: "Which clients are at risk?", "How is the relationship with X going?"
- Maintenance: this is the expensive one. Every new email/chat involving a client triggers a recompute. But it's bounded to affected orgs only, not all 400.

**`issue_theme` on Ticket pages**

One-line categorization of the issue (e.g. "VPN connectivity", "email access", "battery complaint").

- Ingestion cost: 1 LLM call per Ticket at creation time. Write-once.
- Answers: "What are the most common support complaints?", "Most urgent IT issues by category?"

### Summary Pages

One `_summary.md` per entity type, containing pre-computed aggregations. Updated incrementally during hydration.

```markdown
---
title: Organization Summary
type: summary
last_updated: 2025-01-15
---

## By Industry
Education: 48 | Hospitality: 46 | Technology: 45 | Manufacturing: 39 | ...

## By Status
accepted: 204 | ongoing: 156 | rejected: 40

## At Risk (health_signal = negative)
- [ClientA](/Organization/client-a.md) — no contact in 4 months
- [ClientB](/Organization/client-b.md) — recent comms mention budget freeze
```

```markdown
---
title: Ticket Summary
type: summary
last_updated: 2025-01-15
---

## By Priority
high: 73 | medium: 53 | low: 37

## High Priority by Theme
VPN connectivity: 45 | email access: 27 | other: 1

## Recent (last 30 days)
- [IT_042](/Ticket/IT_042.md) — VPN issue, assigned to [Abigail](/Person/emp_0750.md)
```

- Ingestion cost: deterministic updates (increment counters, rewrite top-N lists). No LLM calls — these are computed from the signals already on individual pages.
- Answers: all 8 DB-style aggregation questions + the full-scan grey area questions.
- Maintenance: every new entity or updated signal triggers an incremental update to the relevant summary page. Cheap since it's just counting and sorting.

### What Iteration Two Adds

| Signal / Page | Ingestion Cost | Maintenance Trigger | Questions Unlocked |
|---|---|---|---|
| `topic` on Communication | 1 LLM call, write-once | never | keyword search (already in v1) |
| `expertise_areas` on Person | 1 LLM call, periodic | weekly/monthly recompute | "who knows about X?" |
| `health_signal` on Organization | 1 LLM call, on new comm | new Communication to that org | "which clients are at risk?" |
| `issue_theme` on Ticket | 1 LLM call, write-once | never | "common complaints?" |
| Summary pages | no LLM, deterministic | any entity create/update | all aggregation questions |

**Score: 22/22 questions answerable.**

### Maintenance Cost Summary

- **Per new Communication**: 1 LLM call (topic summary) + update affected Person activity feeds + update affected Organization health_signal (1 more LLM call if a client is involved) + increment Communication summary counters. Total: 1-2 LLM calls.
- **Per new Ticket**: 1 LLM call (issue_theme) + update Person activity feeds + increment Ticket summary counters. Total: 1 LLM call.
- **Per new entity (employee, client, etc.)**: 1 page creation (deterministic) + update summary counters. Total: 0 LLM calls.
- **Periodic (weekly/monthly)**: recompute `expertise_areas` on Person pages. Total: ~1 LLM call per active Person.

---

## What This Doesn't Solve (Yet)

- **Free-text entity resolution**: emails mention people by name, not ID. Hydration needs fuzzy name->ID matching.
- **Semantic search within pages**: if the answer is buried deep in a long page, keyword search on titles/frontmatter won't find it. May need embedding-based search as a fallback.
- **Scale**: 1,260 employees is small. The graph structure scales but page sizes and hydration latency need attention at 10x-100x.
- **Access control**: who can see what. Critical for real deployment.

## File Tree

```
qontext/
  Person/
    _summary.md
    emp_0047.md
    ...
  Organization/
    _summary.md
    aguirre-llc.md
    ...
  Product/
    _summary.md
    prod_001.md
    ...
  Communication/
    _summary.md
    THR_001.md
    CONV_001.md
    ...
  Ticket/
    _summary.md
    IT_042.md
    ...
  Repository/
    _summary.md
    repo-name.md
    ...
  Knowledge/
    _summary.md
    post_001.md
    ...
```
