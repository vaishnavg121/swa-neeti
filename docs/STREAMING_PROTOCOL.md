# Streaming protocol

`POST /api/cases/{case_id}/analyze/stream` returns `text/event-stream`. The frontend uses `fetch` plus a readable-stream parser because native `EventSource` only supports GET.

Each SSE message is named after its `type` and has a JSON `data` payload:

```json
{
  "type": "facts_extracted",
  "timestamp": "2026-08-27T00:00:00Z",
  "stage": "case_intake",
  "title": "Facts extracted",
  "summary": "Extracted 4 stated fact(s) and 2 evidence item(s).",
  "metadata": { "facts": 4, "evidence": 2 }
}
```

| Event | Meaning |
| --- | --- |
| `case_created` | Case entered the execution flow. |
| `case_intake_started` / `facts_extracted` | Input-supported extraction begins/completes. |
| `missing_fact_analysis_started` / `missing_fact_identified` / `missing_fact_analysis_completed` | Material-question review. |
| `issue_spotting_started` / `legal_issue_identified` / `issue_spotting_completed` | Preliminary category review. |
| `synthesis_started` / `analysis_completed` | Terminal synthesis sequence. |
| `research_planning_started` / `research_question_created` | Bounded research plan construction. |
| `legal_search_started` / `legal_search_completed` / `authority_retrieved` | Safe corpus actions and retained results, never raw model reasoning. |
| `issue_analysis_started` / `issue_analysis_completed` | Authority-linked preliminary analysis. |
| `research_gap_detected` / `research_iteration_started` | Corpus or factual gap and bounded follow-up iteration. |
| `sufficiency_check_started` / `sufficiency_check_completed` | Qualitative groundedness and coverage check. |
| `error` | Controlled provider or system failure; no internal exception detail is exposed. |

The stream contains concise progress summaries, not prompt contents, tool calls, hidden chain-of-thought, or raw model reasoning. The client should preserve already received events, stop its active state on `analysis_completed` or `error`, and fetch `GET /api/cases/{case_id}` after a successful terminal event.
# M4 events

After research, the stream may emit argument analysis, primary/opposing completion, contradiction check/detection, material-fact identification, scenario generation/case-turn identification, and balanced-assessment events. These are high-level progress messages, never chain-of-thought.

## M8 events

The bounded status stream adds `document_fact_reconciliation_started`, `document_fact_reconciled`, `reasoning_graph_build_started`, `reasoning_graph_build_completed`, `reasoning_graph_validation_started`, `reasoning_graph_validation_completed`, `support_matrix_started`, and `support_matrix_completed`. Metadata is limited to IDs, counts, statuses, and validation totals; source text and hidden reasoning are not streamed.
