# Changelog

## 1.1.0 — 2026-12-15

- Fix: the example flow-log query grouped NAT Gateway ENI records by `dstaddr`. On that interface, download bytes are logged with the NAT Gateway's own private IP and then the inside IP as `dstaddr`, so download-heavy traffic showed up mostly as private addresses. Queries now keep one pair of legs per flow: the translated inside legs when the format has `pkt-srcaddr`, `pkt-dstaddr`, and `flow-direction`, or the outside legs with the default format. Default-format runs say the logs can't say which instance sent each flow. Added Hard Rule 15 and rewrote Hard Rule 7.
- Default-format queries use every NAT Gateway private IP and every VPC CIDR.
- Queries are limited to the NAT Gateway ENI's log stream.
- Added regional NAT Gateway handling: filter on `resource-id`, keep the inside legs, and sum the per-zone CloudWatch metrics.
- Added result-limit handling (one query per hour on busy gateways) and a coverage check against the NAT Gateway's CloudWatch bytes for the same window.
- Added the own-CloudFront check (`references/cloudfront-own-distribution.md`): Anycast static IP lists or a DNS lookup the customer runs, and the options for workloads reaching their own CDN.
- The enable-flow-logs recommendation now includes the packet fields.

## 1.0.0 — 2026-10-19

Initial release.

- Locates the NAT Gateway's flow logs (ENI, subnet, or VPC level) and reads them by destination: CloudWatch Logs Insights, an existing Athena table over S3, or a user-supplied summary. Covers missing flow logs, log formats without required fields, and missing opt-in S3/Athena permissions.
- Picks the analysis window from the user's period or 14 days of NAT Gateway CloudWatch byte metrics, and states the window used.
- Categorizes NAT Gateway destinations into AWS service, customer-owned public IP, RFC1918-initiated, and third-party/CDN, using ip-ranges.amazonaws.com and the S3/DynamoDB managed prefix lists (local region first, then other regions), and checks the account's own Elastic IPs before labeling anything third-party. AWS traffic without a dedicated service code is labeled "AWS (service unidentified)"; only S3 and DynamoDB are attributed to the byte.
- Checks Gateway Endpoint route-table coverage and cross-region S3, Interface Endpoint usage (private DNS, VPC DNS attributes, AZ coverage, CloudTrail confirmation, the ECR image-pull pattern), and peering bypassed via public IPs.
- Gates any Cross-Region S3 Interface Endpoint recommendation on a CopyObject/UploadPartCopy check.
- 14 hard rules for non-obvious NAT Gateway and endpoint behaviors.
- Read-only: reports GB and percent only. No dollar figures, estimates, or per-GB prices, even when asked or when the account's rates are available; gives the formula and inputs instead. No mutating calls.
