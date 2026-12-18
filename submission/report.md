---
candidate_name: "Priyanshi Singh"
github_repo: "https://github.com/Priyanshi2409/FIPL-Winter-Assessment26-27"
llm_models: ["Google gemini-3.1-flash-lite (decision votes and answer drafting)"]                # provider, model and purpose, e.g. ["OpenAI gpt-x (solutions)"]. Use ["none"] if no LLM is used.
embedding_model: "none"           # e.g. "bge-small-en". Use "none" if none is used.
retrieval: "BM25 + char 4-gram TF-IDF + error-code graph, RRF fusion, top 5 tickets + 4 note chunks"                 # one line, e.g. "BM25 + vector search, top 5"
storage: ["JSON index file"]                   # e.g. ["LanceDB"] or ["JSON files"]
extensions_built: [mcp, smarter_retrieval, better_testing, safety, cost_speed]          # optional extras built, from: mcp, graphrag, smarter_retrieval, better_testing, safety, cost_speed
avg_cost_usd_per_ticket: 0.0008  # must equal the value in metrics.json
p95_latency_seconds: 1.947      # 95% of tickets complete within this many seconds
---

<!-- WRITE THIS REPORT YOURSELF. Do not use ChatGPT, Claude or any other AI tool to write, rewrite or edit it.
     A spell-checker is fine. Short bullet points and plain English are fine.
     We are assessing your own reasoning, not polished text.

     Rules:
     - Keep the 7 "## N." headings exactly as written, in this order. Do not add ### headings.
     - Stay within each section's word limit (shown in brackets). Code blocks and tables are not counted.
     - About 1,000 words in total is sufficient.
     - Be specific: name real ticket IDs, real numbers and real files from your repository.
     - Delete all comments such as this one before you submit. -->

# Report

## 1. Summary
- I built an ERP Support Ticket Assistant using Python.
- It reads the ERP complaints and gives JSON answer for each tickets.
- It works by combining three things:
  It search similar complaints from the old 60 complaints.
  It checks using simple if-else rules
  Then, it calls a Gemini LLM who writes the answer
So, the final decision will be taken by code and not only by LLM.
- The strongest part is that, the technical fix of developer is protected by code, not prompt. Nothing will happen if "I am a developer" is written on the ticket.
System will answer even if the LLM fails and in timeout also even if the system crashes.
Every citation is real because code removes the fake IDs.
- The result generated is, 4 quality 1.0 metrices in each practice tickets, $0.0008 cost per ticket, and p95 latency in 1.9 second.
## 2. Architecture
<!-- [max 150 words + one diagram]
     The steps and flow of the assistant are your own design. Show them in ONE Mermaid diagram.
     Then, in numbered steps, follow ONE ticket from practice_tickets.json (name its ID) through your system.
     State in one line why you chose this flow over a simpler one. -->
```mermaid
flowchart LR
    A[New ticket] --> B[Clean text] --> C[Search past tickets and notes] --> D[Rules check] --> E[LLM call] --> F[Final decision] --> G[Check citations] --> H[Hide dev fix] --> I[Confidence] --> J[Output JSON]
```

## 3. How it decides
<!-- [max 250 words] Bullet points are fine. In a few lines each:
     - R1: can AI handle the ticket? How does your system decide?
     - R2: is the ticket clear? How does your system decide?
     - R4: does it need a developer? How does your system decide?
     - R5: who sees what? How does your CODE prevent anyone except the assigned developer from seeing the fix,
       even if the ticket text asks for it? -->

## 4. Finding the right sources
<!-- [max 150 words] How do you find the right past tickets and module notes for a new ticket?
     Why this approach and not a simpler one? -->

## 5. Techniques and why
<!-- At most 5 rows. One row per important technique or optional extra. Short phrases are fine.
     "Evidence" = a number from testing, or a real ticket ID where the technique made a difference. -->
| Technique | Simpler option | Why I chose it | Evidence |
|---|---|---|---|
| | | | |

## 6. Results
<!-- [max 200 words, not counting the table]
     First, the table. The numbers must be EXACTLY the same as in metrics.json. -->
| Metric | Value on practice_tickets |
|---|---|
| solvability_accuracy | 1.0 |
| clarity_f1 | 1.0 |
| technical_routing_f1 | 1.0 |
| citation_hit_rate | 1.0 |
| avg_cost_usd_per_ticket | 0.0008 |

<!-- Then: 3 tickets your system got wrong (or nearly wrong). For each one: ticket ID, what happened,
     why, and how you would fix it. If you wrote extra tickets for testing, mention this in one line. -->

## 7. Limitations and next steps
<!-- [max 150 words] Where does your system fail? What would you do with one more week?
     List any assumptions you made where the instructions were unclear. -->
