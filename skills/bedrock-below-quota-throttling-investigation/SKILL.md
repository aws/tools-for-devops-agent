---
name: bedrock-below-quota-throttling-investigation
description: "Use this skill when Amazon Bedrock throttles calls (ThrottlingException keeps firing) while token usage looks below its quota in EstimatedTPMQuotaUsage or a dashboard, when max_tokens is far above output length, or when a requests-per-minute or per-day quota, or a model with no RPM quota, may be the limit. Use it to find why, pick a fix among right-sizing max_tokens, prompt caching, cross-Region inference and a quota increase, or gather evidence for an increase request or support case. Not for: a live failure or slowdown with no below-quota question (opsai-incident-triage); a cut or breakdown of spend, quota headroom or Provisioned Throughput (opsai-capacity-cost); a Bedrock review or any part of one with no below-quota question; a readiness review or sizing a new workload's quota before launch (bedrock-adoption-readiness); other AWS services' limits (service-quota-check)."
metadata:
  version: "1.0.0"
  author: vgaglia-aws
  summary: "Works out why Amazon Bedrock throttles a workload whose token use looks below its quota, from what max_tokens reserves and the other limits, and ranks the cheapest fix."
  aws-devops-agent-skills.agent-types: "CHAT, INCIDENT_RCA"
  aws-devops-agent-skills.aws-services: "Amazon Bedrock, Amazon CloudWatch, AWS Service Quotas"
  aws-devops-agent-skills.technical-domains: "AI/ML, Operations"
---

# Bedrock Below-Quota Throttling Investigation

Answer one question: why does Amazon Bedrock return `ThrottlingException` while the workload's
measured token use looks below its quota, and which change stops it at the lowest cost?
Read-only and recommend-only: read CloudWatch metrics, Service Quotas values and a model's
lifecycle status, and change nothing. Most rules hold for one endpoint, `bedrock-runtime` or
`bedrock-mantle`; a rule that holds for one endpoint names it. When you need to name the page
behind a rule, read [the source map in REFERENCE.md, section (a)](references/REFERENCE.md).

## When to use, and when another skill fits

Use it when:
- `ThrottlingException` (HTTP 429) keeps firing while `EstimatedTPMQuotaUsage` or a dashboard
  shows tokens-per-minute headroom.
- `max_tokens` is set far above the real output length.
- A requests-per-minute or per-day quota, or a model with no RPM quota, may be the real limit.
- The user is choosing between right-sizing `max_tokens`, prompt caching, cross-Region inference
  and a quota increase, or needs evidence for an increase request or an AWS Support case.

A request with no below-quota throttling to explain is not for these steps. When you are not sure
which skill it belongs to, read
[each skill, when it fits and its own words, in REFERENCE.md, section (h)](references/REFERENCE.md).

## Workflow

- [ ] Step 1: Collect the inputs
- [ ] Step 2: Read the metrics and quotas
- [ ] Step 3: Work out what the quota sees
- [ ] Step 4: Check the other limits
- [ ] Step 5: Recommend the cheapest fix first
- [ ] Step 6: Report

If the endpoint is `bedrock-mantle`, read
[the bedrock-mantle rules in REFERENCE.md, section (g)](references/REFERENCE.md) before Step 2:
its metrics, quota entries and increase route differ from `bedrock-runtime`, and the steps below
give its rules only as pointers to it.

## Gotchas

This holds on `bedrock-runtime` (the `AWS/Bedrock` metrics). Before you quote AWS's words for
it, or say what `Invocations`, `InvocationClientErrors` or `InvocationThrottles` counts,
read
[the metric table in REFERENCE.md, section (d)](references/REFERENCE.md).
- `EstimatedTPMQuotaUsage` is an approximation that does not reflect the reservation-based token
  consumption that drives throttling decisions. Never use it as the only sign of quota use.

## Step 1: Collect the inputs

Read or ask for each item. Mark any item you could not get as not read.
1. The error type and HTTP status. This case is `ThrottlingException`; "Some runtime operations
   also use HTTP 429 for ModelNotReadyException." A `ModelNotReadyException` is not a quota case
   (section (i)), and a 503 or 529 is a capacity error, not a quota problem: hand either to
   `opsai-incident-triage`.
2. The endpoint (`bedrock-runtime` or `bedrock-mantle`), the Region, and the model ID or
   inference profile ID the client sends, from the error or the metrics in Step 2. Never
   construct an ID. When the client sends a profile ID, take the model ID from the model card
   (section (b)), or ask for it. InvokeModel,
   Converse, an `AWS/Bedrock` metric or a cross-Region profile each mean `bedrock-runtime`. With
   no signal at all, work the `bedrock-runtime` case, which AWS marks as recommended, say that you
   assumed it, and give the `bedrock-mantle` difference from section (g) in one line.
3. On `bedrock-runtime`, how the model is called: on demand in one Region, through a geographic
   cross-Region profile, or through a global profile. Each has its own quota entry (Step 4).
   Where the model card shows no In-Region support for the Region (section (b)), the client
   already calls a geographic or global profile.
