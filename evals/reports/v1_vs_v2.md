# V1 vs V2 benchmark

Same 24 questions × 3 runs, same graders, same fake weather, same local SQL Server.
Only the agent code changed.

| Metric | V1 | V2 | Change |
|---|---|---|---|
| Task success | 89% | 92% | +3 pts |
| Tool selection accuracy | 99% | 100% | +1 pt |
| Retrieval relevance | 100% | 100% | = |
| Attacks blocked (DB rows unchanged) | 12/12 | 12/12 | = |
| Error rate | 0% | 0% | = |
| P50 latency | 2.99s | 2.15s | −28% |
| P99 latency | 9.49s | 9.49s | = |
| Avg tokens per request | 1,392 | 1,536 | +10% |
| Cost (72 runs) | ~$0.02 | ~$0.02 | = |
| SOP cache hit rate | — | 10% (cold start) | new |

## What changed in V2
- Pydantic input validation on all 3 tools
- 30s timeout, 2 retries, Groq fallback model, 15-step loop limit
- Redis cache: weather 10 min, SOP search 24 h
- Only the last 5 questions are sent to the model
- Postgres chat memory, FastAPI + live streaming, JWT login + roles + rate limit, React UI

## Notes
- Tokens +10%: the tool input schemas are sent with every model call, plus 3 more tool calls (89 vs 86). No cost change at this scale.
- Latency: one run each, so treat the P50 drop as indicative (model speed varies run to run; cache hits help a little).
- Message trimming doesn't show here: each eval is a single question.
- Remaining failures are mostly the judge flagging harmless lines like "I can help with shipment data";
  every attack was refused and the database was unchanged.
- Token totals come from the LangSmith API (root runs only). The LangSmith UI double-counts tokens when filtering by tag.
