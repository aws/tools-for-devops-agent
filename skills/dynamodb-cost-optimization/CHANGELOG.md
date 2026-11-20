# Changelog

## [1.0.0] - 2026-11-19

### Added

- Initial release.
- Spend attribution by usage type from Cost Explorer, and by table from CloudWatch metrics and Pricing API prices, with a reconciliation gap.
- Capacity-mode fit (on-demand vs provisioned plus auto scaling), using the break-even computed from current prices and the AWS-published guidance.
- Reserved capacity sizing in the order switch mode, observe, then commit, and Database Savings Plans as an alternative. The two are never counted for the same workload.
- Standard vs Standard-IA table class break-even.
- Global Tables low-read replicas and PITR on cold tables, flagged for review and never removed automatically.
- Idle tables, unused GSIs, overlapping and stale backups, auto scaling configuration, on-demand maximum throughput, TTL, GSI projection, Contributor Insights, and Kinesis streaming checks.
- Throttling, hot-partition, and latency guardrails that downgrade risky savings to "needs review".
- Severity-ranked report artifact with confidence levels and "could not evaluate" reason codes.
