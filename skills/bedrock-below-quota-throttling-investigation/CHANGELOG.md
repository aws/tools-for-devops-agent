# Changelog

All notable changes to the bedrock-below-quota-throttling-investigation skill are documented here.
This project adheres to Semantic Versioning.

## 1.0.0

Initial release.

- Works out why Amazon Bedrock throttles a workload whose token use looks below its quota. On
  bedrock-runtime: what each request reserves when it starts (input tokens plus cache-write tokens
  plus `max_tokens`) and what it counts when it ends (the same input plus output tokens times the
  model's output burndown rate). On bedrock-mantle: input tokens plus `max_tokens` (or the
  model-specific maximum when it is not set) against the input quota, and output against the
  output quota.
- Checks the other limits for throttling well below a quota: on bedrock-runtime, requests per
  minute, the per-day quotas and whether the quota compared is the entry for the way the model is
  called; on bedrock-mantle, whether the model has a published quota at all.
- Ranks fixes by cost and effort (right-size `max_tokens`, prompt caching, cross-Region
  inference or the choice of profile on bedrock-runtime only, a quota increase last) and checks the conditions AWS sets
  before an increase, including which quota, if any, to request for each verdict on either
  endpoint and, on bedrock-runtime, the lifecycle check that rules one out for a Legacy model.
- Builds the evidence AWS asks for in a support case.
- Reads CloudWatch metrics, Service Quotas values and the model's lifecycle status; changes
  nothing. `automation/iam-policy.json` lists the five read actions.
