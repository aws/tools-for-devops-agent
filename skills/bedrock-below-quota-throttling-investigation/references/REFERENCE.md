# Reference

Tables, sources and per-endpoint detail for `SKILL.md`. Pages were read on 2026-12-12 and again on
2026-12-19; table (b) keeps its 2026-12-12 date. Quoted text here and in SKILL.md is word for word
from the page named in section (a) for that rule, apart from section (h), which quotes the
neighbour skills' own SKILL.md files.

## (a) Sources

| page | rules SKILL.md takes from it |
|---|---|
| [How tokens are counted](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-token-burndown.html) | start and end deductions on bedrock-runtime, the adjustment during processing, cache reads not counted, both cache counts 0 without prompt caching, burndown rates, where the cards list them, the 1:1 default and where the rates apply, the 36,000 and 9,000 example and the 5,250 example, per-minute and per-day deductions, reducing max_tokens |
| [Quotas for the bedrock-runtime endpoint](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-runtime.html) | quota entries and scope, models with no RPM quota, lifecycle check before an increase, the Service Quotas route for a quota marked Yes, its list of quotas raised together through the Cross-Region InvokeModel request and that quota's name, the priority condition |
| [Amazon Bedrock endpoints and quotas, AWS General Reference](https://docs.aws.amazon.com/general/latest/gr/bedrock.html) | quota names as Service Quotas shows them, per-model per-day entries, its list of quotas raised together (with the requests-per-minute quotas), the Service Quotas route for a quota marked Yes, the limit increase form for a quota that is not adjustable |
| [Quotas for the bedrock-mantle endpoint](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-mantle.html) | input check with max_tokens or the model maximum, separate input and output quotas and their names, no RPM quota, replenishment, cache reads not counted, internal rate limiting not in Service Quotas, increases through AWS Support and the usage condition for approval |
| [Quotas for Amazon Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas.html) | embedding models throttled by RPM |
| [Capacity best practices](https://docs.aws.amazon.com/bedrock/latest/userguide/scaling-throughput-best-practices.html) | the two endpoints, the APIs each supports and bedrock-runtime marked (recommended), throttled well below a quota, separate TPM and RPM entries, entries per call type and their names in Service Quotas (latency-optimized included), per-model per-day quotas, adjustability, a 429 against a 503 or 529 and what each means, a quota increase not stopping them, HTTP 429 for ModelNotReadyException, quota is not a capacity guarantee, capacity that is reserved rather than permitted, bedrock-mantle models with and without published quotas, the bedrock-mantle quota names in Service Quotas, switching to a global profile, the support case fields |
| [Monitor bedrock-runtime inference](https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-cw.html) | metric names and meanings, EstimatedTPMQuotaUsage caveat, throttles absent from Invocations, throttle counts depend on SDK retries, quota rejections in InvocationClientErrors, ModelId and ContextWindow dimensions, cache writes counted |
| [Monitor bedrock-mantle inference](https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-mantle-metrics.html) | AWS/BedrockMantle metrics, no throttle metric, in-region only |
| [Prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) | static prefix, cache misses on a changed prefix |
| [Cross-Region inference](https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html) | no additional routing cost, geographic profile for data residency, SCP requirements per profile type |
| [Model lifecycle](https://docs.aws.amazon.com/bedrock/latest/userguide/model-lifecycle.html) | Active, Legacy and EOL states |
| [GetFoundationModel](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_GetFoundationModel.html), [FoundationModelLifecycle](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_FoundationModelLifecycle.html) | `modelDetails.modelLifecycle.status`, `ACTIVE` or `LEGACY` |
| [InvokeModel](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_InvokeModel.html) | `ModelNotReadyException` and its HTTP status code 429 |
| [Anthropic model cards](https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards-anthropic.html), the list of models, and each model's card linked in table (b), the [Claude Haiku 4.5 card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-4-5.html) among them | from the cards: burndown rate per model, table (b); lifecycle stage; the bedrock-runtime availability table per Region (In-Region, Geo, Global); the model ID beside the geo and global inference IDs. From the Claude Haiku 4.5 card: its bedrock-runtime endpoint requires a geo or global inference profile ID |

## (b) Output burndown rates on bedrock-runtime, as read on 2026-12-12

Beside the Anthropic card sentence in section (c): "Unless otherwise specified in the model card,
the burndown rate for all other models is 1:1 (1
output token consumes 1 token from your quota)." The How tokens are counted page also gives
OpenAI GPT-5.6 Sol, GPT-5.6 Terra and GPT-5.6 Luna 10x. Rates change with new models: take any
rate by the rate rule in section (c).

Each card lists the model ID beside its geo and global inference IDs, and has a bedrock-runtime
availability table per Region. Where its In-Region column reads not supported, the model is
called through a geographic or global profile; the Claude
Haiku 4.5 card puts it as "For this model, the bedrock-runtime endpoint requires a geo or global
inference profile ID. The bare model ID isn't supported for on-demand throughput."

| model | output burndown rate | lifecycle on the card | source |
|---|---|---|---|
| Claude 3 Haiku | none on the card | EOL: 2026-09-10 (certain regions) | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-3-haiku.html) |
| Claude Fable 5.1 | 10x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-fable-5-1.html) |
| Claude Fable 5.2 | 10x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-fable-5-2.html) |
| Claude Fable 5 | 5x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-fable-5.html) |
| Claude Haiku 4.5 | 5x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-4-5.html) |
| Claude Haiku 5.5 | 10x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-5-5.html) |
| Claude Mythos 5.1 | 2.5x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-mythos-5-1.html) |
| Claude Mythos 5.2 | 2.5x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-mythos-5-2.html) |
| Claude Mythos 5 | none on the card | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-mythos-5.html) |
| Claude Opus 4.1 | 5x | Legacy | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-4-1.html) |
| Claude Opus 4.5 | 5x | Legacy | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-4-5.html) |
| Claude Opus 4.6 | 5x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-4-6.html) |
| Claude Opus 4.7 | 5x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-4-7.html) |
| Claude Opus 4.8 | 15x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-4-8.html) |
| Claude Opus 5 | 10x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5.html) |
| Claude Opus 5.5 | 10x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5-5.html) |
| Claude Sonnet 4 | 5x | EOL: 2026-10-14 | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-4.html) |
| Claude Sonnet 4.5 | 5x | Legacy | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-4-5.html) |
| Claude Sonnet 4.6 | 5x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-4-6.html) |
| Claude Sonnet 5 | 10x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-5.html) |
| Claude Sonnet 5.5 | 10x | Active | [card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-5-5.html) |

