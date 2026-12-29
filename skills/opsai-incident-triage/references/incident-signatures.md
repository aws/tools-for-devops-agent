# LLM Incident Signatures

## Summary priors (managed binding)

The one-line priors that `SKILL.md` used to carry; the full table with API calls and traps follows.

| Symptom | First signal to check | Likely locus | Check / ref |
|---|---|---|---|
| `ThrottlingException` | `THROTTLES` (per `ModelId` and with no dimension) vs quota; backoff present? | APPLICATION, or INFRASTRUCTURE if quota posture | LLM-INV-007 |
| `ThrottlingException`, but `AWS/Bedrock` shows no throttles | `AWS/Bedrock/Guardrails` `InvocationThrottles`, `Operation=ApplyGuardrail` | INFRASTRUCTURE (guardrail rate quota) | LLM-INV-007 |
| `THROTTLES` climbing | Climb rate vs your own traffic growth | INFRASTRUCTURE | LLM-INV-002 |
| `ThrottlingException`, and the fix is unclear (retries do not help) | Which quota is nearer its limit: requests per minute or tokens per minute | APPLICATION, or INFRASTRUCTURE if quota posture | LLM-INV-007, `references/lookalike-failures.md` §A |
| `InternalServerError` / 5xx | `SERVER_ERRORS` rate across models + provider health | PROVIDER | classifier Steps 1–2 |
| 5xx / 503 from a **self-hosted** model server | ALB `HTTPCode_Target_5XX_Count`, target health, the server's own logs | **INFRASTRUCTURE**, never PROVIDER | `references/hosting-bindings.md` |
| `ServiceUnavailableException` | Exception dominance + Health events; quota headroom while it occurs | PROVIDER | classifier Step 5, `references/lookalike-failures.md` §C |
| `ModelNotReadyException` | Cold-start clustering; one model? | PROVIDER | classifier Step 5 |
| `ServiceUnavailableException` (503) or `overloaded_error` (529), with quota headroom | Quota headroom in the same window (`EstimatedTPMQuotaUsage`, attempts per minute, `InvocationThrottles`), then Health and blast radius | `cloudwatch:GetMetricData`, `health:DescribeEvents` | PROVIDER | AWS documents a 503 as not related to account quotas, so a quota increase does not fix it. Backoff with jitter and a cross-Region inference profile (or another Region) do; Provisioned Throughput is hardening for sustained demand. Decision tree: `references/lookalike-failures.md` §C (LLM-INV-007). |
| `ValidationException` | Request shape / params / context length | APPLICATION | LLM-INV-011 |
| Intermittent timeouts | Latency p90/p99 vs baseline; stage isolation | UNDETERMINED | LLM-TEL-001 |
| Not responding at all | Ingress 5xx before the loop runs, then model latency | INFRASTRUCTURE | `references/request-path.md` |
| Agent loop returning empty | **Bind first.** `agentcore`: alias→version, guardrail intervention, finish reason. Self-hosted: the loop's own logs | APPLICATION | `references/api-quirks.md` §6, §11 |
| Refusals or canned answers, error metrics clean | `AWS/Bedrock/Guardrails` `InvocationsIntervened` share vs its baseline (else the `stopReason` `guardrail_intervened` count); guardrail change at onset | APPLICATION | LLM-GRD-002, `references/lookalike-failures.md` §B |
| Feature fails, Bedrock metrics normal, onset matches a dependency incident | `Invocations` dip at onset; first failing span in app traces; retrieval result size | APPLICATION (the dependency) | LLM-TEL-001, LLM-KB-001 |
| Retrieval returning nothing | Ingestion-job history (not resource status) | APPLICATION | `references/api-quirks.md` §8 |
| Latency spike, no config change | Server latency vs Health; blast radius | PROVIDER | classifier Steps 3–4 |
| `TimeToFirstToken` degradation | TTFT trend; one model vs many | UNDETERMINED | `references/metrics-and-logs.md` |

