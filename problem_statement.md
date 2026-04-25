# Problem Statement

## The Problem

Organizations generate massive amounts of unstructured, semi-structured, and siloed data across dozens of internal systems — HR platforms, email, chat tools, CRMs, ticketing systems, code repos, knowledge bases, policy docs. When someone asks a business question ("What's the status on client X?", "What has person Y been working on?", "What are the most urgent IT issues?"), answering it requires:

1. **Knowing where to look** across 10+ data sources
2. **Joining data across sources** (e.g., client record -> employee rep -> their recent emails)
3. **Respecting recency** — a conversation from today overrides one from last month
4. **Recognizing gaps** — knowing when the data doesn't contain the answer and suggesting who to ask

No single system holds the full picture. The person asking the question shouldn't need to know the org's data architecture to get an answer.

## The Data

We use **EnterpriseBench** as our test corpus — a realistic simulation of a D2C tech company (Inazuma.co) with ~1,260 employees across Engineering, Sales, HR, IT, Management, and Business Development.

| Source | Records | What it contains |
|--------|---------|-----------------|
| employees.json | 1,260 | Full HR records: role, department, level, salary, leaves, performance, org chart (reports_to / reportees) |
| emails.json | 11,928 | Internal email threads with sender/recipient, subject, body, importance, dates |
| conversations.json | 2,897 | 1:1 employee chat messages with timestamps |
| sales.json | 13,510 | Sales transactions: product, customer, price, date |
| products.json | 1,351 | Product catalog: name, category, price, rating |
| product_sentiment.json | 13,510 | Customer reviews per product |
| customers.json | 90 | Customer directory with links to invoices/POs (271 PDFs) |
| clients.json | 400 | B2B clients: industry, POC status, assigned rep, engagement details |
| vendors.json | 400 | Vendor relationships |
| customer_support_chats.json | 1,000 | Support interactions: employee, customer, product, transcript |
| it_tickets.json | 163 | IT tickets: priority, issue, resolution, assigned employee |
| GitHub.json | 750 | Code repos: files, issues, ownership |
| overflow.json | 10,823 | Internal Stack Overflow: technical Q&A posts |
| posts.json | 971 | Internal social platform posts |
| Policy_Documents/ | 25 PDFs | Company policies (ethics, HR, security, compliance) |

Total: ~750K+ lines of JSON + ~300 PDFs. Every data source links to others through employee IDs, product IDs, customer IDs, or implicit references in free text.

## Types of Questions the System Should Answer

### Direct lookup
- "What is the latest status on Aguirre LLC?"
- "What are the most urgent open IT issues?"

### Aggregation
- "What are our most selling products?"
- "How do our clients differ by industry?"
- "Give me an overview of latest support questions"

### Multi-hop resolution
- "Who manages the Aguirre LLC relationship and who do they report to?"
- "What has Ravi Anand been working on?" (requires joining across 6+ sources)

### Human-in-the-loop (unanswerable)
- "What are the revenue goals for next quarter?" — data has partial signals but no definitive answer; the system should say so and recommend who to ask by name

### Temporal / recency-aware
- "What is the *latest* status on X?" — newer data supersedes older data
- "Give me an overview of *latest* support questions" — must sort by date, not just count

## Temporal Nature of the Data

Not all data ages the same way. This is a core property of the problem, not a design choice:

**State-carrying** — the latest record overrides previous ones. Today's truth supersedes yesterday's.
- Conversations about a topic ("client is pulling out" overrides yesterday's "POC going well")
- Ticket status, priority, assignment (only the current state matters)
- Client POC status, engagement status
- Employee role, department, org chart position

Example: "What is the current status of Project Alpha?" — there are 55 emails spanning 2012-2022 that mention this project. In 2012, one email says "Project Alpha: Progressing well." In 2021, a CEO update states "Project Alpha: Now postponed by 6 weeks" due to M&A activity. In 2022, emails still discuss budget allocation for it. The correct answer is that it's postponed — not "progressing well" (outdated) and not cancelled (budget work continues). A system without temporal awareness would surface contradictory statuses from different years.

**Cumulative** — every record matters independently. New data adds to the picture, doesn't replace it.
- Sales transactions (yesterday's sale is still a sale)
- Support chats (each is a separate interaction)
- Customer reviews
- Invoices, purchase orders

Example: "What are our most selling products?" — every sale ever recorded counts. A sale from January and a sale from December are equally valid data points. The answer is an aggregation across all records, not just the most recent ones.

**Static / slow-moving** — changes are infrequent and explicit.
- Product catalog (price/description updates are rare)
- Policy documents (versioned, new replaces old)
- Employee skills, salary (updated periodically)

Example: "What is our remote work policy?" — there's a PDF in Policy_Documents/. It doesn't change daily. When it does change, the new version fully replaces the old one.

## What Makes This Hard

1. **Scale of noise**: answering a single question may require 5 records from a 13K-record file, with the other 12,995 being irrelevant
2. **Cross-source joins**: the answer to one question can span 6+ files with no shared schema
3. **No universal ID**: employees link by `emp_id`, products by `product_id`, but free-text mentions (emails, chats) use names, not IDs
4. **Temporal semantics**: the system must distinguish state-carrying data (latest wins) from cumulative data (aggregate all) — applying the wrong strategy gives wrong answers
5. **Knowing what you don't know**: some questions are genuinely unanswerable from the data — the system must recognize this rather than hallucinate