## (c) How tokens are counted on bedrock-runtime: rules, formulas, examples and advice

The counting rules, from the How tokens are counted page, for each request:
- At the start, "Total input tokens + max_tokens" is deducted from the per-minute and per-day
  quotas, and "The request is throttled if you exceed a quota." Total input is
  `InputTokenCount + CacheWriteInputTokenCount`.
- During processing, the deduction is periodically adjusted to the output tokens actually
  generated.
- At the end it counts `InputTokenCount + CacheWriteInputTokenCount + (OutputTokenCount x burndown
  rate)`, and unused tokens are replenished. `CacheReadInputTokenCount` is not counted.

The burndown sentences, both from the How tokens are counted page: "Token burndown rates apply
only to models available on the bedrock-runtime endpoint." and "Each Anthropic model card lists
the burndown rate for that model under Quotas and Limits." For other models, section (b) gives
AWS's 1:1 default and the other rates the How tokens are counted page lists.

The rate rule. Take the rate for the model in use from section (b) and give its date, 2026-12-12.
For a model section (b) does not list, the fallback is the rate on the model's card: read it if you
can open the page, or ask the user for it. Say which source each rate came from. Where section (b)
reads none on the card, the How tokens are counted page does not settle which of its sentences
applies to that Anthropic model: the Anthropic card sentence of the burndown sentences above, or
the 1:1 sentence section (b) quotes. Say that the card names no rate and that the page does not settle it,
give the figure at 1:1, mark that rate unconfirmed and ask the user for it. Using 1:1 there is a
reading of the page, not an AWS rule.

Formulas from the `AWS/Bedrock` metrics (SKILL.md Step 2). Each is an estimate from the
per-request rule above, not an AWS figure:
- Per-request averages: `(InputTokenCount + CacheWriteInputTokenCount) / Invocations + max_tokens`
  at the start, and `(InputTokenCount + CacheWriteInputTokenCount + OutputTokenCount x rate) /
  Invocations` at the end.
- For a minute of metrics, the reservation is about
  `InputTokenCount + CacheWriteInputTokenCount + max_tokens x Invocations`; compare it with the
  applied quota. `Invocations` counts accepted requests only.
