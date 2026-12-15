# Changelog

## 1.0.0 (2026-10-27)

- Initial contribution to aws/tools-for-devops-agent: CloudFront Investigation for Media Delivery (MediaPackage v1 and v2 origins).
- Locates the distribution by ID or MediaPackage egress domain, reads AWS/CloudFront metrics in us-east-1 as percentages, attributes every elevated error rate as CDN-side or origin-surfaced against MediaPackage egress metrics, inspects cache behaviors and cache-key hygiene for the manifest versus segment split, Origin Shield placement, origin protocol and SNI, distribution-side origin auth (OAC on v2, CDNIdentifier origin header on v1), and standard logging v2 access logs.
- The origin's auth verdict (CDNAuthorizationStatusDetails, endpoint policy, secret) routes to aws-mediapackage-investigate; ad insertion to aws-mediatailor-investigate; CDN cost to aws-media-cost-optimize.
- Read-only diagnostics throughout; write operations are surfaced as customer recommendations only.
- Shaped to the AWS Ops Agent (formerly AWS DevOps Agent) skill-eval best practices: a step checklist the agent copies and ticks, a self-check before findings are presented, and the metric, status and field tables relocated to references/lookup-tables.md so they load only with the step that uses them.
- Maintainer review: no inline IAM policy any more; every read the skill runs is in AIDevOpsAgentAccessPolicy v16, and the template parameter stays only to keep the skill list complete. README prerequisites updated.
- Final review: whether additional metrics are enabled is decided with `get-monitoring-subscription` (`RealtimeMetricsSubscriptionStatus`, or `NoSuchMonitoringSubscription` for not enabled) instead of `list-metrics --recently-active PT3H`, which hid metrics for any incident window more than three hours old and recorded a wrong configuration; `list-metrics` now runs without the recency filter, and a window that starts before the subscription was turned on is reported as a partial DATA GAP. `cloudfront:GetMonitoringSubscription` is in `AIDevOpsAgentAccessPolicy`, so no IAM change.
