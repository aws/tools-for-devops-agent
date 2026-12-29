# Look-alike failures: which limit, which cause

Three Bedrock failures that customers read as the same thing and fix the wrong way. Each section is a
decision tree to run **after** the classifier has rendered a locus, to name the cause and the fix. None
of them replaces Step 6: the ladder rules first, and this file refines what to prescribe.

These apply to the `bedrock` binding. On `sagemaker` or a self-hosted binding there is no request or
token quota to read, and a capacity problem is endpoint sizing, so the locus is `INFRASTRUCTURE`
(`references/hosting-bindings.md`).

| Looks like | Is one of | Tell them apart with | Section |
|---|---|---|---|
| "We are throttled, retries do not help" | request-rate limit, or token-rate limit | which applied quota is nearer its limit, and whether requests or tokens per request grew | A |
| "The model refuses, answers empty or fails" with clean error metrics | a guardrail intervening | `AWS/Bedrock/Guardrails` `InvocationsIntervened`, `stopReason`, onset against a guardrail change | B |
| "Bedrock is erroring, raise the quota" | service-side capacity, not an account quota | status code and error name, and quota headroom while the errors occur | C |

Check-ids are the existing ones: LLM-INV-007 and LLM-INV-002 for throttling and capacity, LLM-INV-005
for readiness, LLM-GRD-002 for guardrail interventions, LLM-GRD-006 for the guardrail version in use.
Do not invent a new id for these.

---

## A. Request-rate throttling vs token-rate throttling

Most models are throttled by a tokens-per-minute (TPM) quota. A requests-per-minute (RPM) quota is
enforced for some models on the `bedrock-runtime` endpoint and not others, and some models have none,
so read the model's own entry in Service Quotas before assuming an RPM limit exists
([runtime quotas](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-runtime.html)). Embedding
models are an exception: AWS says they are throttled by requests per minute rather than tokens per
minute ([quotas](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas.html)). Both limits
surface as `ThrottlingException` (429) and `InvocationThrottles`. The metric does not say which limit
was hit, and the fix differs.

```
Trigger: THROTTLES measured >= 1 and no SERVER_ERRORS dominance (Step 6 R1, throttle-only).

A1  Read the applied quota for the invocation path in use, by its code, one call
    (opsai-capacity-cost; fallback in references/related-skills.md). Latency-optimized
    inference and each cross-Region profile have their OWN RPM and TPM quotas, so match the
    quota to how the caller invokes. Never page the full ListServiceQuotas list.

A2  Utilisation of each limit, in the peak minute of the window:
      request side = (Invocations + InvocationThrottles) per minute  vs the RPM quota, if the
                     model has one in Service Quotas (throttled requests are not counted in
                     Invocations, so add them back)
      token side   = EstimatedTPMQuotaUsage per minute               vs the TPM quota
    -> One side at or near its quota and clearly nearer than the other?   That is the limit.
    -> Token side shows headroom but throttling is token-shaped (large max_tokens)?
         EstimatedTPMQuotaUsage is an approximation and is NOT the reservation that drives
         throttling. At the start of each request Bedrock reserves input tokens + max_tokens,
         then adjusts to actual use as the response is generated. A high max_tokens with short
         completions can throttle while the estimate sits well under the quota.
         Check max_tokens in the request config or the invocation log before ruling it out.
    -> Neither near its quota?   Not a per-minute quota. Check the daily token quota, the
         guardrail rate quota (AWS/Bedrock/Guardrails InvocationThrottles, Operation=ApplyGuardrail),
         and Section C. Do not call it quota posture on the throttle count alone.

A3  Quota not readable? Compare traffic shape with the preceding days (workload-specific, no fixed
    number):
      request rate = Invocations + InvocationThrottles per minute
      tokens per request = (InputTokenCount + OutputTokenCount) / Invocations
    -> Request rate grew, tokens per request flat?     request-rate limit.
    -> Tokens per request grew, request rate flat?     token-rate limit.
    -> Both grew, or neither?   Say the limit is not isolated, name the quota read that would
         decide it, and report the ruling as lower confidence. Do not pick one.
    Disclose that the quota was not read; this path is weaker than A2.

A4  The throttle text is a hint, never the ruling. Wording that names requests or tokens can point
    at one limit, but it varies by model and API. Confirm with A2 or A3 before you state it.
```