- When the start deduction exceeds the end count, lowering `max_tokens` frees at most the
  difference per request (the examples below show this case and its opposite).

The page's two examples are for a model with a 5x output burndown rate
(InputTokenCount 3,000, CacheReadInputTokenCount 4,000, CacheWriteInputTokenCount 1,000,
OutputTokenCount 1,000).

With max_tokens 32,000: "Initial deduction when request is made: 36,000 (= 3,000 + 1,000 +
32,000)" and "Final adjusted deduction after response is generated: 9,000 (= 3,000 + 1,000 +
1,000 x 5)".

With max_tokens 1,250: "Initial deduction when request is made: 5,250 (= 3,000 + 1,000 + 1,250)"
and "Final adjusted deduction after response is generated: 9,000 (= 3,000 + 1,000 + 1,000 x 5)".
The page calls this max_tokens "optimized, because the initial deduction is only slightly higher
than the final adjusted deduction." The page's own figures put the initial deduction (5,250)
below the final one (9,000), so with a rate above 1:1 the end count can exceed the start
deduction; do not repeat "slightly higher" to the user.

In both examples the 4,000 cache-read tokens are in neither the initial nor the final deduction.

The page also advises "If you’re hitting TPM quotas earlier than expected, try reducing
max_tokens to better approximate the size of your completions.", and says "If you don't use
prompt caching, both CacheWriteInputTokenCount and CacheReadInputTokenCount will be 0."

## (d) Metrics

| namespace | metric | what the page says it is |
|---|---|---|
| AWS/Bedrock | `InputTokenCount` | "Number of tokens in the input." |
| AWS/Bedrock | `CacheWriteInputTokenCount` | "Number of input tokens written to the prompt cache. These tokens count toward your TPM quota." |
| AWS/Bedrock | `CacheReadInputTokenCount` | "Number of input tokens read from the prompt cache. These tokens are charged at a reduced rate and don't count toward your TPM quota." |
| AWS/Bedrock | `OutputTokenCount` | "Number of tokens in the output." |
| AWS/Bedrock | `Invocations` | accepted requests; "This count includes requests that later failed with a client-side or server-side error. It doesn't include throttled requests" |
| AWS/Bedrock | `InvocationThrottles` | "Number of invocations that the system throttled. Throttled requests aren't counted in the Invocations, InvocationClientErrors, or InvocationServerErrors metrics. The number of throttles you see will depend on your retry settings in the SDK." |
| AWS/Bedrock | `InvocationClientErrors` | "This count includes requests that were rejected for exceeding a service quota; those requests are not counted as throttles." |
| AWS/Bedrock | `EstimatedTPMQuotaUsage` | "This metric is an approximation and does not reflect the reservation-based token consumption that drives throttling decisions." "Do not use this metric as the sole indicator for quota use or capacity planning." |
| AWS/Bedrock | `ModelId` + `ContextWindow` series | "is therefore a subset of the ModelId series, not an additional amount." |
| AWS/Bedrock | error and throttle counts filtered by `ModelId` | "filtering by ModelId can undercount errors" |
| AWS/BedrockMantle | `Inferences`, `TotalInputTokens`, `TotalOutputTokens` | completed requests and billable tokens; throttles are tracked in the application (section (g)) |

Reading rules for the `AWS/Bedrock` metrics (SKILL.md Step 2):
- Read each series with the `ModelId` dimension alone: the `ModelId` + `ContextWindow` series is
  a subset of it, not an additional amount.
- Read the throttle count without a dimension as well, since filtering by `ModelId` can
  undercount errors.

## (e) Quota entries and increase routes, bedrock-runtime

From the bedrock-runtime quotas page (scope in brackets):
- Cross-Region InvokeModel tokens per minute for ${model} (per model, per Region)
- On-demand InvokeModel tokens per minute for ${model} (per model, per Region)
- Cross-Model Max Tokens Per Day (per account, per Region)
- InvokeModel requests per minute for ${model} (per model, per Region); "RPM is enforced for some
  models on the bedrock-runtime endpoint and not others"

In Service Quotas, the Capacity best practices page says the per-call-type entries have "names
beginning On-demand model inference, Cross-region model inference, and Global cross-region model
inference." The General Reference lists, for example, "On-demand model inference requests per
minute for Anthropic Claude Sonnet 4.6" and "On-demand model inference tokens per minute for
Anthropic Claude Sonnet 4.6", and per-model per-day entries named "Model invocation max tokens
per day for" a model. "Latency-optimized inference has its own entries as well." The Capacity
best practices page: "Some models also have a per-day token quota in addition to the per-minute
quotas."

