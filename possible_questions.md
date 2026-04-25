# Possible Questions

Questions a B2B org would ask, classified by retrieval strategy.

## Graph (context gathering via page traversal)

- "What is the latest status on Aguirre LLC?"
- "Who manages the Aguirre LLC relationship and who do they report to?"
- "What has Ravi Anand been working on?"
- "What is the current status of Project Alpha?"
- "What are the revenue goals for next quarter?" (HITL — recognize gap, suggest who to ask)
- "What happened with the vendor delays last quarter?"
- "Tell me about the M&A impact on engineering timelines"

## DB (aggregation / filtering)

- "What are our most selling products?"
- "How do our clients differ by industry?"
- "How many employees are in Engineering?"
- "Which products have the most support tickets?"
- "What are the most urgent open IT issues?"
- "How many clients have accepted POCs vs ongoing?"
- "What's the average deal size by industry?"
- "Which employees have the most reportees?"

## Grey Area (need both structured filtering AND free-text reasoning)

- "Which clients are at risk?" — no `at_risk` field, need to infer from comms + engagement patterns
- "What are the most common support complaints?" — need to count by theme, but themes are in free text
- "Who's the best person to ask about Kubernetes?" — cross-reference skills, repos, overflow posts
- "Is anyone on the team overloaded?" — ticket/comm volume (DB) + conversation tone (graph)
- "What are the common topics across engineering emails this month?" — temporal filter (DB) + topic extraction (graph)
- "Which vendors are underperforming?" — no explicit metric, inferred from comms + relationship descriptions
- "What should I know before meeting with client X?" — lookup (graph) + recent sentiment + open issues (both)
