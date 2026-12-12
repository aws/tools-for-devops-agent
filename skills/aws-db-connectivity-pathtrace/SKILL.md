---
name: aws-db-connectivity-pathtrace
description: "Run a live hop-by-hop trace of the network path from a failing client to an Amazon RDS, Aurora, DocumentDB, or DynamoDB endpoint and name the break point. Use this skill instead of answering from general connectivity knowledge whenever a user reports a database connection problem: connection timeout, connection refused, cannot connect, TLS or certificate verify failures, DNS resolution failures, cross-VPC or cross-account network paths, RDS Proxy issues (pinning, target group, four-rule SG shape), server-rejected sessions where an engine error code proves the network good (ERROR 1040, MySQL Access denied, SQLSTATE 53300 or 28P01, DocumentDB auth errors), connection-limit exhaustion and storms, RDS and Aurora IAM database authentication failures, and reader-endpoint DNS caching. A DynamoDB AccessDeniedException goes to dynamodb-access-denied-investigation. Also runs a proactive review mode with recommended alarms. Reactive break-point diagnosis, not a posture audit. Control-plane, read-only, recommend-only."
metadata:
  version: "1.0.0"
  author: vgaglia-aws
  summary: "Traces the network path from a failing client to an RDS, Aurora, DocumentDB or DynamoDB endpoint and names the blocking hop and its fix. Read-only, recommend-only."
  aws-devops-agent-skills.agent-types: "CHAT, INCIDENT_RCA"
  aws-devops-agent-skills.aws-services: "Amazon RDS, Amazon Aurora, Amazon DocumentDB, Amazon DynamoDB, Amazon VPC"
  aws-devops-agent-skills.technical-domains: "Databases, Networking"
---

# aws-db-connectivity-pathtrace

Trace the full network path from a failing client to an Amazon RDS, Aurora,
DocumentDB, or DynamoDB endpoint, hop by hop, and name the exact hop that breaks
the connection along with the specific fix. **Control-plane, read-only,
recommend-only: this skill diagnoses and recommends. It never executes a write.**

## When to Use

Invoke this skill when the user reports any of:

- "I can't connect to my RDS / Aurora / DocumentDB database", "connection
  timeout", "connection refused", "the client just hangs".
- A verbatim engine error: `ERROR 1040 Too many connections`, `ERROR 1045
  Access denied`, SQLSTATE `53300` / `28P01`, DocumentDB AuthenticationFailed
  (the server-rejected class where the network path is already proven good).
- Connections through **RDS Proxy** failing or exhausting while direct
  connections work (pinning, target-group state, the four-rule SG shape).
- RDS and Aurora IAM database authentication failures (a login with an IAM
  authentication token), including the roughly 15-minute periodic pattern of
  token expiry.
- "TLS / SSL handshake failed", "certificate verify failed", "server does not
  support SSL".
- "DNS resolution failed", "unknown host", "the endpoint won't resolve", and
  "we added readers and nothing improved" (reader-endpoint caching).
- "It worked from EC2 but not from Lambda / on-premises / another VPC / another
  account", "cross-VPC" or "cross-account" network paths to a database.
- "My app can't reach DynamoDB from inside the VPC" (VPC endpoint path).
- A proactive database connectivity review with no incident (`review` mode):
  posture, subnet-group coverage, certificate currency, connection headroom,
  endpoint hygiene, recommended alarms.

Do NOT use this skill to modify anything. Every fix is a recommendation the user
applies themselves. When the user asks you to apply a fix, or asks whether you
can, answer that this trace only recommends: give the precise fix for them to
apply (the resource id, the rule or setting and the exact change) and do not
apply it or offer to, with or without approval. Creating or starting a VPC
Reachability Analyzer analysis is a write, so this skill recommends running it
and only READS an existing analysis.

Do NOT use this skill for a proactive database security-posture review
(exposure, `0.0.0.0/0` on the DB port, public accessibility, encryption at rest,
IAM or Secrets Manager authentication, audit logging, backup retention): route
it to a database security-posture skill. This skill answers only "why can this
one client not connect": it reports an over-permissive rule only as LOW
hygiene, and may name `PubliclyAccessible=true` as the required fix.

Do NOT use this skill for a DynamoDB authorization failure. A DynamoDB
`AccessDeniedException` goes to `dynamodb-access-denied-investigation`,
including a cross-account one and one that names a VPC endpoint policy. This
skill keeps the network path to a DynamoDB endpoint (the Step 3 walk, such as
a connection timeout from inside a VPC), and the engine login errors and IAM
database authentication failures listed under When to Use.