Per-day quotas. Cross-Model Max Tokens Per Day applies per account, per Region, across "all
supported Amazon Bedrock models for this account", and its "Token count is estimated based on
on-demand pricing" (the per-day sentence). By the start rule in section (c), each request to a
supported model also deducts from this quota, so teams that call supported models in one account
and Region share one daily quota. A model's own per-day entry, where it has one, is in the General
Reference's words the "Daily maximum tokens for model inference for" that model.

Two names for the route quota. The bedrock-runtime quotas page and the General Reference's
increase section name it "Cross-Region InvokeModel tokens per minute for ${model}"; the General
Reference's table lists the cross-Region entries by their Service Quotas names, for example
"Cross-region model inference tokens per minute for Anthropic Claude Sonnet 4.6". SKILL.md Step 5
says which name the answer gives. Cross-Model Max Tokens Per Day has the same name on both pages.

Increase routes. The bedrock-runtime quotas page: "If a quota is marked as Yes, you can adjust it
by following the steps at Requesting a Quota Increase in the Service Quotas User Guide." Its list
of quotas raised together:
- Cross-Region InvokeModel tokens per minute for ${model}
- On-demand InvokeModel tokens per minute for ${model}
- Cross-Model Max Tokens Per Day

"To request an increase for any combination of these quotas, request an increase for the
Cross-Region InvokeModel tokens per minute for ${model} quota by following the steps at Requesting
a Quota Increase in the Service Quotas User Guide. After you do so, the support team will reach
out and offer you the option of also increasing the other two quotas."

The General Reference: "If a quota is marked as No, you can submit a request through the limit
increase form to be considered for an increase." Its list of quotas raised together:
- Cross-Region InvokeModel tokens per minute for ${model}
- Cross-Region InvokeModel requests per minute for ${model}
- On-demand InvokeModel tokens per minute for ${model}
- On-demand InvokeModel requests per minute for ${model}

"To request an increase for any combination of these quotas, request an increase for the
Cross-Region InvokeModel tokens per minute for ${model} quota by following the steps at Requesting
a Quota Increase in the Service Quotas User Guide. After you do so, the support team will reach
out and offer you the option of also increasing the other three quotas."

So a requests-per-minute quota is on the General Reference's list only, and Cross-Model Max
Tokens Per Day on the bedrock-runtime quotas page's list only. For an RPM verdict, the quota to
raise is the model's RPM quota (the route rule in section (m)). If its entry is
adjustable, the user requests it in Service Quotas (the General Reference uses the words
quoted above for the bedrock-runtime quotas page). If it is marked No, the General
Reference's route is the limit increase form, by its sentence above. If the entry was not read,
the adjustable check in section (m) applies. The General Reference's combined route is
a request for the Cross-Region InvokeModel tokens per minute quota, a tokens-per-minute request,
so the answer gives it only where the route rule in section (m) gives it; for an
RPM verdict it does not.

## (f) Reads, and what to ask when a read is refused

Every action is read-only and is in `automation/iam-policy.json`. Each is also granted by the AWS
managed policy AIDevOpsAgentAccessPolicy (checked against versions 17, 18 and 19; version 19 has
been the default version since 2026-12-17), through the entry named.

| read | action | AIDevOpsAgentAccessPolicy entry | if refused, ask for |
|---|---|---|---|
| model IDs with traffic | `cloudwatch:ListMetrics` | `cloudwatch:List*` | the model or profile ID the client sends |
| token, invocation and throttle metrics | `cloudwatch:GetMetricData` | `cloudwatch:GetMetricData` | the dashboard values for the throttled minutes |
| applied quota values, adjustable or not | `servicequotas:ListServiceQuotas`, `servicequotas:GetServiceQuota` | `servicequotas:List*`, `servicequotas:Get*` | the values Service Quotas shows for the exact entry |
| lifecycle status, `modelDetails.modelLifecycle.status` (`ACTIVE` or `LEGACY`) | `bedrock:GetFoundationModel` | `bedrock:GetFoundationModel` | the status on the model card |
| burndown rate, lifecycle, availability per Region, model ID beside the profile IDs | the model card, or the How tokens are counted page for the burndown rates it gives (public pages, no API) | not an API read | for the rate, the rate rule in section (c); for the rest, the values from section (b) with its date, or from the user; say which |

