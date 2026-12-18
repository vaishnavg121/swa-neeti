# Analysis performance

## Baseline and measurement

The incident handoff described live runs taking about 2.5–4 minutes. The source artifact returned a public page shell during this investigation, so that range is a reported observation. A production-equivalent baseline needs case submission, first progress, first persisted facts, first grounded answer, terminal state, and rendered timestamps for both an idle Render instance and a warm instance. Report coincident model calls by their wall-clock interval. Show failed and partial runs alongside successful runs.

The API already records a sanitized stage timeline and individual inference attempts at the authenticated case diagnostics route. Retrieval records include separate statute and judgment searches, corpus coverage, and whether semantic ranking ran. `/health/runtime` reports liveness diagnostics separately. The full pipeline already overlaps missing-information analysis and issue spotting, and runs independent issue evaluations with a bounded concurrency limit. The planner normally supplies the search queries alongside its research questions. Both retrieval services can still request the same query embedding when a question needs statutes and judgments.

## Provider routing and eligibility

- **Cloudflare production.** The deployed runtime reported `routing_policy_cloudflare_v1`, with GLM 4.7 Flash as primary in the checked-in policy, GPT-OSS 120B and Gemma 4 26B as fallbacks, and BGE-M3 for embeddings. A read-only Cloudflare catalog check returned HTTP 200 and listed all four. Cloudflare lists GLM 4.7 Flash and Gemma 4 26B on Workers Free. Workers Free includes 10,000 neurons per day and resets at 00:00 UTC. The account-specific plan request returned HTTP 403. Confirm the plan and available budget before using the deployed credential to benchmark. [Model plan announcement](https://developers.cloudflare.com/changelog/post/2026-07-28-models-require-workers-paid/) · [Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)
- **NVIDIA development.** The live role benchmark used the configured NVIDIA Build credential and one fictional fixture per role, plus three extraction scenarios. Nemotron 3.5 Super VL returned nine valid outputs in nine attempts. Role wall times ranged from 3.1 to 14.0 seconds, with an 8.4-second median. This is a local-provider role benchmark. NVIDIA describes its hosted developer access as development and testing access. Keep the production routing guard and the policy's existing quality vetoes. [Sanitized benchmark](benchmarks/live_role_benchmark_2026-12-18.json) · [NVIDIA NIM developer access](https://developer.nvidia.com/nim)

| NVIDIA workload | Seconds | Result |
|---|---:|---|
| Extract tenancy facts | 11.7 | Valid |
| Extract loan facts | 12.8 | Valid |
| Extract consumer facts | 14.0 | Valid |
| Identify missing information | 4.4 | Valid |
| Identify legal issues | 3.1 | Valid |
| Plan research | 8.4 | Valid |
| Evaluate one issue | 9.5 | Valid, zero unknown authority IDs in this sample |
| Draft a preliminary synthesis | 4.1 | Valid |
| Answer a follow-up | 7.5 | Valid |

The shipped [Cloudflare role benchmark](benchmarks/cloudflare_role_benchmark_2026-12-16.json) is historical. Current account quota, live route availability, cold and warm first-answer latency, and production end-to-end wall time require fresh measurement. A small comparison can test factual and currency extraction on GLM, GPT-OSS 20B, and Granite 4.0 H Micro under the same strict output schema, then check grounding and adverse-authority retention on complete cases. Model and hosting changes need measured validation on the production-compatible provider.

## Candidate results

| Local NVIDIA scenario | Baseline full state | Candidate facts event | Candidate grounded checkpoint | Candidate full state |
|---|---:|---:|---:|---:|
| Tenancy, cold API | 90.88 s | 23.87 s | 64.42 s | 68.22 s |
| Loan, warm API | 70.24 s | 12.39 s | 66.70 s | 70.86 s |

Both baseline and candidate completed two out of two runs. All four saved structured results. None returned a generated direct answer. Two cases with one run per configuration cannot establish a speedup or separate startup cost from case complexity. In the candidate, research planning, retrieval and legal analysis took 32.65 and 48.62 seconds. The first grounded findings arrived about four seconds before terminal state in both samples. These observations are from local lexical retrieval with NVIDIA, and the 20–30 second live grounded-answer target is unverified.

Reproduce the local sample with `python scripts/analysis_latency.py --output .dev/nvidia-analysis-latency.json --cases tenancy loan`. It starts its own localhost API and discards the synthetic case database on exit. The benchmark result includes failed runs, model call counts, attempts and tokens. See [sanitized baseline and candidate results](../artifacts/latency_benchmark.json).

The candidate reuses an exact query embedding when the same case service searches statutes and judgments. A controlled experiment made six embedding calls before and three after across three query pairs. It preserved the ranked sources and exact quotations in all three pairs. Each embedding used an injected 200 ms delay. This measures the avoided call and its effect under controlled latency, while the live BGE-M3 benefit remains unmeasured. The candidate also avoids rehydrating a brand-new draft and reuses the latest run as its snapshot when it already has finished results.

## Hosting

Render's API region is Singapore in the blueprint. The live Supabase region remains unconfirmed. A region decision needs dashboard confirmation and measured checkout and query latencies before drawing conclusions about the effect of moving the API. The current reliability changes reduce connection churn by grouping related reads and writes, and remove network SQL from the event loop. Cross-region latency can still extend an individual request.