Do NOT use this skill to read traffic evidence. VPC Flow Logs, packet captures
(tcpdump, Wireshark, tshark), the question of whether a security group or a
network ACL rejected real traffic, and connection failures to a destination other than an RDS, Aurora,
DocumentDB, or DynamoDB endpoint belong to `network-log-analyzer`: hand off to
it when it's available. This skill reads configuration from the control plane,
starting from the driver error and the database endpoint, and hands off from
the walk when a hop stays UNKNOWN and only traffic evidence can settle it
(Step 4).

**Relationship to aws-vpc-dns-investigation:** that skill covers VPC DNS
resolver rules, private hosted zones, Route 53 Resolver forwarding,
NXDOMAIN and SERVFAIL from an instance, and endpoints that resolve to public
addresses when a private address was expected. This skill's hop (f) covers VPC
DNS attributes (`enableDnsSupport`, `enableDnsHostnames`), endpoint choice
(cluster vs instance, reader vs writer), and client-side DNS caching. Use
`aws-vpc-dns-investigation` for DNS control-plane issues; use this skill for
database connectivity.

## Inputs

Gather these up front. Ask for any that are missing rather than guessing:

- `db_endpoint` (required; discovered when not provided, see Step 1): the DB
  endpoint DNS name the client uses, or the DB instance / cluster identifier.
- `engine` (optional): rds-mysql, aurora-mysql, rds-postgres, aurora-postgres,
  rds-mariadb, rds-sqlserver, rds-oracle, docdb, or dynamodb. Inferred from the
  describe call when omitted.
- `client` (required; discovered when not provided, see Step 1): where the
  connection originates. One of an ENI id,
  instance id, subnet id, source IP/CIDR, a Lambda function (its VPC config), or
  "on-premises" (with the VPN / Direct Connect path).
- `region` / `account` (optional): default to the caller
  (`aws sts get-caller-identity`). For cross-account, state which account owns
  the DB and which owns the client.

## Outputs

- An ordered hop-by-hop trace with a PASS / FAIL / UNKNOWN verdict per hop.
- The first blocking hop, its severity, and the exact, specific fix.
- A shareable Markdown report artifact:
  `db-connectivity-trace-<endpoint>-<YYYY-MM-DD>.md`.

## Reference map

The hop conditions, lookup tables and fix templates live in one file. Load only
the section the current step needs:

- Load [references/REFERENCE.md](references/REFERENCE.md) section (0) Error-string and errno index when the user has the verbatim client error (Step 1).
- Load [references/REFERENCE.md](references/REFERENCE.md) section "Symptom -> most-likely hop" when only a coarse symptom is known (Step 1).
- Load [references/REFERENCE.md](references/REFERENCE.md) section (a) when the status is not `available`, the port differs from the engine default, or a client AZ may be outside the subnet group (Step 2).
- Load [references/REFERENCE.md](references/REFERENCE.md) section (a2) when the error carries an engine error code or SQLSTATE, and for every authentication or connection-limit finding (Step 3, hop 0).
- Load [references/REFERENCE.md](references/REFERENCE.md) section (b2) when the client connects through an RDS Proxy endpoint (Step 3, hop 0b).
- Load [references/REFERENCE.md](references/REFERENCE.md) sections (b) to (h) for the exact MUST conditions of the hop being judged (Step 3).
- Load [references/REFERENCE.md](references/REFERENCE.md) section "Known false signals" before any hop gets a FAIL verdict (Step 3).
- Load [references/REFERENCE.md](references/REFERENCE.md) section "Fix templates" when writing the fix for the break point (Step 4).
- Load [references/REFERENCE.md](references/REFERENCE.md) section "UNKNOWN verdict" and section (i) when no control-plane hop is conclusively blocking (Step 4).
- Load [references/REFERENCE.md](references/REFERENCE.md) section "Traffic evidence: hand off to network-log-analyzer" before a handoff for flow logs, packet captures or REJECT records (Step 4).
- Load [references/REFERENCE.md](references/REFERENCE.md) section "Data-plane extension" when a live TLS handshake test is recommended (Step 3, hop 7).
- Load [references/REFERENCE.md](references/REFERENCE.md) section "Severity definitions" when the level of the break point is not clear from Severity Definitions below.
- Load [references/REFERENCE.md](references/REFERENCE.md) section "Review mode checklist" in `review` mode (Step 1).
- Load [references/REFERENCE.md](references/REFERENCE.md) section "Reference Links" when the user asks for the AWS documentation behind a finding.
- Load [assets/report-template.md](assets/report-template.md) when writing the Step 5 report file; fill every section or mark it "not available".
- Load [assets/sample-db-context.json](assets/sample-db-context.json) only when the user attaches a pre-collected context or asks for a worked example: it shows the context fields and a finished trace for a missing security-group rule.

