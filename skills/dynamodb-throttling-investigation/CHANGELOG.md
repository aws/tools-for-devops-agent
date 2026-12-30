# Changelog

All notable changes to the dynamodb-throttling-investigation skill are documented here.
This project adheres to Semantic Versioning.

## 1.0.0

Initial release.

- Classifies an Amazon DynamoDB throttle by the ceiling it hit and returns one verdict token per
  finding from a closed set: `KEY_RANGE`, `PROVISIONED`, `GSI_BACKPRESSURE`, `ONDEMAND_MAX`,
  `ACCOUNT_LIMIT`, `ONDEMAND_RAMP`, `INCONCLUSIVE` and `NOT_A_THROTTLE`. Every verdict, chat replies
  included, says whether a DynamoDB throughput quota increase applies; only `ACCOUNT_LIMIT` gets one,
  and for `INCONCLUSIVE` the answer is not known until the one check that would decide.
- Reads the `ThrottlingReasons` reason and resource ARN first and maps all 16 reasons to a token,
  matching on the reason name rather than the exception class or message. When asked to check,
  investigate or review, or when an incident is open, it also reads the table configuration and the
  eight cause-specific CloudWatch throttle metrics per table and per GSI, with the rules for GSI
  dimensions, empty series and the once-per-request `ThrottledRequests` count; without a reason, a
  nonzero cause-specific series decides the token. A described symptom is answered from the skill's
  own rules (Steps 1, 4 and 7), with the live check offered in one line.
- Recognises GSI back pressure from an `IndexWriteProvisionedThroughputExceeded` or
  `IndexWriteKeyRangeThroughputExceeded` reason on a base-table write (the index ARN in the exception
  names the GSI), explains auto scaling lag (two consecutive minutes above the target, to which its
  CloudWatch alarms can add up to a few minutes, then several minutes for `UpdateTable`; spikes more
  than a minute apart might not trigger it), and separates a hot or rolling partition (3,000 read
  units and 1,000 write units per second per partition) from on-demand ramp growth on a table or on
  reads from an index, on the conditions of rule 7 of section (n) in `references/RULES-AND-FIXES.md`.
- When the token is `KEY_RANGE` or `ONDEMAND_RAMP` or a GSI partition key is suspected, and when asked
  to check, investigate or review, or when an incident is open, uses Contributor Insights reports for
  key-level evidence: the most throttled keys and, for GSI key skew, the GSI's most accessed keys.
  Reports the hot key as not determinable when Contributor Insights is off. For one dominant key it
  never offers a pre-warm as the fix. In the both-readings cases of section (o) of
  `references/RULES-AND-FIXES.md`, on a table, on reads from an index and on an on-demand GSI's
  writes, it names the two readings that fit, with the check that decides between them and each
  reading's fix.
- For the table-level quota case (`ACCOUNT_LIMIT`; L-CF0CBE56 for reads, L-AB614373 for writes,
  default 40,000 each), hands the filing to the user or `service-quota-check`. When asked to check,
  investigate or review, or when an incident is open, it first reads both quota codes, checks for a
  pending request and covers global table replica Regions.
- Gives the exact fix per ceiling (listed per token in the Key Capabilities table of `README.md`).
  It states that a DynamoDB throughput quota is raised first, as a prerequisite of a change and not
  a fix of the throttle, only when a fix or a requested change it writes out sets provisioned
  capacity or warm throughput to a known value (the full condition is in section (j) of
  `references/RULES-AND-FIXES.md`), for example a table raised from 2,000 to 50,000 WCU with the
  table-level write throughput limit (L-AB614373) at its 40,000 default; with no value, it states
  no quota prerequisite. A provisioned change with a value also gets a check of the Region's provisioned
  total against the account-level provisioned quota (L-34F6A552 for reads, L-34F8CCC8 for writes)
  before it is applied.
  It also gives false-signal rules, severity levels, a review mode before a peak event and an
  escalation packet for AWS Support, added on the conditions of the "Escalation packet and the
  inconclusive path" section of `SKILL.md`.
- Names its boundary with `dynamodb-data-health-inspection`, `dynamodb-latency`, `service-quota-check`,
  `aws-db-connectivity-pathtrace`, `aws-performance-efficiency-review`,
  `live-streaming-event-readiness-review` and `serverless-operation-review`, and says to use it, not
  `service-quota-check`, for a DynamoDB throttle. A question asked in the same request about items
  near the 400 KB limit, whether
  TTL is deleting anything, unused indexes or latency is named for its skill and left to it; the
  throttle ceiling classification and its fix, item sizes in the read and write unit arithmetic and
  TTL deletes counted as replica writes stay here.
- Read-only, recommend-only and control-plane only: no table, scaling, Contributor Insights or quota
  changes, and no item reads (Contributor Insights reports can show partition and sort key values).
  `automation/iam-policy.json` lists the 20 read actions it uses, all inside the default agent policy.
- Evals: 25 functional cases in `evals/evals.json` (20 positives, 5 negatives) with 89 assertions.
  The results under `evals/` ran on the skill files of this release. Structure passed 12 of 12
  checks, and best-practices 17 of 17 in each of its 3 iterations. All 135 functional runs
  completed (3 iterations). With the skill, the agent loaded it in 56 of the 60 positive runs (33 of
  the 33 that started in a normal agent context and 23 of the 27 that started in a reduced one),
  passed 256 of 267 judged assertion checks and met the expected output in 59 of 60 runs. Without
  the skill, it passed 112 of 250 judged checks (17 more were not graded because the run ended with
  no final response) and met the expected output in 38 of 60. None of the 15 negative runs loaded
  the skill. 68 of the 135 runs started in a reduced agent context.