Token accounting for A2: count `InputTokenCount` plus `CacheWriteInputTokenCount`, and
`OutputTokenCount` times the model's output burndown rate. Some Anthropic models burn output tokens at
a multiple (the model card gives it), so 1,000 output tokens can consume several thousand quota tokens.
`CacheReadInputTokenCount` does not count toward the quota
([token counting](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-token-burndown.html)).

### Why the obvious fix fails

- **Retry and backoff.** AWS recommends exponential backoff with jitter, and it rides out a short burst.
  When demand stays above the limit it only delays the same load, and on a token limit every retry
  carries the same input and the same `max_tokens` reservation. A throttle that clears on retry is a
  burst; a throttle that persists across retries is a limit.
- **Raising the other quota.** An RPM increase does nothing for a TPM throttle, and the reverse.
  Raise the quota that A2 or A3 identified. Increases are not automatic.
- **Raising either quota when the cause is `max_tokens`.** If the reservation is far above the real
  completion size, lowering `max_tokens` frees quota with no increase.

### What to prescribe, by limit

| Limit | Fix, in order | Owner track |
|---|---|---|
| Request rate | Smooth or queue bursts on the client; SDK adaptive retry for the remaining burst; spread load with a cross-Region inference profile (its own quota); request an RPM increase if demand is sustained | `capacity-and-quota` |
| Token rate | Set `max_tokens` near the real completion size; shorten prompts and outputs; use prompt caching (cached reads do not count); use a cross-Region profile (its own quota); request a TPM increase if demand is sustained | `caller` for `max_tokens` and prompts, `capacity-and-quota` for the quota |

Locus: R1 gives `APPLICATION`, `INFRASTRUCTURE` when quota posture rather than request shape is the
cause. Transience follows Step 4: `TRANSIENT` if the throttle cleared inside the window, otherwise
`PERSISTENT`. Deciding check-id: LLM-INV-007.

---

## B. Guardrail set too tight

A guardrail that intervenes returns a normal model response with the configured blocked message and
`stopReason` set to `guardrail_intervened` ([guardrails with Converse](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-use-converse-api.html)).
It is not an API error. So `InvocationClientErrors`, `InvocationServerErrors` and `InvocationThrottles`
stay clean while users see refusals, canned text, or an agent loop that returns nothing useful. The
failure looks like a model or application fault, and the three error slots say there is none.