## Workflow

Work through this checklist in order; each step depends on the one before it.

- [ ] Step 1: Identify the endpoint, engine, client, and mode. When: a user reports a database connection failure or asks for a connectivity review. Output: the endpoint and its kind, the engine, the client identity, the verbatim error, the mode and the intake answers.
- [ ] Step 2: Resolve the DB target (describe APIs). When: the endpoint is known. Output: port, status, security groups, subnets, CA identifier, proxy state, connection posture and the events in the window.
- [ ] Step 3: Walk the network path hop by hop. When: the target is resolved and, for RDS, Aurora or DocumentDB, the state pre-check (REFERENCE.md section (a)) does not stop the walk. Output: a verdict per hop, the first blocking hop and its severity.
- [ ] Step 4: Produce the specific fix for the break point. When: a hop is FAIL or UNKNOWN. Output: the exact recommend-only fix, or the check that resolves an UNKNOWN hop.
- [ ] Step 5: Validate, then deliver the report. When: Steps 1 to 4 are done. Output: `db-connectivity-trace-<endpoint>-<YYYY-MM-DD>.md`, with no change applied.

### Step 1: Identify the endpoint, engine, client, and mode

0. Mode: `incident` (default) or `review`. In `review` mode skip the symptom
   intake, discover every RDS/Aurora/DocumentDB target with the describe APIs,
   and run the Review mode checklist instead of the hop walk; emit the
   recommended alarms block in the report.
1. Resolve the caller and region: `aws sts get-caller-identity` (read-only).
   Confirm the account owns the DB; if the client is in a different account,
   note both account ids. Read the PARTITION from the caller ARN and check
   every ARN reported later against it.
2. Capture the exact `db_endpoint` string the client uses, and whether it is a
   DB endpoint or an **RDS Proxy endpoint** (distinguishable by name). A proxy
   in the path inverts the security-group verdict (hop 0b). A wrong or stale
   endpoint (writer vs reader, instance vs cluster, an old endpoint after a
   restore/rename) is a common root cause and is checked in Step 3, hop 5.
3. Identify the client precisely: ENI id, subnet id, private IP, security
   group(s), and whether it is in-VPC (EC2/ECS/Lambda-in-VPC), in a peered VPC,
   reached over transit gateway, or on-premises via VPN / Direct Connect. For an
   internet client, capture its public source CIDR. Record the driver and its
   version: several failures in the error index are driver-compatibility
   failures with no server-side cause.
   For a Lambda client, the first-check list is the Lambda's OWN subnets' route
   tables, security groups, and NACLs, even when the same database works from
   EC2: the Lambda's network identity is its VPC config, not its host's.
4. Capture the VERBATIM client error text first and route on the error-string
   index, section (0). **If the error carries an engine error code or
   SQLSTATE, the network path is already proven good**: mark hops 1-6 (sections
   (b)-(f) and (h)) PASS-by-inference and branch to hop (a2).
   Otherwise the coarse symptom narrows the hop: a **timeout** points at SG /
   NACL / route / subnet reachability; **connection refused** points at wrong
   port / instance not listening / wrong endpoint / connection limits; a
   **TLS** error points at hop 7; a **DNS** error points at hop 5 (Step 3).
5. Intake for the escalation packet (asked up front, echoed in the report):
   when did it start (sudden points at a deployment, managed event, parameter
   change, or certificate rotation; gradual points at a leak or growth);
   consistent or intermittent (hard misconfiguration vs quota/timeout/race);
   blast radius (all clients points server-side; one client points at that
   client's network identity or credentials); writer, reader, or both (both
   suggests shared network/auth; writer-only suggests failover or write path;
   reader-only suggests DNS caching or reader scaling); connection method and
   driver version; what changed (deploy, parameter group, resize, VPC or route
   change, certificate rotation, engine patch).

