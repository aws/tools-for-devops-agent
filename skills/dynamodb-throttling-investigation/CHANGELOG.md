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
  reads from an index, whose onset is per-second consumption above the table's or index's own warm
  throughput or, for a table, double its previous peak within 30 minutes of last reaching it, with
  throttles spread over many keys that stopped as the table or index scaled.
- When the token is `KEY_RANGE` or `ONDEMAND_RAMP` or a GSI partition key is suspected, and when asked
  to check, investigate or review, or when an incident is open, uses Contributor Insights reports for
  key-level evidence: the most throttled keys and, for GSI key skew, the GSI's most accessed keys.
  Reports the hot key as not determinable when Contributor Insights is off.
- For the account-level case, hands the filing to the user or `service-quota-check`. When asked to
  check, investigate or review, or when an incident is open, it first reads quota codes L-CF0CBE56
  and L-AB614373 (default 40,000 each), checks for a pending request and covers global table replica
  Regions.
- Gives the exact fix per ceiling (write sharding or a higher-cardinality partition key for one hot
  key, eventually consistent reads for hot reads, rate-limited scans and key-ordered writes for a
  rolling hot partition; capacity, auto scaling settings or on-demand; the GSI's own capacity or key,
  and fewer projected attributes when its projection is not `KEYS_ONLY`; `MaxReadRequestUnits` and
  `MaxWriteRequestUnits`, after confirming with the owner; the quota request; pre-warming with warm
  throughput or, for growth past double a table's previous peak, spreading it over at least 30
  minutes), plus false-signal rules, severity levels, a review mode before a peak event and an
  escalation packet, added to the report when a finding is High or Critical or the verdict is
  `INCONCLUSIVE`, and given in chat when asked what to put in a support case.
- Names its boundary with `dynamodb-data-health-inspection`, `dynamodb-latency`, `service-quota-check`,
  `aws-db-connectivity-pathtrace`, `aws-performance-efficiency-review` and
  `live-streaming-event-readiness-review`, and says to use it, not `service-quota-check`, for a
  DynamoDB throttle. A question asked in the same request about items near the 400 KB limit, whether
  TTL is deleting anything, unused indexes or latency is named for its skill and left to it; the
  throttle ceiling classification and its fix, item sizes in the read and write unit arithmetic and
  TTL deletes counted as replica writes stay here.
- Read-only, recommend-only and control-plane only: no item reads, no table, scaling, Contributor
  Insights or quota changes. `automation/iam-policy.json` lists the 20 read actions it uses, all
  inside the default agent policy.
- Evals: 21 functional cases in `evals/evals.json` (16 positives, 5 negatives).
