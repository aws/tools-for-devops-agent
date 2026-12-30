# aws-db-connectivity-pathtrace

A read-only AWS Ops Agent (formerly AWS DevOps Agent) Skill that traces the complete network path from a
failing client to an Amazon RDS, Aurora, DocumentDB, or DynamoDB endpoint, hop
by hop, and names the exact break point with a specific fix. Built to the Agent
Skills specification (agentskills.io).

## What it does

Given a database endpoint and a failing client, it:

1. Identifies the DB endpoint/engine and the client (ENI, subnet, IP, or
   on-premises) and gathers inputs.
2. Resolves the DB target via the RDS / DocumentDB describe APIs (endpoint,
   port, VPC, subnets, security groups, PubliclyAccessible, CA certificate).
3. Walks the network path hop by hop - security groups (stateful), network ACLs
   (stateless / ephemeral return traffic), route tables, subnet placement and
   PubliclyAccessible, DNS attributes and endpoint correctness, VPC endpoints
   (DynamoDB), and TLS - and assigns a severity to the first blocking hop.
4. Produces the specific fix for that break point (not a generic pointer).
5. Writes a shareable Markdown report
   `db-connectivity-trace-<endpoint>-<YYYY-MM-DD>.md` from
   `assets/report-template.md` and checks it before delivering it.

Engines covered: Aurora (MySQL / PostgreSQL), RDS (MySQL, PostgreSQL, MariaDB,
SQL Server, Oracle), Amazon DocumentDB, and DynamoDB (VPC endpoint access).

Addresses the recurring patterns: VPC/SG/NACL/route blocking a database
connection, DNS resolution failures, TLS handshake errors, and cross-VPC /
cross-account connectivity issues.

## When it triggers

Reports like "I can't connect to my RDS database / connection timeout /
connection refused", "TLS handshake failed", "DNS won't resolve the endpoint",
"works from EC2 but not from Lambda / on-premises / another VPC / another
account", or "my app can't reach DynamoDB from inside the VPC". The nine
negative cases in `evals/evals.json` (`neg-01` to `neg-09`) are prompts it must
not trigger on.

## Relationship to other skills

- **aws-vpc-dns-investigation**: covers VPC DNS resolver rules, private hosted
  zones, Route 53 Resolver forwarding, NXDOMAIN and SERVFAIL from an instance,
  and endpoints that resolve to public addresses when a private address was
  expected. This skill's hop (f) covers VPC DNS attributes (`enableDnsSupport`,
  `enableDnsHostnames`), endpoint choice (cluster vs instance, reader vs writer),
  and client-side DNS caching. Use `aws-vpc-dns-investigation` for DNS
  control-plane issues; use this skill for database connectivity.
- **dynamodb-access-denied-investigation**: covers a DynamoDB
  `AccessDeniedException`, including a cross-account one and one that names a
  VPC endpoint policy. This skill covers the network path to a DynamoDB
  endpoint, such as a connection timeout from inside a VPC, and keeps the
  engine login errors and IAM database authentication failures that SKILL.md
  lists under When to Use. Use `dynamodb-access-denied-investigation` for a
  DynamoDB authorization failure; use this skill for database connectivity.

## Inputs

- `db_endpoint` (required) - the endpoint DNS name or DB instance/cluster id.
- `engine` (optional) - inferred from the describe call when omitted.
- `client` (required) - ENI id, instance id, subnet id, source IP/CIDR, a
  Lambda VPC config, or "on-premises".
- `region` / `account` (optional) - default to the caller; state both for
  cross-account.

## Outputs

- An ordered hop-by-hop trace with a PASS / FAIL / UNKNOWN verdict per hop.
- The first blocking hop, its severity, and the exact fix.
- A Markdown report artifact
  `db-connectivity-trace-<endpoint>-<YYYY-MM-DD>.md`.

## Control-plane APIs and CloudWatch metrics used (all read-only)

