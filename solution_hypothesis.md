# Solution Hypothesis

A **graph of markdown pages** — one page per entity, inline links as edges. An LLM agent navigates it like Wikipedia: search → read → follow links → stop.

Two pipelines:

1. **Hydration** (offline): raw data → entity pages with inline links
2. **Query** (online): question → entity detection → page lookup → link traversal → answer

---

## 1. Naive Entity Definitions

Bare identity layer. No opinions about what metadata matters yet.


| Entity       | Fields                       | Notes                                         |
| ------------ | ---------------------------- | --------------------------------------------- |
| Person       | `name`, `id`, `is_external`  | Distinguishes employees from outside contacts |
| Organization | `name`, `id`, `relationship` | client / vendor / customer                    |
| Product      | `name`, `id`                 |                                               |
| Ticket       | `id`                         |                                               |
| Repository   | `name`, `id`                 |                                               |
| Knowledge    | `id`                         |                                               |


### ❓ Why Communications aren't entities

Data sources have different fidelity levels:


| Fidelity   | Sources                               | Character                                |
| ---------- | ------------------------------------- | ---------------------------------------- |
| **High**   | employees, clients, vendors, products | Curated, authoritative. Source of truth. |
| **Medium** | tickets, GitHub, overflow, posts      | Semi-structured, self-contained.         |
| **Low**    | emails, conversations, support chats  | Loose, contextual, incomplete.           |


High-fidelity sources become **anchor pages**. Low-fidelity sources are **consumed during ingestion** to enrich anchor pages but don't get their own pages.

In real organizations, structured sources (CRM, HR, Notion) are always incomplete. The gaps get filled informally — a client status change mentioned in Slack, a project delay in an email, a decision over lunch that only surfaces in a chat message. The ingestion pipeline absorbs that signal into the authoritative pages.

---

## 2. Questions

### Full question set

**Graph** — start from a known entity, follow links

- Q1: "What is the latest status on Aguirre LLC?"
- Q2: "Who manages the Aguirre LLC relationship and who do they report to?"
- Q3: "What has Ravi Anand been working on?"
- Q4: "What is the current status of Project Alpha?"
- Q5: "What are the revenue goals for next quarter?" (HITL)
- Q6: "What happened with the vendor delays last quarter?"
- Q7: "Tell me about the M&A impact on engineering timelines" (Mergers & Acquisitions)

**DB** — aggregation, counting, filtering across many entities

- "Most selling products?", "Clients by industry?", "Employees in Engineering?", "Products with most support tickets?", "Most urgent IT issues?", "Accepted vs ongoing POCs?", "Average deal size by industry?", "Most reportees?"

**Hybrid** — structured filtering + free-text reasoning

- "Clients at risk?", "Common support complaints?", "Best person to ask about Kubernetes?", "Anyone overloaded?", "Common engineering email topics?", "Underperforming vendors?", "What should I know before meeting client X?"

> ❗️ DB and Hybrid analysis will follow once graph questions are solid. This require manipulation beyond what would be naively looked upon as a context layer responsibility, like agreggation / complex filtering and counting.

### Graph question analysis


| Q                            | Traversal                                 | What the page body must contain                                                                                             |
| ---------------------------- | ----------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Q1: Aguirre LLC status       | Org page → done (1 read)                  | POC status, product, engagement context, who manages it                                                                     |
| Q2: Who manages + reports to | Org → Person → Person (2 hops)            | Org body mentions rep as `[[wiki-link]]`. Person body states manager as `[[wiki-link]]`.                                    |
| Q3: Ravi Anand's work        | Person → follow activity links (1-2 hops) | Person body has curated activity — email topics, conversations, tickets, repos, posts — with `[[wiki-links]]` to drill into |
| Q4: Project Alpha status     | Entity lookup → read body (1 read)        | Project status, timeline, key people. **But does this page exist? Ingestion must create it from communications.** |
| Q5: Revenue goals (HITL)     | Entity lookup fails → recognize gap → suggest people | Needs `reportee_count` in frontmatter to rank who to ask                                                       |
| Q6: Vendor delays            | Entity lookup ("vendor delays") fails → fallback | Not a named entity. Needs a search/fallback mechanism.                                                          |
| Q7: M&A engineering impact   | Same as Q6                                | Same pattern — topic, not entity.                                                                                           |

All graph questions follow the **same retrieval pattern**: detect entity from query → look up page → read → follow links. The difference is whether the page exists. Q4 looks like an entity lookup ("Project Alpha" could be a Product, a Project, anything) — the query engine doesn't know it's only in emails. If ingestion created a page for it, Q4 is solved the same way as Q1.

This surfaces the real ingestion question: **when should the pipeline promote a recurring communication topic into an entity page?** "Project Alpha" appears across 55 emails, 30 threads, 44 people — that's a strong signal. A one-off mention isn't.

Q5-Q7 are different — they're not entity lookups that fail, they're genuinely not about a named entity ("revenue goals", "vendor delays", "M&A impact"). These need a fallback mechanism (topic search, or HITL).


---

## 3. Page Format

Each entity is a `.md` file. **Frontmatter** = structural fields for filtering/traversal without reading the body. **Body** = prose knowledge, like a Wikipedia article.

Graph edges use `[[Type/id|Display Name]]` wiki-links — traversable by the query engine. Regular markdown links are just context.