Not read from any API: the `max_tokens` value the client sends (ask), and whether the model is
called on demand or through a profile when the ID does not show it (ask).

## (g) bedrock-mantle

Metrics: `AWS/BedrockMantle` publishes `Inferences`, `TotalInputTokens` and `TotalOutputTokens`,
and no throttle metric: "To monitor throttling, track HTTP 429 responses in your application."
There is no cross-Region inference on this endpoint: "bedrock-mantle is in-region only".

Quota check: "The number of input tokens in the request, plus the value of max_tokens (or the
model-specific maximum if max_tokens is not set), is checked against the input-tokens-per-minute
quota for the requested model." Output tokens count against the separate output-tokens-per-minute
quota as they are generated. "After the response completes, any unused portion of the initial
input-token reservation (the difference between max_tokens and the actual output) is replenished
to your quota." "Models available exclusively on the bedrock-mantle endpoint have separate quotas
for input and output tokens, so burndown does not apply."

Limits: "The bedrock-mantle endpoint does not enforce requests-per-minute (RPM) quotas." "Cached
input tokens read through prompt caching do not count against the input-tokens-per-minute quota."
"The endpoint may apply additional internal rate limiting that is not exposed in Service Quotas."
The Capacity best practices page, for this endpoint: "Models with published quotas have separate
per-model, per-Region input-token and output-token quotas." and "Models without published TPM
quotas do not currently have per-account TPM quotas exposed in Service Quotas. This does not mean
that throughput is unlimited. Measure your own token rate and ramp gradually, because requests can
still be throttled or rejected."

Quota entries, per model, per Region. The Capacity best practices page: "In Service Quotas, their
names begin with [bedrock-mantle endpoint] Input tokens per minute and [bedrock-mantle endpoint]
Output tokens per minute, followed by the model name." The bedrock-mantle quotas page names the
same two quotas "Bedrock Mantle input tokens per minute for ${model}" and "Bedrock Mantle output
tokens per minute for ${model}".

Increases: requests go "through the AWS Support limit increase form", and "Approval depends on
whether your existing usage justifies the increase". The bedrock-mantle quotas page, as read on
2026-12-12, gives no lifecycle rule and no priority condition.

## (h) Neighbour skills: when each fits, and their own words

Each line gives when that skill fits better than this one, then its own words, quoted from its
SKILL.md on upstream main.
- `opsai-incident-triage`: a live model failure or slowdown with no below-quota question, and
  broad status questions such as whether you are being throttled. Its words: for "a live failure
  or slowdown where a model call is in the failing path", and for "broad status questions too,
  such as "are we being throttled" or "any errors"".
- `opsai-capacity-cost`: Bedrock spend, including a request to cut it or break it down, quota
  headroom figures and Provisioned Throughput. Its words: "understand or cut Amazon Bedrock
  spend", "quota headroom (per-minute, per-day or bedrock-mantle quotas), throttling capacity,
  token and quota alarms" and "idle, oversized or end-of-life Provisioned Throughput, or a request
  to delete or resize it".
- `bedrock-operation-review`: a Bedrock review against the AWS Well-Architected Framework. Its
  words: a "Comprehensive Amazon Bedrock review aligned with the AWS Well-Architected Framework
  and Bedrock best practices."
- `bedrock-adoption-readiness`: a production readiness assessment, including a request to check
  Bedrock quotas or sizing a new workload's quota before launch. Its words: "check my Bedrock
  quotas" and "prepare for Bedrock production deployment"; its list of when to use it names
  capacity planning.
- `aiml-access-diagnostics`: an InvokeModel or Converse `AccessDeniedException`. Its words: an
  "InvokeModel or Converse AccessDeniedException"; it refers "throttling or quota errors
  (ThrottlingException)" elsewhere.
- `aws-performance-efficiency-review`: slowness or a bottleneck across services. Its words:
  "whether slow model calls (Bedrock, SageMaker AI) are the model's fault or a quota".
- `agentcore-ops-review`: a review or audit of Amazon Bedrock AgentCore workloads. Its words: a
  request to "review, audit, or assess Amazon Bedrock AgentCore workloads".
- `agentcore-observability-setup`: AgentCore observability, tracing, metrics or logging. Its
  words: a request to "check, validate, audit, verify, fix, or set up AgentCore observability,
  tracing, metrics, or logging".
