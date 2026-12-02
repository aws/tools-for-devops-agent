# Changelog

## 1.0.0

Initial release.

- Traces the network path from a failing client to an Amazon RDS, Aurora,
  DocumentDB or DynamoDB endpoint, hop by hop, and names the first blocking hop
  with a severity (CRITICAL, HIGH, MEDIUM, LOW or UNKNOWN) and a specific fix.
  Engines: Aurora (MySQL and PostgreSQL), RDS (MySQL, PostgreSQL, MariaDB, SQL
  Server and Oracle), Amazon DocumentDB, and DynamoDB through VPC endpoints.
- Control-plane, read-only and recommend-only. It changes no security group,
  network ACL, route, DNS setting or database, and it never creates or starts a
  VPC Reachability Analyzer analysis: it recommends one and reads the result
  with `DescribeNetworkInsightsPaths` and `DescribeNetworkInsightsAnalyses`.
- Scope: why one client cannot connect. A database security-posture review
  belongs to another skill, and an over-permissive rule is reported only as LOW
  hygiene.
- Routes first on the verbatim client error, with an index of MySQL errors,
  PostgreSQL SQLSTATEs and DocumentDB client errors. A server-generated error
  code proves the network path good, so the walk goes straight to the
  authentication and connection-limit checks.
- Discovers the endpoint and the client with the same describe APIs when the
  user has not named them, and asks only for what the control plane cannot
  provide, such as the exact error text or an on-premises source CIDR.
- Stops at a state check when the database is not `available`, and matches
  managed events (failover, reboot, scaling, patching, maintenance) against the
  onset before any hop gets a FAIL verdict.
- Hops, in order: server-rejected sessions (grant host pattern, IAM database
  authentication, connection-limit branches), RDS Proxy (the four
  security-group rules, the Secrets Manager grant, target-group state,
  pinning), security groups, network ACLs and the ephemeral return range,
  route tables, subnet placement and `PubliclyAccessible`, DNS and endpoint
  choice (including reader-endpoint caching), VPC endpoints, and TLS (the CA
  bundle for the `CACertificateIdentifier`, the RDS for Oracle SSL option port
  and wallet).
- Checks known false signals before a FAIL verdict, works through a list of
  causes outside the control plane when no hop is conclusively blocking, and
  hands traffic evidence (flow logs, packet captures) to
  `network-log-analyzer`. A live TLS handshake test is documented as a
  data-plane extension and not built.
- Review mode: a proactive connectivity review that discovers every RDS,
  Aurora and DocumentDB target and adds a recommended alarms block.
- Writes a Markdown report, `db-connectivity-trace-<endpoint>-<YYYY-MM-DD>.md`,
  from `assets/report-template.md`, with an escalation-readiness packet, and
  checks the draft before delivering it.
- `automation/iam-policy.json`: a read-only policy template with the 32
  actions the skill calls.
- Evals: 25 cases in `evals/evals.json` (16 that should trigger the skill and 9
  that should not, 74 assertions), and the skill evaluation tool's structure,
  best-practices and functional results under `evals/`.