If the user has not supplied the endpoint or the client identifiers, DISCOVER
them with the same read-only describe APIs the trace already uses rather than
stopping to ask: enumerate `rds:DescribeDBClusters` and
`rds:DescribeDBInstances` (filtered by any engine the user named, for example
aurora-mysql or docdb) to find candidate targets, and for a Lambda client read
the function's VPC configuration (`lambda:GetFunctionConfiguration`,
enumerating with `lambda:ListFunctions` when the function is unnamed) to
obtain its subnets and security groups. Present the candidates for
confirmation when several plausibly match. Only ask the user for what cannot
be enumerated from the control plane (the exact client-side error text, or an
on-premises source CIDR), and never guess a value you can neither discover nor
confirm.

### Step 2: Resolve the DB target (describe APIs)

Use the engine's describe API to get the ground-truth network placement. All
read-only:

- RDS / Aurora: `rds describe-db-instances` and `rds describe-db-clusters`.
  Capture: `Endpoint.Address`, `Endpoint.Port`, `DBInstanceStatus`,
  the cluster's own `DBCluster.Status`, `PubliclyAccessible`,
  `VpcSecurityGroups` (the DB SG ids), `DBSubnetGroup.Subnets` (subnet ids +
  AZs), `DBSubnetGroup.VpcId`, and `CACertificateIdentifier`. For a cluster,
  capture the writer and reader endpoints separately.
- DocumentDB: `docdb describe-db-clusters` and `docdb describe-db-instances`
  (cluster endpoint, port 27017 default, VPC SGs, subnet group).
- DynamoDB: there is no instance; access from inside a VPC is via a **gateway
  VPC endpoint** (or interface endpoint for some cases). Resolve the endpoint
  and its route-table / policy in Step 3 (hop 6) and Step 4.

Record the DB port. If the client is using a non-default port, flag it and
compare against the resolved `Endpoint.Port`. Engine default ports are in
section (a).

Additional Step 2 reads (all read-only):

- **State GATE:** for an instance, gate on `DBInstanceStatus`; for an Aurora or
  DocumentDB cluster, gate on the cluster's own `DBCluster.Status` from
  `describe-db-clusters` AND on each member instance's `DBInstanceStatus`, since
  a cluster can report `available` while the member serving the endpoint cannot.
  Check the status against the status table for the resource: the RDS DB instance
  status table, the Aurora DB cluster status table, or the Amazon DocumentDB cluster
  and instance status tables. If the table describes the resource as being created
  ("inaccessible while it is being created"), being deleted, failed, stopped, or
  unable to access its KMS key (`inaccessible-encryption-credentials`), report the
  state as the break point and mark network hops NOT EVALUATED. If the status is
  `storage-optimization` or `storage-initialization` (RDS and Aurora only), the walk
  continues. For `backing-up`, `modifying`, or any other status the table does not
  describe either way, report the status as read and walk the hops with no claim
  about whether the database can serve connections.