A lookup table from an observed symptom to the first signal to check, the read-only APIs that produce
that signal, the likely fault locus from the classifier, and the trap that most often
causes a misread. **This is a starting-point index, not a shortcut around the classifier** — always
confirm by running `transient-vs-config-classifier.md` end to end. A "likely locus" here
is the prior, not the ruling.

**Every metric name below is the `bedrock` binding's.** Bind at Step 0 (`hosting-bindings.md`) and
substitute. The locus column gives the **managed-binding** prior: on a self-hosted binding every
`PROVIDER` prior reads `INFRASTRUCTURE`, because the customer is the provider there; on `third-party`
a `PROVIDER` prior is a hypothesis resting on absence of a customer-side signal.
**No row here is a precondition on the classifier.** These rows select which evidence to gather; they
never gate whether a locus is rendered. A check-id whose detection rule needs a non-zero signal is a
rule about whether that *finding* fires, never a rule about whether the ladder runs — a ledger of zeroes
is a complete ledger and rules at R5. No symptom has to match for a locus to be required.

Locus: `PROVIDER` (the entity serving the model; retry/failover) · `INFRASTRUCTURE` (the customer's own
serving or network layer) · `APPLICATION` (caller, request shape, orchestration, identity) ·
`UNDETERMINED` (Step 0 could not bind, or R3/R4 fired). See `transient-vs-config-classifier.md`.