```markdown
---
name: Aryan Mishra
type: Person
department: Business Development
is_external: false
reports_to: "[[Person/emp_0592]]"
---

Associate in Business Development at Inazuma.co. Reports to [[Person/emp_0592|Don Anderson]].

Manages 9 client relationships including [[Organization/aguirre-llc|Aguirre LLC]]
(Personalization Engine POC, accepted) and [[Organization/henderson-brown|Henderson, Brown and James]].

Discussed strategic planning with [[Person/emp_0609|Arvind]] (2022-12-17) and
resource allocation with [[Person/emp_0356|Aditya]] (2022-08-01).
```

```markdown
---
name: Aguirre LLC
type: Organization
relationship: client
---

Education non-profit, client since 2022-10-27. Running a Personalization Engine POC (accepted).
Helping them build a direct-to-consumer channel.

Managed by [[Person/emp_0047|Aryan Mishra]] (Business Development).
External contact: Ashley Vega (jimenezcarrie@mora.net).
```

---

## 4. Educated Entity Definitions

Only frontmatter fields. Body content is prose — whatever ingestion writes. Fields like `role`, `level`, `salary`, `poc_status`, `product`, `rep` live in the body where relevant, not in frontmatter — they're either not generalizable or not needed for filtering/traversal.


| Entity           | Frontmatter                                                     | Why                                                                                             |
| ---------------- | --------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| **Person**       | `name`, `id`, `type`, `department`, `is_external`, `reports_to` | `department`: filter/label. `reports_to`: traversal (Q2). `is_external`: employees vs contacts. |
| **Organization** | `name`, `id`, `type`, `relationship`                            | `relationship`: client/vendor/customer — scopes queries.                                        |
| **Product**      | `name`, `id`, `type`                                            | No graph question needs more yet.                                                               |
| **Ticket**       | `id`, `type`                                                    | Body links to assigned person via `[[wiki-link]]`.                                              |
| **Repository**   | `name`, `id`, `type`                                            | Body links to owner via `[[wiki-link]]`.                                                        |
| **Knowledge**    | `id`, `type`, `title`                                           | Body links to author via `[[wiki-link]]`.                                                       |


---

## 5. Ingestion Walkthrough

Two phases. Slow, expensive ingestion is the price we pay for fast, cheap queries.

### Phase 1: Batch (all non-sequential sources)

One record → one page. All at once, no ordering needed.

| Source | → Entity | Notes |
| ------ | -------- | ----- |
| employees.json | Person | Body = Wikipedia-style article about the employee |
| clients.json | Organization | `relationship: client` |
| vendors.json | Organization | `relationship: vendor` |
| customers.json | Organization | `relationship: customer` |
| products.json | Product | |
| it_tickets.json | Ticket | Body links to assigned/raising Person via `[[wiki-links]]` |
| GitHub.json | Repository | Body links to owner Person |
| overflow.json | Knowledge | Body links to author Person |
| posts.json | Knowledge | Body links to author Person |

After this phase, all anchor pages exist with structured data in their bodies. Person pages have their "early days" (join date, department, role) but no communication-derived content yet.

### Phase 2: Sequential (communications)

Emails, conversations, and support chats — processed chronologically. Each communication is read by the LLM, which decides:
1. Which entity pages does this touch?
2. Is it notable enough to update the body?
3. Does it **extend** (new info) or **invalidate** (contradicts existing state) the body?

The LLM reads the current page body + the new communication, and rewrites the relevant sections if warranted. Most communications won't be notable enough to change the article.

### Example: Project Alpha sequence

| Time | Event | Effect |
| ---- | ----- | ------ |
| 2012 | Vikrant discusses resource allocation | Update Person/emp_0688 body. Pipeline notices "Project Alpha" — not enough signal yet for its own page. |
| 2012-2021 | 50+ more emails mention Project Alpha | Pipeline promotes "Project Alpha" to its own entity page (recurring topic, 30 threads, 44 people). |
| 2021 | CEO says "postponed 6 weeks" | Update Project Alpha page body (status change). Update Person/emp_1235 body. |
| 2022 | Sanjay arranges budget meeting | Update Project Alpha page body (cumulative — project still active). |

Cost: ~1 LLM call per communication (read page + communication → decide + rewrite if needed).

---

## 6. Query Walkthrough


| Q                            | Steps                                                                                      | Reads      |
| ---------------------------- | ------------------------------------------------------------------------------------------ | ---------- |
| Q1: Aguirre LLC status       | detect `Organization:"Aguirre LLC"` → read body → done                                     | 1          |
| Q2: Who manages + reports to | Org page → follow `[[Person]]` link → follow `reports_to`                                  | 3          |
| Q3: Ravi's work              | detect `Person:"Ravi Anand"` → read body → optionally follow `[[Ticket]]`/`[[Repo]]` links | 1+         |
| Q4: Project Alpha            | detect entity "Project Alpha" → read body → done                                           | 1          |
| Q5: Revenue goals            | entity lookup fails → search bodies for "revenue" → recognize gap → suggest people          | search + N |
| Q6-Q7                        | entity lookup fails → topic search → follow links                                          | search + N |


---

## Open Questions

1. **Topic promotion.** When should ingestion promote a recurring communication topic into an entity page? Threshold on mention count, thread count, unique participants?
2. **Fallback mechanism.** Q5-Q7 aren't named entities. When entity lookup fails, what's the search fallback? Keyword index over bodies, or something else?
3. **Body size.** How long does a Person page get with 20+ conversations, 8 threads, 3 repos, 6 posts?
4. **Entity resolution.** Emails use names, not IDs. Ingestion needs fuzzy name→ID matching.
5. **Invalidation scope.** When does a new communication rewrite vs append within a body?