- When a proxy is in the path: `rds describe-db-proxies`,
  `rds describe-db-proxy-targets` (target group state is the fastest single
  read: `UNAVAILABLE` puts the break on the proxy-to-DB leg, for example a
  missing `secretsmanager:GetSecretValue` grant on the proxy's role),
  `rds describe-db-proxy-endpoints`.
- Certificates: `rds describe-certificates` (validity windows) and
  `PendingModifiedValues` alongside `CACertificateIdentifier` in one query; a
  pending CA change is a scheduled future break worth reporting days early.
- Connection posture: `DatabaseConnections` (`AWS/RDS`) against the EFFECTIVE
  connection ceiling, this instance's own `max_connections`: its parameter
  group value (`rds describe-db-parameters`, or `describe-db-cluster-parameters`
  for a cluster parameter group), or the engine default for its instance class
  when the parameter is left at the default (see hop (a2)).
- Managed events: `rds describe-events` for the incident window, correlated
  against onset BEFORE any hop gets a FAIL (false signal 3). Failover, reboot,
  scaling, patching and maintenance drop sessions by design (an Aurora failover
  to an Aurora Replica typically restores service in under 60 seconds, often
  under 30); when one matches the onset, the finding is the client's missing
  reconnect with exponential backoff and jitter, not a hop.

### Step 3: Walk the network path hop by hop

Evaluate the hops in the order below and assign a verdict to each. Stop-and-flag
the **first** hop that blocks; continue collecting the rest for completeness.
The exact MUST conditions of each hop are in sections (b) to (h).

**Short-circuit rule (check FIRST):** if the evidence matches an entry in the
Known false signals section (SG/NACL blamed for VPC DNS, the shared link-local
packet budget, a managed event in the window, a write against a reader,
on-premises TLS interception, Aurora blocked-hosts advice, an EBS burst-budget
stall), report "expected behavior / out of scope" with the matching remedy
instead of assigning FAIL verdicts to hops.

0. **Server-rejected session (hop a2).** When the client holds a
   server-generated error code or SQLSTATE, the network is proven good: branch
   to the authentication or connection-limit class in section (a2) and skip
   hops 1-6 as PASS-by-inference. Connection limits: name the branch, since each has its own
   remedy: the global ceiling, where `DatabaseConnections` reaches this instance's own
   `max_connections` (Step 2); a per-role or per-database connection limit, where raising
   `max_connections` does nothing; reserved slots, where the master user can still connect through the slots
   reserved for `rds_superuser` to investigate and terminate sessions, so the customer is not
   locked out; or a storm, churn or leak. Parameter names per engine version are in (a2).
   Auth: the grant host-pattern (MySQL
   matches the most specific host first, so `'app'@'10.0.%'` shadows
   `'app'@'%'`; the customer-run `SELECT CURRENT_USER(), USER();` shows the
   grant that matched); IAM token lifetime, clock skew, a token for the wrong Region or endpoint,
   the `DbiResourceId` ARN, `rds_iam` and partition mismatch are the other branches in (a2).
0b. **RDS Proxy hop (b2)** when a proxy is in the path: same-VPC placement,
   the FOUR security-group rules (client->proxy and proxy->DB legs), Secrets
   Manager grant, target-group state, pinning and stale-pool behaviors.
1. **Security groups (stateful).** DB SG inbound must allow the client's SG id
   or CIDR on the DB port. The client SG egress must allow outbound to the DB SG
   / CIDR on the DB port.
2. **Network ACLs (stateless).** Return traffic is not automatic on a NACL: the
   DB subnet NACL must allow the DB port inbound AND the ephemeral return range
   outbound, and the client subnet NACL the mirror. Ranges in section (c).
3. **Route tables.** The client subnet route table must have a route to the DB
   subnet (local within one VPC, else a peering / transit-gateway route), and
   the DB subnet route table must route back.
4. **Subnet placement / PubliclyAccessible.** An internet-based client needs the
   DB `PubliclyAccessible=true`, in a subnet whose route table has a default
   route to an internet gateway (recommend it; setting it is a write). An in-VPC
   client needs matching/peered VPC placement.
5. **DNS resolution.** The VPC must have `enableDnsSupport` and, for public
   endpoints, `enableDnsHostnames`; the endpoint must be the correct one and any
   private hosted zone must resolve it.
6. **VPC endpoints (DynamoDB / cross-service).** For DynamoDB-in-VPC, a gateway
   endpoint must exist, be associated with the client's route table, and its
   endpoint policy must allow the action.
7. **TLS.** The client's CA bundle must match the DB's `CACertificateIdentifier`: an
   `rds-ca-rsa2048-g1` server cert needs the current Amazon RDS global CA bundle (in commercial
   Regions, `global-bundle.pem` from `truststore.pki.rds.amazonaws.com`, or a Region bundle);
   DocumentDB uses the same files; its driver settings and driver-version floors are in
   section (g). RDS for Oracle takes TLS on the separate port of the SSL option in its option
   group, and an Oracle wallet imports only the first certificate of a bundle file, so split the
   bundle and add each certificate. Confirming the negotiated chain needs the data plane:
   a **live TLS handshake test** through a separate MCP server (the data-plane
   extension), which this skill recommends and does not run.

Assign the first blocking hop a severity from Severity Definitions at the end of this file.

### Step 4: Produce the specific fix for the break point

For the first blocking hop, output the precise fix, not a generic pointer: the
resource id, the rule or setting and the exact change, as a recommendation the
user applies. Load the Fix templates section for the hop that failed. The
security-group template shows the form:

- **SG inbound missing (no proxy in path):** "DB SG `sg-DB` has no inbound rule
  allowing `sg-CLIENT` (or the client CIDR) on port `5432`. Add an inbound
  rule: source `sg-CLIENT`, protocol TCP, port `5432`." (Recommendation only.)
  **With a proxy in the path this template is WRONG:** the DB SG must allow the
  PROXY's SG, and the client-to-proxy leg needs its own pair - four rules
  total, per hop (b2). And a proxy can never be publicly accessible, so the
  PubliclyAccessible template is invalid on a proxy path.

For a server-rejected session, name the class (hop 0), not a network fix.

If NO control-plane hop is conclusively blocking, FIRST work the UNKNOWN verdict
list (client firewall, intermediary idle timeout, source-address rewriting,
client-side timeouts, packet size, application crashes, client crypto policy):
each entry names the specific check that resolves it. Only then RECOMMEND the
user run VPC Reachability Analyzer between the client ENI and the DB ENI (a
human, opt-in write), and READ the result via `DescribeNetworkInsightsPaths`
and `DescribeNetworkInsightsAnalyses` (the only two Reachability Analyzer calls
this skill makes, both read-only) to interpret the returned `ExplanationCode`.
Do not create or start the analysis: this skill never calls
`create-network-insights-path` or `start-network-insights-analysis`. When
reporting these steps, name the APIs verbatim so the read-only claim is
auditable.

If a hop is still UNKNOWN after that and only traffic evidence can settle it
(whether real packets were dropped, and whether a security group or a network
ACL rejected them), hand off to
`network-log-analyzer` when it's available. Pass it the symptom, the two
endpoints (IP, port, protocol), and the UTC time window, which it asks for
before it runs any query. Do not query flow logs from this skill.

### Step 5: Validate, then deliver the report

Write the report as `db-connectivity-trace-<endpoint>-<YYYY-MM-DD>.md` from the
report template, using the endpoint host label (first DNS segment) with dots
as hyphens. Its header states in bold that the report is **read-only and
recommend-only**. Every FAIL or UNKNOWN hop in the report must end with a
**"Fix:"** line carrying the specific recommend-only remedy (or, for UNKNOWN,
the specific check that would resolve it): identifying a break without naming
its fix is an incomplete diagnosis. In `review` mode the report instead
carries the Review mode checklist findings and the recommended alarms block.

Section 5 of every report is the **escalation-readiness packet**, framed as
"what AWS Support will ask for if you open a case": Region, account, and
partition; database identifier plus cluster or instance ARN; engine and version;
the exact endpoint string and which kind of endpoint it is; client descriptor
(ENI or instance id, subnet, private address, security groups, and path type:
in-VPC, peered, transit gateway, VPN/Direct Connect, or internet); a UTC time
window with the timezone stated, first and most recent occurrence; the VERBATIM
client error including any code or SQLSTATE, and the operation attempted;
investigation performed and what it ruled out, hop by hop, with resource ids
read; relevant metrics for the window (`DatabaseConnections` vs the effective
ceiling, `CPUUtilization`, `FreeableMemory`, login-failure and
aborted-connection counters where the class calls for them); database events in
the window (`rds describe-events`); effective connection and timeout parameter
values bearing on the class; `CACertificateIdentifier` plus
`PendingModifiedValues`; whether reconnect with exponential backoff and jitter
is implemented; and whether the customer consents to AWS reviewing database
engine and error logs, since an escalation stalls without it.

Before delivering, check the draft report:

- [ ] Every hop has one verdict, the first FAIL is the break point, and its severity matches Severity Definitions.
- [ ] Every FAIL or UNKNOWN hop ends with a Fix: line, and no fix is stated as applied.
- [ ] A managed event or known false signal that matches the onset is reported as expected behavior, not as a hop FAIL.
- [ ] Every API the report says this skill called is a read, and every ARN uses the caller's partition.

If a check fails, correct the report before delivering it.

## Severity Definitions

Give the first blocking hop one severity and state the evidence for it.
CRITICAL: a single misconfiguration fully blocks all connectivity (missing SG
inbound, no route, DB in the wrong VPC, wrong endpoint, the connection ceiling
reached with active rejections). HIGH: this client path is blocked while others
may work, or the next scale-out breaks it (a NACL return-traffic gap, a missing
peering or transit gateway route, a missing DynamoDB gateway endpoint). MEDIUM:
an intermittent or partial failure, or a TLS trust mismatch. LOW: sub-optimal
but not blocking, such as an overly broad SG (hygiene only). UNKNOWN: the
control plane cannot decide (Step 4). The typical hops and the action for each
level are in the reference's Severity definitions section.