| Symptom | First signal to check | APIs to call | Likely locus | Notes / trap |
|---|---|---|---|---|
| `ThrottlingException` in logs/responses | `THROTTLES` trend vs applied quota; is backoff present? | `cloudwatch:GetMetricData` (`InvocationThrottles` per `ModelId` and with no dimension, since requests that fail before model resolution carry no `ModelId`; `EstimatedTPMQuotaUsage`), invocation-log scan | APPLICATION, or INFRASTRUCTURE if quota posture | Throttling is a 4xx client signal — under-provisioned quota or missing backoff/jitter. Only leans service-side if it coincides with a broad regional event. Remediate via inference profile / backoff (LLM-INV-002, LLM-INV-007). |
| `THROTTLES` climbing steadily | Rate of climb vs traffic growth; single vs many models | `cloudwatch:GetMetricData` (`InvocationThrottles`, `Invocations` by `ModelId`) | INFRASTRUCTURE | Climbing with your own traffic growth = quota pressure (your config). Simultaneous climb across unrelated models in a region can indicate regional capacity → check Health. |
| `ThrottlingException`, and it is unclear whether requests or tokens are the limit | Which applied quota is nearer its limit in the peak minute: attempts per minute vs the requests-per-minute quota, `EstimatedTPMQuotaUsage` vs the tokens-per-minute quota; else whether the request rate or tokens per request grew | `cloudwatch:GetMetricData` (`Invocations`, `InvocationThrottles`, `EstimatedTPMQuotaUsage`, `InputTokenCount`, `OutputTokenCount`), `servicequotas:GetServiceQuota` (service code `bedrock`) | APPLICATION, or INFRASTRUCTURE if quota posture | Retrying a sustained token-rate throttle only repeats the same load, and raising the quota that is not binding changes nothing. `EstimatedTPMQuotaUsage` is not the reservation that drives throttling (input tokens plus `max_tokens` are reserved at the start of a request), so a large `max_tokens` can throttle below the estimate. Decision tree: `references/lookalike-failures.md` §A (LLM-INV-007). |
| `ThrottlingException` but `AWS/Bedrock` shows no `InvocationThrottles` | Guardrail throttling on `ApplyGuardrail` | `cloudwatch:GetMetricData` (`AWS/Bedrock/Guardrails` `InvocationThrottles`, dimension `Operation=ApplyGuardrail`), `bedrock:GetGuardrail` | INFRASTRUCTURE | The model's own metrics stay clean while the guardrail's rate quota throttles, so a check of `AWS/Bedrock` alone reports "no throttling" and is wrong. Remediation owner: the `guardrails` track (guardrail limits) or the `capacity-and-quota` track (quota increase). |
| 5xx / 503 from a self-hosted model server | Target 5xx and target health on the load balancer in front of it | `cloudwatch:GetMetricData` (`AWS/ApplicationELB` `HTTPCode_Target_5XX_Count`, `UnHealthyHostCount`) | INFRASTRUCTURE | The customer is the provider, so `PROVIDER` has no referent and there is no AWS Health event for the model. Never prescribe cross-Region inference for a self-hosted model. |
| `InternalServerError` / generic 5xx | Server-error rate across multiple models; AWS Health | `health:DescribeEvents`, `cloudwatch:GetMetricData` (`InvocationServerErrors` by `ModelId`) | PROVIDER | 5xx dominating with no correlated customer change and broad blast radius → service-side. Do NOT prescribe config fixes. Confirm onset is uncorrelated with a deploy (classifier Step 4). |
| `ServiceUnavailableException` | Presence/dominance of the exception; Health events | `health:DescribeEvents`, invocation-log error-pattern scan | PROVIDER | This is a service-side exception signature (classifier Step 5). Recommend retry with exponential backoff + jitter, or cross-region failover. |
| `ModelNotReadyException` | Whether it clusters at cold-start / low-traffic model; is it one model? | invocation-log scan, `cloudwatch:GetMetricData` (`Invocations`, `TimeToFirstToken`) | PROVIDER | Model warm-up / readiness is service-side. Transient and self-resolving; retry/backoff. If persistent for one model only, cross-check model lifecycle (could be deprecation/EOL, LLM-INV-003). |
| `ValidationException` | Request shape, parameter support, context length | invocation-log error-pattern scan (`ValidationException`) | APPLICATION | Malformed request / unsupported parameter / context too long. Purely client-side; never a service transient. Fix the request (LLM-INV-011). |
| Intermittent timeouts | Latency distribution (p90/p99) vs baseline; stage isolation | `cloudwatch:GetMetricData` (`InvocationLatency` p50/p90/p99), AgentCore spans | UNDETERMINED | Could be service-side latency or a client timeout set too low. Isolate the stage (telemetry) before ruling. "No datapoints" ≠ zero (api-quirks §10). |
| Agent loop returning empty / blank responses | **Bind first.** `agentcore`: alias → version resolution, guardrail intervention, finish reason. Self-hosted: the loop's own logs | `bedrock:GetAgent`/`bedrock:GetAgentAlias`, `cloudwatch:GetMetricData` (`AWS/Bedrock/Guardrails` `InvocationsIntervened`), log `stopReason` scan | APPLICATION | `PREPARED` status ≠ what the alias serves (api-quirks §6) — resolve alias→version **on an `agentcore` binding**. There is no alias on any other binding, and reaching for one is a category error. Guardrail blocking (`guardrail_intervened`) looks like "empty" but is the guardrail working (api-quirks §11). |
| Refusals, canned or empty answers while `InvocationClientErrors`, `InvocationServerErrors` and `InvocationThrottles` are clean | The guardrail block share, `InvocationsIntervened` / `Invocations` by `GuardrailArn` and `GuardrailVersion`, vs its baseline when `InvocationsIntervened` has datapoints, otherwise the `stopReason` `guardrail_intervened` count in the invocation log; then `GuardrailPolicyType` and `GuardrailContentSource` | `cloudwatch:GetMetricData` (`AWS/Bedrock/Guardrails`), `bedrock:GetGuardrail`, `cloudtrail:LookupEvents` (`EventSource=bedrock.amazonaws.com`, `UpdateGuardrail`, `CreateGuardrailVersion`), log scan for `stopReason` `guardrail_intervened` | APPLICATION | An intervention is a normal response, not an API error, so the error slots stay clean. A share above baseline whose onset matches a guardrail change, with benign requests blocked by one policy type, is a configuration that is too tight. A share above baseline with no change and hostile content from few callers is the guardrail working (api-quirks §11). Never replay with `bedrock:ApplyGuardrail`. `Invocations` counts each evaluated side once, so a call with input and output evaluated adds 2. Decision tree: `references/lookalike-failures.md` §B (LLM-GRD-002). |
| Not responding at all / hangs | Ingress 5xx before the loop runs, then model latency | load-balancer or API Gateway metrics, then the bound latency metric | INFRASTRUCTURE | An unreached model and a slow model look identical from the caller. Start at request-path stage 2, not stage 4 (`request-path.md`). |
| Model-backed feature failing while Bedrock metrics look normal, onset matching a dependency incident | `Invocations` across the onset (a dip means requests never reached the model); the first failing span in application traces or logs | `cloudwatch:GetMetricData` (`Invocations`), `logs:StartQuery` on the application's log group, `bedrock:ListIngestionJobs` for a knowledge base | APPLICATION | Clean model metrics locate the fault upstream of the model; they do not clear the feature. A dependency that returns empty or partial context makes a successful model call return a bad answer, so compare retrieval result size on failing vs healthy requests. After a restore or re-index, confirm the query embedding model and dimension match the index (general knowledge, no check-id). No per-stage spans is LLM-TEL-001. Name the failing component apart from the symptom surface, and say whether the feature should degrade gracefully (timeout, circuit breaker, defined fallback). |
| Retrieval returning nothing | Ingestion-job history, not resource status | `bedrock:ListIngestionJobs` (per-job `statistics`)/`GetIngestionJob` (`GetIngestionJob` needs `EnableOpsaiIncidentTriage`), `bedrock:GetKnowledgeBase` | APPLICATION | KB `ACTIVE` ≠ data ingested (api-quirks §8). Empty vector store returns nothing even when wiring is valid. Verify a `StartIngestionJob` completed (LLM-KB-001). |
| Latency spike with no config change | Server latency vs AWS Health; blast radius | `health:DescribeEvents`, `cloudwatch:GetMetricData` (`InvocationLatency`, `InvocationServerErrors`) | PROVIDER | "No config change" + abrupt onset + broad blast radius leans service-side (classifier Steps 3–4). Confirm against deployment markers that nothing changed customer-side. |
| `TimeToFirstToken` degradation (streaming) | `TimeToFirstToken` trend; one model vs many | `cloudwatch:GetMetricData` (`TimeToFirstToken` by `ModelId`) | UNDETERMINED | Degradation across many models/accounts → service-side capacity. For one model only, could be regional capacity for that model or prompt bloat inflating queue time — isolate with token-count metrics before ruling. |
| Slower after the caller moved to a different Region from the one it calls Bedrock in | Caller's own client-side timing before vs after the move; `InvocationLatency` and `TimeToFirstToken` vs the pre-move baseline | `cloudwatch:GetMetricData` (`InvocationLatency`, `TimeToFirstToken` by `ModelId`) | APPLICATION (`PERSISTENT`) | AWS defines `InvocationLatency` as the time from when a request is sent to when the last token is received ([runtime metrics](https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-runtime-metrics.html)): never claim it excludes network time, and never rule the cross-Region hop in or out from it alone. No client-side per-stage timing is LLM-TEL-001 (`references/checks-telemetry.md`). The hop is paid on every call, so sequential calls (agent loops, multi-turn) multiply it, and streaming `TimeToFirstToken` includes it. Options: call `bedrock-runtime` in the caller's Region where the model is offered, or use the geographic cross-Region inference profile for the caller's geography, stating that requests may be routed to any Region in that profile's geography ([cross-Region inference](https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html)). |

## How to use this table

1. Match the observed symptom to a row.
2. Pull the **first signal** using the listed read-only APIs.
3. Treat the **likely locus** as a prior, then run the full `transient-vs-config-classifier.md`
   decision tree to render the actual locus — the classifier's blast-radius, onset-timing, and
   client-vs-server steps override the prior whenever they disagree. Step 0's binding overrides the
   metric names in the row.
4. Before interpreting any API response, consult `api-quirks.md` for the traps noted in the row —
   several of these symptoms (empty agent response, empty KB, "no datapoints") are routinely misread.

## AWS-doc-citation

https://docs.aws.amazon.com/bedrock/latest/userguide/troubleshooting-api-error-codes.html