```
Trigger: users report refusals, blank or canned answers, or "the model got worse", and the error
         ledger is clean (all three slots measured 0 or no-datapoints).

B1  Is a guardrail in the path, and is it intervening?
      AWS/Bedrock/Guardrails InvocationsIntervened and Invocations, by GuardrailArn and
      GuardrailVersion, over the window and over a baseline before it.
      block share = InvocationsIntervened / Invocations
    -> No guardrail on the call?   Not this section.
    -> Where do the numbers sit?   AWS documents these metrics against the ApplyGuardrail operation
         ("Number of requests to the ApplyGuardrail API operation"). A guardrail attached to a
         Converse or InvokeModel call is reported in the same metrics: Invocations appears under the
         same dimensions as a direct ApplyGuardrail call (Operation=ApplyGuardrail;
         GuardrailArn + GuardrailVersion; GuardrailContentSource Input or Output), once for each side
         that is evaluated. One Converse call with both sides evaluated adds 2, so Invocations is
         not the number of model calls.
    -> InvocationsIntervened has no datapoints?   Record `no-datapoints`, not zero. Confirm that
         InvocationsIntervened has datapoints for the guardrail before trusting the block share. If
         it has none, count invocation-log records with stopReason guardrail_intervened over the
         same windows instead, and read the guardrail trace (B4)
         ([guardrail metrics](https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-guardrails-cw-metrics.html)).
    -> Share unchanged against its own baseline?             Not a guardrail change. Back to the ladder.
    -> Share clearly above its own baseline?                 Continue. Use the baseline, not a fixed
         percentage: AWS publishes no threshold (Guardrail 6). With few checks in the window a
         share means little, so report the counts as well.

B2  Which policy, which side?
      Split InvocationsIntervened by GuardrailPolicyType (content, topic, word, sensitive
      information, contextual grounding) and by GuardrailContentSource (Input or Output).
    -> One policy type carries most of it?   That is the policy to inspect (bedrock:GetGuardrail).
    -> Input-side?    User or system text is being blocked.
    -> Output-side?   The model's answers are being blocked; check whether the model or prompt
                      changed at the same time.

B3  Did the guardrail or its version change at onset?
      cloudtrail:LookupEvents EventSource=bedrock.amazonaws.com, then read eventName for
      UpdateGuardrail and CreateGuardrailVersion; compare the version the app calls with the
      published versions (bedrock:GetGuardrail) and deploy history for a version bump.
    -> Onset lines up with a change (stricter filter strength, a new denied topic, a word list,
       a sensitive-information action set to block, a new version in use)?
         Config is the cause. It is the strongest single signal.
    -> A DRAFT or an older version is what production calls?   LLM-GRD-006: judge the version
         actually used (api-quirks §5), not the DRAFT.
    -> No change, abrupt onset, hostile content from few callers?   Attack or abuse, the
         guardrail is working (api-quirks §11). Do not loosen it.

B4  Is the blocked traffic legitimate?
      Use invocation-log records with stopReason guardrail_intervened, or the guardrail trace if
      the application enabled it (trace on the Converse guardrail configuration). Report counts
      by policy and caller. Quote no prompt text, since it may hold personal data.
    -> Masked, not blocked?   A sensitive-information filter whose action is ANONYMIZE returns the
         same stopReason as a block (guardrail_intervened), with a usable answer in which each
         detected value is replaced by a placeholder such as {NAME} or {EMAIL}. Tell the two apart
         in the trace: the `action` of each sensitiveInformationPolicy entry is ANONYMIZED for
         masked values and BLOCKED for blocked content, and `actionReason` says "Guardrail masked."
         for masking. The trace holds the unmasked values, so treat it as sensitive
         ([guardrails with Converse](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-use-converse-api.html)).
    -> Benign requests from many callers blocked by one policy?   Too tight: false positives.
    -> Cannot read content (no logging, no trace)?   Say so as a gap. Do not replay requests
         through bedrock:ApplyGuardrail: it is billable and this skill never calls it.
```

### Why the obvious fix fails

- **Treating it as a model or app failure.** Retries, a model swap, or a prompt rewrite do not change
  a guardrail decision, and the error metrics the usual triage reads are clean by design.
- **Loosening or removing the guardrail.** A spike can be an attack the guardrail is stopping
  (`references/api-quirks.md` §11). Confirm false positives in B4 before weakening anything.

### What to prescribe

Tune the one policy B2 named, not the whole guardrail: filter strength, denied-topic definition and
examples, word list, or the sensitive-information action (block versus mask). Test the change
against the blocked samples on the DRAFT, publish a new version, then point the application at it.
State these as changes for the operator to make; this skill never modifies a guardrail. Owner track
`guardrails`.

Locus: the ledger is clean, so the ladder lands at R5, `APPLICATION`, `PERSISTENT`. Say in the prose
that the cause is the guardrail configuration, with LLM-GRD-002 as the deciding check-id.

---

## C. Capacity errors vs quota limits

