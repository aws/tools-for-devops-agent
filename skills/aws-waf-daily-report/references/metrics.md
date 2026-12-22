# AWS/WAFV2 metrics for 24-hour reports

## Source of truth

Use CloudWatch namespace `AWS/WAFV2` with `GetMetricData`.

Common metrics:

- `AllowedRequests`
- `BlockedRequests`
- `CountedRequests`
- `CaptchaRequests`
- `ChallengeRequests`

## Dimensions

- `WebACL` — Web ACL metric name from visibility config
- `Region` — `CloudFront` for global/CloudFront Web ACLs, otherwise the AWS region name
- `Rule` — `ALL` for totals, or a specific rule metric name

## Guidance

1. Prefer hourly periods across a 24-hour window.
2. Compare blocked versus allowed ratios and call out sharp spikes.
3. Break out top blocking rules when metric names are known.
4. Empty series are not automatically zero traffic — verify enablement and associations first.