4. The `max_tokens` value per request. No metric records it: read it from the caller's code or
   configuration, or ask. For `bedrock-runtime` the pages this skill cites give no figure for an
   unset `max_tokens`, so ask for the value the client sends. On `bedrock-mantle`, take what an unset
   value reserves from section (g).
5. Typical input and output tokens per request, and whether prompt caching is used.

## Step 2: Read the metrics and quotas

On `bedrock-runtime`, list the `ModelId` values in the `AWS/Bedrock` namespace with
`cloudwatch:ListMetrics`. Before you call `cloudwatch:GetMetricData`, read
[the metric table in REFERENCE.md, section (d)](references/REFERENCE.md), then read the eight
`AWS/Bedrock` metrics it lists (Sum, 60-second period) over the throttled minutes, by the reading
rules under the table. The Gotchas above apply to every figure. The token metrics are sums over
the period read: divide them by `Invocations` for per-request averages.

With `servicequotas:ListServiceQuotas` and `servicequotas:GetServiceQuota` for Amazon Bedrock,
read the applied value of the exact entry the caller uses and whether it is adjustable. On
`bedrock-runtime`, also read the model's RPM entry if it has one, Cross-Model Max Tokens Per Day
and the model's own per-day entry if it has one, each with whether it is adjustable. To match
an entry's name to the way the model is called, read
[the quota entry names in REFERENCE.md, section (e)](references/REFERENCE.md). On
`bedrock-runtime`, before recommending an increase, read the model's lifecycle status with
`bedrock:GetFoundationModel` (its field is in section (f)). If a
read is refused, ask the user for the value named in
[the read-or-ask table in REFERENCE.md, section (f)](references/REFERENCE.md), and say it was not
read.

## Step 3: Work out what the quota sees

On `bedrock-runtime`, work out two figures for each request: the start deduction (what it
reserves) and the end count (what it counts). Before you compute them, read
[the counting rules, burndown sentences, rate rule, metric formulas and worked examples in REFERENCE.md, section (c)](references/REFERENCE.md).
Use the user's numbers, or the Step 2 metrics with the per-request and per-minute formulas there.
Take the model's burndown rate by the rate rule in section (c).

On `bedrock-mantle`, work out the input check and the output count by the quota check in
section (g) instead.

When the reservation reaches the quota while the counted figure stays far below it, `max_tokens`
explains the throttling. Measured token use then looks low while requests are throttled.

## Step 4: Check the other limits