Both interrupt requests, and both come back as errors. They have different owners. A quota limit is
the account's, returns 429 `ThrottlingException` and counts in `InvocationThrottles`. A capacity error
is the service's, and AWS states that a 503 is "not related to your account-level quotas or rate
limits" ([error codes](https://docs.aws.amazon.com/bedrock/latest/userguide/troubleshooting-api-error-codes.html)).

```
Trigger: ServiceUnavailableException, InternalServerException, overloaded_error,
         ModelNotReadyException, or InvocationServerErrors >= 1, alongside or instead of throttles.

C1  Name the class by code and status, not by the word "error":
      429 ThrottlingException            account quota          -> Section A, InvocationThrottles
      503 ServiceUnavailableException    high demand or temporary capacity, not quota
      529 overloaded_error               insufficient serving capacity, not a 429
      500 InternalServerException        service-side fault
      ModelNotReadyException (4xx 429)   model not ready; the AWS SDK retries it automatically,
                                         up to 5 times
                                         (https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html)
      Enumerate per Step 5b and give each code its own cause and remediation.

C2  Rule quota out with measurements, in the same window as the errors:
      attempts per minute (Invocations + InvocationThrottles) vs the RPM quota
      EstimatedTPMQuotaUsage per minute vs the TPM quota
      InvocationThrottles
    -> Both well below their quotas and InvocationThrottles measured 0 while server errors occur?
         Quota is not the limiter. A quota increase would change nothing.
    -> Throttles climb with your own traffic?   Quota, Section A, even if some 5xx are present.

C3  Scope it (Steps 1-4):
      AWS Health event for Bedrock in the Region; server errors across several unrelated models
      or one model; other callers in the account or other accounts; onset against your changes.
    -> Broad, uncorrelated with a customer change?   R2, PROVIDER, TRANSIENT.
    -> One model only?   Weaker. Model-specific capacity or readiness; ModelNotReadyException
         that clusters at low traffic is warm-up (LLM-INV-005). Persistent for one model only:
         check model lifecycle (LLM-INV-003) before calling it capacity.

C4  Both classes present?   Rule each on its own count and give each its own fix. The larger count
    leads the headline. Do not hand one remedy to both.
```

### Why the obvious fix fails

- **Raising a quota.** The account was not over a limit, so the increase changes nothing, and
  increases are not granted automatically. This is the common wrong turn when the word "limit" or
  "throttled" appears in the incident description.
- **Waiting without retrying correctly.** A synchronized retry from many clients adds load and delays
  recovery. Use exponential backoff with jitter, and honour a `Retry-After` header if the response
  carries one.
- **Fixing the application.** No request shape, prompt or IAM change addresses a service-side
  capacity condition.

### What to prescribe

For `PROVIDER`, prescribe no customer configuration fix: retry with exponential backoff and jitter,
and fail over. The options AWS documents for a 503 are another Region, or a cross-Region inference
profile, which routes across Regions and has its own quota
([API error codes](https://docs.aws.amazon.com/bedrock/latest/userguide/troubleshooting-api-error-codes.html),
[cross-Region inference](https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html)).
For a geographic profile, requests may be served from any Region in that
geography, and a global profile from any supported commercial Region, so check data-residency needs
and that service control policies allow the destination Regions first.

Provisioned Throughput or the Reserved Tier is for predictable, sustained demand, where the model
supports it, and is a hardening step for the next event, not the fix for this one. A cross-Region
inference profile cannot be combined with Provisioned Throughput. If it persists, the escalation to
AWS Support carries the request ID, model ID, Region and an approximate timestamp.

Locus and transience: R2 gives `PROVIDER`, `TRANSIENT` (`INFRASTRUCTURE` on a self-hosted binding,
where none of the above Bedrock options apply). Deciding check-id: LLM-INV-007, or LLM-INV-005 for
readiness. Owner track `capacity-and-quota` for a Provisioned Throughput decision.
