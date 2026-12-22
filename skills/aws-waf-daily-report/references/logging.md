# WAFv2 logging checks

## Why it matters

Metrics show volume. Logging is required for request-level forensics across a full day because sampled requests expire after about three hours.

## CloudWatch Logs destination rules

- Log group names must start with `aws-waf-logs-`.
- Create the log group in the same account and region as the Web ACL.
- Enabling logging is separate from enabling metrics.

## Checklist

1. Is logging enabled on the Web ACL?
2. Does the destination exist and match `aws-waf-logs-*` when using CloudWatch Logs?
3. Call out logging gaps as an observability risk in both report sections.