- `service-quota-check`: limits of other AWS services. It files an increase through its "Step 4a:
  Submit Quota Increase Request via API" only when 85% or more of the quota is in use.

## (i) Errors that are not this case

From the Capacity best practices page: "A 429 generally indicates a quota or rate problem, while a
capacity problem normally appears as a 503 or 529." "A 503 means the service temporarily lacks
capacity to handle the request." For a 529, "Treat it as a transient capacity error." The page
also says "Increasing your quota raises the limit, not your available capacity, so it will not stop
503 or 529 errors on its own."

The InvokeModel API reference gives `ModelNotReadyException` the HTTP status code 429: "The model
specified in the request is not ready to serve inference requests."

## (j) Cross-Region profiles, bedrock-runtime

Asked whether to switch from a geography-scoped profile to a global one, the Capacity best
practices page answers "A global profile gives the router more destinations for normal operation
when your data-residency requirements allow it." The Cross-Region inference page: "Choose Geographic
cross-Region inference when you have data residency requirements". Its SCP requirements: for a
geographic profile, allow all destination Regions in the profile; for a global profile, allow
"aws:RequestedRegion": "unspecified".

## (k) Requests per minute: separate entries and exceptions

On bedrock-runtime, the Capacity best practices page: "Token-per-minute and request-per-minute
quotas are separate entries, and some models have only one of the two. Many small requests can
exhaust an RPM quota while token consumption is still low."

On bedrock-runtime: the bedrock-runtime quotas page says RPM quotas on that endpoint are
model-specific, and names "Anthropic Claude Opus 4.7 and Claude Opus 4.8", as examples, as models
that "do not have an RPM quota and are governed solely by the token-based quotas". For a model it
does not name, the Service Quotas read in SKILL.md Step 2 shows whether the model has an RPM entry.

The Quotas for Amazon Bedrock page says, without naming an endpoint, that embedding models "are
throttled by requests per minute (RPM) rather than tokens per minute (TPM)."

## (l) Throttled well below a quota

The Capacity best practices page: "Throttled well below your quota: you are probably hitting a
different limit than the one you are watching. Check whether the request rate is exhausting an RPM
quota while token consumption stays low and whether a per-day token quota applies."

## (m) The increase each verdict calls for (the route rule) and the adjustable check, both endpoints

   - The lifecycle rule, on `bedrock-runtime` (SKILL.md Step 5, item 4), from the bedrock-runtime
     quotas page: "Before requesting a quota increase, verify that the model is not in a Legacy or
     Deprecated lifecycle status. Quota increases are not granted for models that are scheduled for
     retirement." It then says to "consider migrating to the successor model instead".
   - "On-demand per-model quotas are generally not adjustable, while the cross-Region, global
     cross-Region, and bedrock-mantle quotas generally are. Service Quotas shows whether a given
     quota is adjustable, so check that before planning around an increase." Read the entry of
     the quota to raise there (the SKILL.md Step 2 read, or ask the user to look there), and say
     in the answer what it shows or that it is still to check. The lifecycle check in SKILL.md
     Step 5, item 4 does not replace it.
   - The increase to name follows the verdict, on either endpoint (the route rule). For a verdict
     not settled, only the last line applies:
     - `max_tokens` (SKILL.md Step 3), or none explains it (the end of SKILL.md Step 4): none.
       SKILL.md Step 5, item 1 closes the gap, or build the escalation packet. If the user asks
       about an increase or for evidence for one, still give the token-quota line's increase last
       and say that the verdict does not call for it.
     - RPM: the model's RPM quota, never a tokens-per-minute quota. If the user asks about a
       tokens-per-minute increase, say that the verdict does not call for one.
     - A token quota, per minute or per day, reached by what the quota counts, not only by what
       `max_tokens` reserves: on `bedrock-runtime`, the Cross-Region InvokeModel tokens per minute
       quota for the model (the name rule in SKILL.md Step 5, item 4); on `bedrock-mantle`, the
       token quota reached.
     - The wrong quota entry: the line for the limit reached on the entry the client really uses.
     - Not settled: name the read that settles it. If the user asks about an increase or for
       evidence for one, give the token-quota line's increase last, and say that the verdict calls
       for it only if that read settles on a token quota. Otherwise give no tokens-per-minute
       increase to request, even with a token quota among the candidates, not as a last resort and
       not on the condition that the limit turns out to be a token quota; you may name the RPM quota
       for the RPM case.