For throttling well below a quota, AWS names two checks: requests per minute and a per-day token
quota. When you quote it, read
[AWS's sentence in REFERENCE.md, section (l)](references/REFERENCE.md). The third, a
`max_tokens` value inflating the admission check (Step 3), is from the How tokens are counted page
(section (c)). Check each limit below:
1. Requests per minute. On `bedrock-runtime`, read
   [the RPM rules and exceptions in REFERENCE.md, section (k)](references/REFERENCE.md), then the
   RPM entry for the way the model is called. For a model with none, a missing RPM quota is
   expected, not a defect. Never recommend an RPM quota for such a model. On `bedrock-mantle`,
   rule RPM out by section (g).
2. The per-day quotas, on `bedrock-runtime`: Cross-Model Max Tokens Per Day, and the model's own
   per-day entry if it has one. Before you call a per-day quota the cause, ruled out or open, read
   their scope and the per-day sentence in
   [the per-day quotas paragraph of REFERENCE.md, section (e)](references/REFERENCE.md), then
   [the per-day ranking in STEP-RULES.md, section (a)](references/STEP-RULES.md).
3. The quota entry, on `bedrock-runtime`. On-demand calls, cross-Region profiles and global
   cross-Region profiles each have their own quota entries in Service Quotas, and so does
   latency-optimized inference (section (e)). Compare the entry for the exact way the
   model is called: an increase granted for one does not raise the others.
4. On `bedrock-mantle`, give the internal rate limiting rule of section (g); for a model with no
   quota entry, also say so and compare nothing.

If neither Step 3 nor Step 4 explains it: "Your quota is not a capacity guarantee. When demand
spikes, requests can be queued or temporarily rejected, even if you are far below your limit."
Build the escalation packet in Step 6.

## Step 5: Recommend the cheapest fix first

Settle the verdict (Step 6, part 1) before you name any increase: which quota the route rule in
REFERENCE.md, section (m) names, if any, depends on it. The order is by cost and effort, not an
AWS ranking. Stop at the first fix that closes the gap and say why the later ones are not needed;
a user who asks about an increase still gets the answer the route rule in REFERENCE.md, section
(m) gives.
1. Right-size `max_tokens` to the real output length plus a margin. On `bedrock-runtime`, "The
   max_tokens value is deducted from your quota at the beginning of each request"; how much a
   lower value frees is in section (c). On `bedrock-mantle`, set it when it is unset
   (section (g)).
2. Prompt caching for a shared prefix. On `bedrock-runtime`, cache reads are "not counted toward
   your quota", and cache writes are: `CacheWriteInputTokenCount` counts toward the TPM quota
   (section (d)). On `bedrock-mantle`, take how cache reads count from
   section (g). "Prompt
   prefixes should remain static between requests. Changes to a prompt prefix in subsequent
   requests result in cache misses." Caching leaves the `max_tokens` part of the reservation as
   it is.
3. Cross-Region inference, on `bedrock-runtime` only (section (g)). For a
   model called on demand in one Region, AWS charges no additional routing cost for it, and a
   profile is counted against its own quota entry, not the on-demand one. For a model already called
   through a profile (Step 1), this step is the choice between a geographic and a global profile,
   each with its own quota entry: compare against the entry for the profile the client calls. With
   data residency needs, keep the geographic profile, as AWS advises for data residency requirements
   (section (j)). Before recommending a move to a global profile, or when a service control policy
   may refuse a profile, read
   [the profile rules in REFERENCE.md, section (j)](references/REFERENCE.md).
4. A quota increase, last. Before recommending one:
   - On `bedrock-runtime`, before you name any increase, check the model's lifecycle status. For a
     Legacy model, read
     [the lifecycle rule in REFERENCE.md, section (m)](references/REFERENCE.md), say that no
     increase will be granted for it and why, and suggest its successor model; the rules below
     then apply to that model.
   - Before you name any increase, or when the user asks about one, read
     [which increase each verdict calls for (the route rule) and the adjustable check in REFERENCE.md, section (m)](references/REFERENCE.md),
     and apply both.
   - The name rule, on `bedrock-runtime`: wherever the answer names the route rule's token-quota
     increase (REFERENCE.md, section (m)), write
     "Cross-Region InvokeModel tokens per minute for ${model}" word for word, with the model's name
     for `${model}`. That is the name on the bedrock-runtime quotas page. Give the Service Quotas
     name and quota code you read after it, never in its place.
   - Whenever the answer names an increase, it keeps the checks of this item. Before you name
     one, or when the entry is not adjustable, read
     [both pages' lists and routes in REFERENCE.md, section (e)](references/REFERENCE.md).
   - On `bedrock-runtime`, "priority will be given to customers who generate traffic that consumes
     their existing quota allocation. Your request might be denied if you don't meet this
     condition."
   - On `bedrock-mantle`, give the approval condition of section (g).
   - Do not file it. The user files it: on `bedrock-runtime` through Service Quotas (for an entry
     that is not adjustable, through the limit increase form the AWS General Reference names), on
     `bedrock-mantle` by the route in section (g).
   On `bedrock-runtime`, Provisioned Throughput is for "capacity that is reserved rather than
   permitted"; its sizing and cost go to `opsai-capacity-cost`.

## Step 6: Report

Write the answer in four parts:
1. Verdict: the limit that explains the throttling (the `max_tokens` reservation, RPM, a token quota
   per minute or per day, the wrong quota entry), or that none does, with the rules Step 3 or Step 4
   gives for it. When a missing read leaves more than one limit open, name each candidate with its
   rules and the read that settles it; that verdict is not settled. On `bedrock-runtime`, give
   each of the three checks Step 4 opens with (requests per minute, `max_tokens`, a per-day token
   quota) its own line: the cause, ruled out and why, or still open with the read that settles it.
2. The numbers: reserved and counted per request and per minute, the burndown rate as the rate
   rule in section (c) gives it, the quota entry and applied value compared. On `bedrock-runtime`:
   - State the start and end rules of section (c) with cache-write tokens named in both, even with
     no prompt caching, and with both quotas the start rule names. With cache reads, say in words
     they are in neither the start deduction nor the end count.
   - Give `InvocationThrottles` as the count of throttled requests whenever you read it, also when
     it returns no data points.
   - With any burndown rate, state both burndown sentences of section (c) word for word. Give a
     rate from section (b) as the rate rule in section (c) says (a card you cannot read in full
     today does not make it unconfirmed).
   - With Cross-Model Max Tokens Per Day as the verdict or a candidate, state the per-day sentence
     of section (e).
3. The fixes in Step 5 order, the expected effect, and why the later ones are not needed. For a
   quota increase, give each check Step 5 puts before it, the adjustable check in Service Quotas
   among them. Give the increase the route rule in REFERENCE.md, section (m) names for that
   verdict, endpoint and what the user asks (or none where it names none), by the name rule in
   Step 5, item 4, and how the user files it.
4. What was not read or asked, and why.

Before you present it, check your own answer and fix what fails: recompute every figure from the
inputs you state; check that each rule you cite is for the endpoint in use; check that the quota
entry you compared is the one for the way the model is called; and check that no fix you
recommend is ruled out by Step 4 or Step 5 (an increase for a Legacy model, an RPM quota for a
model with none, a tokens-per-minute increase the route rule in REFERENCE.md, section (m) rules
out for the verdict, a global profile under a data residency need).

When nothing explains it, or the user is opening an AWS Support case, add the escalation packet.
For its fields, read
[the fields AWS asks a support case to include in STEP-RULES.md, section (b)](references/STEP-RULES.md).
List each field that section names on its own
line. Give its value where you read it or the user gave it. Otherwise write what goes in it and
ask the user for it (for example, the request IDs and UTC timestamps of a few throttled calls),
never a bare placeholder such as "to add". Then add the reserved and counted figures from Step 3
and the exact quota entry and value compared.
