# Step rules

This file holds two rules that `SKILL.md` points to: the per-day ranking, from Step 4, item 2, and
the fields of a support case, from Step 6.

## (a) Step 4, item 2: the per-day ranking, bedrock-runtime

- By the scope of Cross-Model Max Tokens Per Day in REFERENCE.md, section (e), when throttling
  starts later in the day and hits several teams or models at once, while each model's per-minute
  use looks below its quota, make it the first candidate until a read settles the verdict. That
  ranking is a reading of the scopes, not an AWS rule.
- Do not rank it lower for the size of its applied value alone. Name the day's token use as the
  read that settles it.

## (b) Step 6: the fields of a support case

Source: the Support escalation item of the
[Capacity best practices](https://docs.aws.amazon.com/bedrock/latest/userguide/scaling-throughput-best-practices.html)
page, read on 2026-12-12. REFERENCE.md, section (a) lists the skill's sources.

AWS asks a case to "include the endpoint, Region, model or inference profile ID with its version,
HTTP status and API error type, request IDs, UTC timestamps, observed error rate, token rate,
request rate, concurrency, and your scaling timeline."