- EC2: `DescribeSecurityGroups`, `DescribeSecurityGroupRules`,
  `DescribeNetworkAcls`, `DescribeRouteTables`, `DescribeSubnets`,
  `DescribeVpcs`, `DescribeVpcAttribute` (enableDnsSupport /
  enableDnsHostnames), `DescribeVpcEndpoints`, `DescribePrefixLists` (the
  service prefix list's `cidrSet`, the CIDRs network ACL rules need),
  `DescribeManagedPrefixLists` (the DynamoDB prefix-list id and its metadata
  for a security-group rule),
  `DescribeVpcPeeringConnections`, `DescribeTransitGatewayAttachments`,
  `DescribeInternetGateways`, `DescribeNetworkInterfaces`, `DescribeInstances`.
- RDS: `DescribeDBInstances`, `DescribeDBClusters`, `DescribeDBProxies`,
  `DescribeDBProxyTargets`, `DescribeDBProxyEndpoints`,
  `DescribeCertificates`, `DescribeEvents`, `DescribeDBParameters`,
  `DescribeDBClusterParameters` (the parameter group's `max_connections`
  setting: a number when the customer set one, the engine's default formula
  when it is left at the default; a Step 2 connection posture read for the
  hop (a2) check).
- DocumentDB: `DescribeDBClusters`, `DescribeDBInstances`.
- Lambda: `ListFunctions`, `GetFunctionConfiguration` (a Lambda client's VPC
  configuration).
- Route 53: `ListHostedZones`, `ListResourceRecordSets`, `GetHostedZone`
  (private hosted zones).
- CloudWatch (metrics only): `GetMetricData`, `GetMetricStatistics`
  (`DatabaseConnections` and the other `AWS/RDS` metrics the skill names).
- VPC Reachability Analyzer (READ only): `DescribeNetworkInsightsPaths`,
  `DescribeNetworkInsightsAnalyses` (interpret an existing analysis).
- STS: `GetCallerIdentity`.

## Files

- `SKILL.md` - the skill definition (frontmatter + step-by-step body).
- `references/REFERENCE.md` - the ordered hop-by-hop decision tree, engine
  default ports, the Step 4 fix templates, the severity definitions,
  symptom-to-hop triage, the handoff to `network-log-analyzer` for traffic
  evidence, and the live TLS test interface.
- `assets/report-template.md` - the skeleton of the Step 5 report.
- `assets/sample-db-context.json` - a sample context with a finished trace;
  the smoke-test eval carries it inline in its prompt.
- `evals/evals.json` - the smoke test, the knowledge-recall evals and the nine
  negative trigger cases, in the official AWS Ops Agent skill-eval schema.
- `CHANGELOG.md` - version history.

## Prerequisites

- **IAM permissions:** most reads are covered by the `AIDevOpsAgentAccessPolicy`
  managed policy; the exact least-privilege action list this skill calls ships in
  `automation/iam-policy.json` (apply per `automation/README.md`).
- **AWS resources:** A database endpoint (Amazon RDS, Aurora, DocumentDB, or DynamoDB) and the failing client (EC2 instance or Lambda function) in reachable account scope.
- **Agent:** AWS Ops Agent with the skill uploaded to your Agent Space
  (Chat tasks and Incident RCA agent types).

## How to Use This Skill

Describe the failure or the review you want in natural language. You do not need
to name the skill. Pasting an error message verbatim gives the best result.

### Chat

```
"I can't connect to my RDS PostgreSQL database, the client just times out."
"Aurora MySQL connection refused from my EC2 app server."
"Getting a TLS handshake / certificate verify failed error connecting to Aurora."
```

### Incident RCA

```
"The app lost its Aurora connection at 03:15 and recovered at 03:40 - which hop was blocking?"
"Correlate these connection timeouts to DocumentDB with any security group or route table change"
```

## Packaging and Upload

1. Create the archive from inside the skill directory so `SKILL.md` sits at the
   top level of the zip:

   ```bash
   cd skills/aws-db-connectivity-pathtrace
   zip -rD ../aws-db-connectivity-pathtrace.zip . \
     -x './README.md' './CHANGELOG.md' './.skilleval.yaml' './evals/*' './automation/*'
   ```

   The archive must contain `SKILL.md` at the root plus `references/` and
   `assets/`. Verify with `unzip -l ../aws-db-connectivity-pathtrace.zip`.

   > Do not zip the parent directory. Running `zip -r` from `skills/` wraps
   > every file in a `aws-db-connectivity-pathtrace/` prefix; the upload still succeeds and the
   > skill activates, but reference files are retrieved by their manifest path
   > (`references/REFERENCE.md`), which no longer matches the stored path. Every
   > reference read then fails with `Failed to get skill resource` and the skill
   > runs on `SKILL.md` alone, with no error surfaced at upload time.

2. In the AWS Ops Agent web app, open the **Knowledge** page and choose the
   **Skills** tab, then **Add skill** -> **Upload skill** and drop the zip
   (max 6 MB).
3. Select the agent types **Chat tasks** and **Incident RCA**.
4. For CI/CD, the Asset API manages the same upload programmatically; see
   "Managing a skill end-to-end" in the AWS Ops Agent User Guide.

The `automation/iam-policy.json` template (excluded from the zip) is applied to
the connected-account role separately; see `automation/README.md`.

## Disclaimer

This skill is sample code, not intended for production use without additional
review and testing. Users should validate in a non-production environment first.


- **Read-only.** This skill only reads control-plane data and CloudWatch
  metrics. It performs no mutations.
- **Recommend-only.** It names the break point and the exact fix, but it does
  not modify security groups, NACLs, routes, DNS, or the DB, and it does not
  create or start a VPC Reachability Analyzer analysis (that is a write - it is
  recommended for a human to run opt-in, and this skill only reads the result).
- **Traffic evidence is handed off.** VPC Flow Logs and packet captures belong to
  the `network-log-analyzer` skill. This skill hands off to it when the user
  brings that evidence, and from the walk when a hop stays UNKNOWN and only
  traffic evidence can settle it. It never queries flow logs.
- **The live TLS test is separate.** A live TLS handshake test is data-plane,
  needs a separate MCP server, and is documented in `references/REFERENCE.md`,
  not built here.
- **Verify at runtime.** Port defaults, CA identifiers, and quota-like values
  change; the skill resolves live values via the describe APIs. The reference
  table is a snapshot verified 2026-09-02.
