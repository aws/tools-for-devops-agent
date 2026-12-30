# aws-db-connectivity-pathtrace - Reference

The hop-by-hop decision tree for tracing a client-to-database network path. Walk
the hops **in order**; the first hop that fails a MUST condition is the break
point. All checks use control-plane, read-only APIs. Defaults verified against
live AWS documentation on 2026-09-02; always confirm applied values at runtime.
The "Fix templates" and "Severity definitions" sections, after (i), hold the
Step 4 fix templates and the full severity table that SKILL.md summarizes.

---

## (0) Error-string and errno index (FIRST triage action)

Enter from the verbatim error string the customer already has; it usually names
the hop directly. Route on this BEFORE the coarse symptom buckets.

MySQL and Aurora MySQL, client-visible:

| Error | Meaning | Hop |
|---|---|---|
| `ERROR 2003 (HY000) ... (110)` ETIMEDOUT | packets dropped in the path | (b) then (c) then (d) then (e) |
| `ERROR 2003 (HY000) ... (111)` ECONNREFUSED | TCP RST: nothing listening, wrong port, or instance not available | (a) |
| `ERROR 2003 ... (113)` EHOSTUNREACH | no route to host | (d) |
| errno `104` ECONNRESET | reset mid-session by a network device or a managed event | see Known false signals, entry 3 |
| `ERROR 2013 ... at 'reading initial communication packet'` | TCP completed, MySQL handshake did not | (g) or (a2) |
| `ERROR 1040 (HY000): Too many connections` | connection-limit gate, not a network hop | (a2) connection limits |
| `ERROR 1045 (28000): Access denied for user` | credentials or grant host pattern | (a2) auth |
| `ERROR 1130: Host ... is not allowed to connect` | no grant matches the source IP | (a2) auth |
| `ERROR 2026 (HY000): SSL connection error` | TLS handshake or trust-chain failure | (g) |
| `ERROR 3159 (HY000): Connections using insecure transport are prohibited while --require_secure_transport=ON` | `require_secure_transport=ON` with a non-TLS client; on Aurora MySQL a cluster parameter, default ON in 8.4 and OFF in 2 and 3 | (g) |

PostgreSQL and Aurora PostgreSQL, by SQLSTATE:

| SQLSTATE | Message | What it proves |
|---|---|---|
| `53300` | `sorry, too many clients already` | network path is fine; `max_connections` reached |
| `53300` | `remaining connection slots are reserved for non-replication superuser connections` | all non-reserved slots consumed |
| `53300` | `too many connections for role "x"` / `for database "x"` | a per-role or per-database `CONNECTION LIMIT`, not the global one |
| `28000` | `role "x" does not exist` / `is not permitted to log in` (NOLOGIN) | authenticated path reached the server |
| `28P01` | `password authentication failed` | same |
| `53200` | `out of memory` at connect time | fork failure under a connection storm |
| `57P03` | `the database system is starting up` / `in recovery mode` / `is shutting down` | transient managed state, retry with backoff |
| n/a | `no pg_hba.conf entry for host ..., SSL off` (or `..., no encryption`) | FIRST check `rds.force_ssl=1` with a non-SSL client: default 1 on RDS PostgreSQL 15+ and Aurora PostgreSQL 17+, and a major-version upgrade flips it. Remedy: client sets `sslmode=require` or stricter. Secondary: the FIPS EMS mismatch in (g) |

DocumentDB, client-visible: server error `18` AuthenticationFailed, `11`
UserNotFound, `13` Unauthorized (all hop a2); `SSLHandshakeFailed` and
`unable to get local issuer certificate` (hop g);
`Timed out ... while waiting for a server that matches` and
`server selection error ... Type: Unknown` (hops b through e);
`reports maximum wire version 7, but this version of the driver requires at
least 8` (driver compatibility, not a network hop);
`Auth mechanism SCRAM-SHA-1 is not supported in FIPS mode` (client crypto
policy, see hop g).

**The free discriminator:** a client that received a server-generated error
carrying an engine error code or SQLSTATE has PROVEN the network path. A packet
dropped at a security group, NACL, route, or subnet boundary cannot produce
`ERROR 1045`, SQLSTATE `28P01`, or DocumentDB code `18`. When such an error is
present, mark hops (b) through (f) and (h) PASS-by-inference and branch
directly to hop (a2).

---

## (a) DB target resolution and engine default ports

Resolve the target first so every later hop knows the VPC, subnets, SGs, and
port to test.

- RDS / Aurora: `rds describe-db-instances`, `rds describe-db-clusters`. Pull
  `Endpoint.Address`, `Endpoint.Port`, `PubliclyAccessible`, `VpcSecurityGroups`,
  `DBSubnetGroup` (subnets + `VpcId`), `CACertificateIdentifier`. For clusters,
  the **writer** and **reader** endpoints differ; a client hitting the reader
  for a write, or a stale instance endpoint after failover, presents as a
  connect failure that is really an endpoint-choice problem.
- DocumentDB: `docdb describe-db-clusters`, `docdb describe-db-instances`.
- DynamoDB: no instance; in-VPC access is via a VPC endpoint (hop h).

Engine default ports (compare against the port the client actually uses):

| Engine | Default port |
|---|---|
| MySQL / Aurora MySQL / MariaDB | 3306 |
| PostgreSQL / Aurora PostgreSQL | 5432 |
| Microsoft SQL Server | 1433 |
| Oracle | 1521 |
| Amazon DocumentDB | 27017 |
| DynamoDB (HTTPS API via endpoint) | 443 |

A **connection refused** usually means the port is reachable but nothing is
listening there (wrong port, wrong endpoint, or DB not in `available` status). A
**timeout** means packets are being dropped at a network hop (b-h).

**State pre-check (GATE before walking hops).** For an instance, gate on
`DBInstanceStatus`; for an Aurora or DocumentDB cluster, gate on the cluster's
own `DBCluster.Status` from `describe-db-clusters` AND on each member instance's
`DBInstanceStatus`, since a cluster can report `available` while the member
serving the endpoint cannot. Check the status against the status table for the
resource: the RDS DB instance status table, the Aurora DB cluster status table, or
the Amazon DocumentDB cluster and instance status tables ("Monitoring an Amazon
DocumentDB cluster's status" and "Monitoring an Amazon DocumentDB instance's
status"). If the table describes the resource as being created ("inaccessible
while it is being created"), being deleted, failed, stopped, or unable to access
its KMS key (inaccessible-encryption-credentials), report the state as the break
point and mark network hops NOT EVALUATED. If the status is `storage-optimization`
or `storage-initialization` (RDS and Aurora only; the DocumentDB tables list
neither), the walk continues. For `backing-up`, `modifying`, or
any other status the table does not describe either way, report the status as
read and walk the hops with no claim about whether the database can serve
connections. Never name a status the table calls available as the break point.
Two states get special handling:

- **`incompatible-network`**: the database might still be accessible at the
  database level but you cannot modify or reboot it. Commonly triggered by
  modifying the DB instance class, modifying the DB instance to use Multi-AZ DB
  cluster deployment, replacing a host because of a maintenance event, launching a
  replacement DB instance, restoring from a snapshot backup, or starting a DB
  instance that was stopped. Resolution options: (1) run
  `start-db-instance` command (may cause downtime; does not resolve for RDS for
  SQL Server), (2) if `start-db-instance` is unsuccessful or the instance moves
  back to the incompatible-network state, Recent events lists the failed check
  (INTERNAL RESOURCE, DNS, ENI, GATEWAY, IP, SECURITY GROUP, SUBNET, VPC): fix
  that cause, (3) if automated backups are enabled: stop write traffic and
  restore using point-in-time recovery, (4) if automated backups are not enabled:
  create a new instance and migrate data using AWS DMS or the engine's native
  backup/restore tool, (5) if this does not resolve the issue, contact AWS
  Support. This skill reports these options; it does not run them.
- **KMS key disabled or pending deletion** fails all operations; the remedy is
  enabling the key or cancelling deletion, not a network change. Check key state
  with `kms describe-key`; if read is denied, ask the user. DocumentDB
  specifics: its KMS service principal is `rds.amazonaws.com`, not
  `docdb.amazonaws.com` (the `kms:ViaService` condition follows the same form),
  and `kms:CreateGrant` is the permission most often missing. A restrictive KMS
  VPC endpoint policy that does not allow that principal produces the same
  denial.

Also compare `DBSubnetGroup.Subnets` Availability Zones against the client's
AZs: "connects from one AZ and not another" is subnet-group coverage or
per-subnet NACL/route differences.

## (a2) Server-rejected sessions: authentication and connection limits

TCP and TLS completed; the server rejected the session. The network trace is
already proven good (see the discriminator in section 0). Branches:

**Authentication class:**

- **Grant host-pattern mismatch (MySQL).** Grants match
  most-specific-host-first, so `'app_user'@'10.0.%'` shadows `'app_user'@'%'`.
  A client that moved subnets after a VPC change now matches a different grant,
  possibly with a different password. Customer-run confirmation:
  `SELECT CURRENT_USER(), USER();` from the failing host shows the grant that
  actually matched versus the identity presented.
- **IAM database authentication.** Tokens live 15 minutes, so failures cluster
  on a roughly 15-minute period (`LoginFailures` spikes). Causes to check: the
  application caching a token past its lifetime; clock skew between client and
  STS (skew beyond a few minutes invalidates the token); a token generated for
  the wrong Region or endpoint; an IAM policy whose `rds-db:connect` resource
  ARN does not match
  `arn:<partition>:rds-db:<region>:<account>:dbuser:<DbiResourceId>/<db-username>`
  (it is the `DbiResourceId`, NOT the instance identifier); on PostgreSQL, the
  role missing `rds_iam`. IAM auth requires TLS, so an IAM failure and a
  trust-chain failure can be the same defect.
- **Partition-mismatched ARNs.** In a non-commercial partition, a policy copied
  from a commercial account keeps `arn:aws:` and silently matches nothing. Read
  the partition from the caller's own `sts get-caller-identity` ARN and check
  every ARN reported.

**Connection-limit class** (the most common non-network cause of "the client
just hangs" or "connection refused", and fully self-service):

Read `DatabaseConnections` (`AWS/RDS`) against the EFFECTIVE ceiling: this
instance's own `max_connections`, which is its parameter group value, or the
engine default for its instance class when the parameter is left at the
default. That default differs by engine and is derived from the instance
class memory, so report the customer-run value, which is authoritative:
`SHOW VARIABLES LIKE 'max_connections';` on MySQL, `SHOW max_connections;` on
PostgreSQL.

- **Global ceiling reached.** `DatabaseConnections` at the ceiling plus
  `ERROR 1040` or SQLSTATE `53300`. Immediate: raise `max_connections` (dynamic
  on MySQL and Aurora MySQL, no reboot; on PostgreSQL and Aurora PostgreSQL it
  is set only at server start, so the change needs a reboot and therefore a
  maintenance decision, not an immediate fix), with the caveat that overriding
  far above the memory-derived default trades connection slots for memory
  pressure and OOM restarts. Durable: pooling.
- **Per-role or per-database limit.** PostgreSQL `too many connections for
  role`/`for database` points at `ALTER ROLE ... CONNECTION LIMIT` or
  `ALTER DATABASE ... CONNECTION LIMIT`. Raising `max_connections` does nothing
  here.
- **Reserved slots.** `remaining connection slots are reserved ...` means the
  free slots are held by `superuser_reserved_connections` and, on RDS/Aurora,
  `rds.rds_superuser_reserved_connections` (PostgreSQL 15 and earlier; from 16,
  `reserved_connections`, whose slots `rds_superuser` can use through its
  `pg_use_reserved_connections` membership). Corollary: the master user, which
  has `rds_superuser`, can still connect through the slots reserved for that
  role to investigate and terminate sessions, so the customer is not locked
  out. Customers cannot connect with the PostgreSQL superuser account.
- **Connection storm.** Application tier auto-scales, each instance carries its
  own pool, connections grow multiplicatively and arrive together. Neither
  engine has admission control. Remedy: a connection proxy absorbs the storm
  (RDS Proxy, or PgBouncer/ProxySQL self-managed), smaller per-instance pools,
  queueing and circuit-breaking in the application tier.
- **Connection churn** (distinct from a storm; often misread as network). Very
  high authentication-attempt rates push system CPU into fork/teardown, latency
  degrades, new connections time out while the network is healthy. Remedy is
  pooling; verification is the auth-attempt rate falling and system CPU
  normalizing.
- **Connection leak.** Connected count grows monotonically without matching
  query activity; many idle sessions with large age; `DatabaseConnections`
  trending up over days with flat traffic. Remedy is an application fix, plus a
  lower idle timeout as containment.

Severity: at/above ceiling with active rejections = CRITICAL. Sustained above
roughly 80 percent of the ceiling with no pooling = HIGH (the next scale-out
breaks it). A leak with headroom remaining = MEDIUM.

## (b) Security groups (STATEFUL)

Security groups are stateful: if a request is allowed out, the response is
allowed back automatically. Two conditions MUST both hold:

1. **DB SG inbound** allows the client on the DB port. The inbound rule source
   must be the client's SG id (preferred) OR a CIDR that contains the client IP.
   Check every SG in the DB's `VpcSecurityGroups`.
2. **Client SG egress** allows outbound to the DB on the DB port. Default SG
   egress is "all traffic," but locked-down clients often restrict egress.

Read: `ec2 describe-security-groups`, `ec2 describe-security-group-rules`
(group by `GroupId`, split `IsEgress` true/false). Common break: inbound rule
references a different SG, an old CIDR, or the wrong port (3306 vs 5432).

Cross-VPC note: whether a rule may reference a security group ID across a
peering connection depends on account and Region scoping. Do not assert a
verdict from the reference alone; report a cross-VPC SG reference as a specific
item to confirm against the current VPC peering security-groups documentation.

## (b2) RDS Proxy in the path (INVERTS the security-group verdict)

Ask in Step 1 whether the client connects to the DB endpoint or a proxy
endpoint (distinguishable by name). With a proxy present, the DB SG must allow
inbound from the PROXY's SG, not the client's: the plain hop-(b) finding "DB SG
has no inbound rule allowing the client SG" is a correct observation with the
WRONG conclusion, and following it opens an unnecessary rule while the real
break stays in place.

Reads (all read-only): `rds describe-db-proxies`,
`rds describe-db-proxy-targets`, `rds describe-db-proxy-endpoints`.

Conditions:

- Proxy in the SAME VPC as the DB, with subnet-group overlap.
- FOUR SG rules, not two: client SG egress allows the DB port to the proxy SG;
  proxy SG inbound allows the client on the DB port; proxy SG egress allows the
  DB port to the DB SG; DB SG inbound allows the proxy SG.
- **A proxy can never be publicly accessible, even when the database is.** The
  "set PubliclyAccessible for an internet client" fix is INVALID on a proxy
  path; the answer is moving the client into the VPC or reaching it over
  VPN/Direct Connect.
- Credentials come from Secrets Manager: the proxy's IAM role needs
  `secretsmanager:GetSecretValue` on the secret ARN (partition-correct), or
  end-to-end IAM auth. A missing grant presents as an UNAVAILABLE target group,
  not a network failure.
- Target group state is the fastest single read: UNAVAILABLE localizes the
  break to the proxy-to-DB leg and rules out client-to-proxy entirely.
- Engine support: RDS Proxy does not support RDS for Db2 or RDS for Oracle;
  Region/engine availability is a published matrix, check it.

Proxy behaviors that present as connectivity faults and are not:

- **Pinning.** Session-state changes (session variables, named prepared
  statements, temp tables, advisory locks, `LISTEN`/`NOTIFY`, an open
  transaction, statements above the documented size threshold) pin a client to
  one DB connection, collapsing reuse; the symptom is connection exhaustion
  behind the proxy. Read `DatabaseConnectionsCurrentlySessionPinned`; remedy is
  reducing session-state changes, not a network change.
- **Stale pooled connections after a rename or restore swap.** The proxy keeps
  two connection layers; terminating active DB sessions clears only what was
  active, and pooled proxy-to-DB connections keep serving the ORIGINAL object
  with no error at all. Remedy: force the proxy to recycle its pool.
- **TLS through a proxy is a different trust problem.** `unable to get local
  issuer certificate` (as `ERROR 2026` on MySQL) under `verify-ca`/`verify-full`
  through a proxy is a trust gap for the proxy's OWN certificate, which comes
  from ACM rather than the RDS CA: point the client at the appropriate public
  root chain. During a CA rotation, clients connecting THROUGH a proxy need no
  truststore change, but the DATABASE instance CA must still be rotated.
- A proxy endpoint consumes an interface VPC endpoint (default quota 50 per
  VPC); creation failing with a VPC-endpoint limit message is a quota finding,
  and in a shared VPC the increase belongs to the account creating the endpoint.

## (c) Network ACLs (STATELESS - the return-traffic trap)

NACLs are **stateless**: inbound and outbound are evaluated independently, so
return traffic is NOT automatic. For a client reaching a DB on port `P`:

- **DB subnet NACL** MUST allow: inbound TCP `P` from the client CIDR, AND
  outbound TCP **1024-65535** (ephemeral) back to the client CIDR.
- **Client subnet NACL** MUST allow: outbound TCP `P` to the DB CIDR, AND
  inbound TCP **1024-65535** from the DB CIDR.

Rules are evaluated by rule number low-to-high; the first match wins, and there
is an implicit final DENY. A too-low DENY rule can shadow a later ALLOW.

Read: `ec2 describe-network-acls`. Classic break: someone allowed inbound `5432`
but never opened the outbound ephemeral range, so the SYN arrives and the
SYN-ACK is dropped, presenting as a timeout.

## (d) Route tables

The path must be routable in both directions:

- **Client subnet route table** MUST have a route to the DB subnet: `local` if
  same VPC; otherwise a route to the peering connection (`pcx-`), transit
  gateway (`tgw-`), or VPN/DX gateway that reaches the DB VPC CIDR.
- **DB subnet route table** MUST have the mirror route back to the client CIDR.
  Peering and TGW routes are not automatically symmetric.

Read: `ec2 describe-route-tables`, `ec2 describe-vpc-peering-connections`
(state `active`), `ec2 describe-transit-gateway-attachments`,
`ec2 describe-transit-gateway-route-tables`, `ec2 search-transit-gateway-routes`,
`ec2 get-transit-gateway-route-table-associations`; if any are denied, ask the
user. Also confirm the peering/TGW itself is `available/active`, not just that a
route references it.

## (e) Subnet placement and PubliclyAccessible

- **Internet client -> DB:** the DB MUST be `PubliclyAccessible=true` AND live in
  a subnet whose route table has a default route (`0.0.0.0/0`) to an internet
  gateway. A public-accessible DB in a private subnet is still unreachable.
- **In-VPC client -> DB:** both MUST be in the same VPC, or in VPCs joined by an
  active peering/TGW path (hop d), with non-overlapping CIDRs.
- **Lambda-in-VPC / on-premises:** confirm the client's actual ENI subnet, not
  the function's or the on-prem router's assumed subnet.

Read: `ec2 describe-subnets`, `ec2 describe-vpcs`,
`ec2 describe-internet-gateways`. Note: `PubliclyAccessible` toggling is a write;
recommend it, never set it.

## (f) DNS resolution, endpoint choice, and client-side caching

- The DB's VPC MUST have `enableDnsSupport=true`. Public endpoints also need
  `enableDnsHostnames=true`.
- **Endpoint TTLs and what they mean.** Aurora cluster and reader endpoint DNS
  records carry a short TTL (seconds). The READER endpoint is DNS round-robin,
  NOT a load balancer: connections are distributed at RESOLUTION time, so a
  long-lived connection stays pinned to whichever instance it resolved, and a
  pool that resolves once sends its entire load to one reader. "We added readers
  and nothing improved" is this. Read the live TTL with
  `dig +nocmd <endpoint> +noall +answer` rather than quoting a figure.
  Diagnostic: the reader endpoint should resolve to multiple addresses; a single
  address, or the address of a removed instance, is a stale client cache.
- **Client-side caching beyond TTL** is the usual mechanism, most commonly the
  JVM's default DNS caching policy. The remedy is a client configuration
  change, not anything in the AWS account. Aurora best practices give the
  number for that client cache: "If your client application is caching the
  Domain Name Service (DNS) data of your DB instances, set a time-to-live (TTL)
  value of less than 30 seconds. The underlying IP address of a DB instance can
  change after a failover. ... Aurora DB clusters with multiple read replicas
  can experience connection failures also when connections use the reader
  endpoint and one of the read replica instances is in maintenance or is
  deleted." That 30 seconds is the CLIENT cache TTL, not the DNS record's own
  TTL, which the bullet above settles with a live `dig`.
- **Endpoint-choice errors, enumerated:** writer vs reader; cluster vs
  instance; a stale endpoint after a rename, restore, or Blue/Green
  switchover; an instance endpoint hardcoded for high availability. Related
  non-DNS trap: a host-replacing modification (instance-class change, some
  scaling/maintenance/failover events) can land the database on a NEW private
  address, and a specific private address cannot be reassigned to an RDS
  instance; anything pinned to the old address breaks. Connect by DNS
  endpoint; a persistent address can only be added as a secondary address on
  the interface.
- **A customer-managed CNAME over the database endpoint breaks hostname
  verification** under `verify-full` (the certificate names the AWS endpoint).
  Cause lives here; symptom appears in hop (g). Disabling hostname validation
  is a diagnostic step, never a production remedy.
- **Cross-VPC resolution needs an explicit option.** For peered VPCs the
  endpoint resolves to a private address from the peer only when DNS
  resolution is enabled on the peering connection
  (`modify-vpc-peering-connection-options` with
  `AllowDnsResolutionFromRemoteVpc`). Without it the name resolves to a public
  address the private path cannot reach.
- **On-premises resolvers do not resolve AWS database endpoints by default.**
  Over VPN or Direct Connect the path can be perfect and the name still
  unresolvable. Remedy is a Route 53 Resolver INBOUND endpoint in the VPC with
  forwarding rules for the RDS domain: a build step, not a misconfiguration
  fix.
- If a **private hosted zone** overrides the RDS DNS name, its record MUST
  point at the right target and be associated with the client VPC.
- For DynamoDB via a gateway endpoint, DNS stays public but routing is via the
  endpoint (hop d/h); for an interface endpoint, private DNS must be enabled.

Read: `ec2 describe-vpc-attribute --attribute enableDnsSupport` /
`--attribute enableDnsHostnames`, `route53 list-hosted-zones`,
`route53 list-resource-record-sets`.

## (g) TLS / SSL (engine-specific matrix)

- **Bundle scope and completeness.** The `CACertificateIdentifier`
  (`rds-ca-rsa2048-g1`, `rds-ca-rsa4096-g1`, `rds-ca-ecc384-g1`, or a retired
  one such as `rds-ca-2019`) determines what the client must trust. Two failure
  shapes: a REGION-specific bundle required where the global bundle is not
  sufficient, and a trust store built from a single extracted root failing
  where intermediates are also required (a recurring post-rotation failure).
- **Oracle: wallet imports only the FIRST certificate from a multi-certificate
  PEM.** A bundle handed to `orapki` as one file silently omits every
  intermediate. Split the bundle into individual root and intermediate files
  and add each separately. Also Oracle-specific: TLS uses a SEPARATE port
  defined by the Oracle SSL option in the option group (conventionally 2484),
  the option must exist before that port accepts TLS, and with server DN
  matching enabled the client compares the certificate subject DN case- and
  order-sensitively, so read it from the actual server certificate.
- **`rds.force_ssl` rejects non-SSL connections at the pg_hba stage.** Default 1
  on RDS for PostgreSQL 15 and later and on Aurora PostgreSQL 17 and later; 0 on
  RDS 14 and older and Aurora 16 and older. A major version upgrade across that
  boundary changes the default and breaks clients not configured for SSL. The
  client fix is `sslmode=require` or stricter; libpq and JDBC default to
  `prefer`, which silently falls back to no SSL. Changing the parameter needs a
  custom parameter group and a reboot to adopt it. The MySQL analogue is
  `require_secure_transport=ON`, which returns `ERROR 3159` instead; on Aurora
  MySQL that is a cluster parameter, default ON in version 8.4.
- **PostgreSQL FIPS Extended Master Secret mismatch.** A FIPS-mode client on
  modern OpenSSL requires the EMS extension; older RDS PostgreSQL engine builds
  lack it, so the handshake fails BEFORE authentication with an `ems not
  enabled` error that can present as `no pg_hba.conf entry for host ..., no
  encryption` (which RDS customers cannot even edit). Remedies: client
  crypto-policy relaxation or an engine major-version upgrade. Treat the exact
  engine-version mapping as a runtime check, not a shipped fact.
- **Cipher and TLS-version parameter modifiability differs by engine and
  version.** Read `IsModifiable` from `rds describe-db-parameters` or
  `describe-db-cluster-parameters` for the actual group rather than assuming. On
  RDS for PostgreSQL `ssl_ciphers` is modifiable from version 16 and not
  supported on 15 and earlier; on Aurora PostgreSQL it is modifiable from 11.8;
  on Aurora MySQL `ssl_cipher` is a cluster parameter, modifiable, applied at
  reboot (set `ApplyMethod` to `pending-reboot` when modifying it from the
  CLI). For TLS 1.3 suites on Aurora MySQL 3.04.0 and higher the documented
  instruction is to modify `tls_ciphersuites` in the parameter group, with no
  parameter type or apply method stated for it, so read `IsModifiable` as
  above rather than carrying `ssl_cipher`'s attributes across. Where the
  parameter reports not modifiable, say so as the customer-visible fact and
  route the change to AWS Support.
- **DocumentDB governs TLS by a CLUSTER PARAMETER** (`tls`: `enabled`,
  `disabled`, minimum-version values including `tls1.2+`, `tls1.3+`, and a
  FIPS value). The DEFAULT cluster parameter group cannot be edited: enforcing
  a minimum version requires a custom group, association, and possibly a
  reboot. Never recommend editing the default group; the API will refuse.
- **DocumentDB under FIPS:** `SCRAM-SHA-1 is not supported in FIPS mode` is a
  client driver/crypto-policy failure with no server-side or network cause.
- **Driver-version floors.** Some DocumentDB drivers only bundle the CA from a
  given version; a wire-version mismatch is a hard failure that looks like a
  connection problem. Record driver and version in Step 1.
- **`verify-ca` vs `verify-full`**: the difference is hostname checking, which
  is exactly what a customer-managed CNAME breaks (hop f). Relaxing hostname
  validation is diagnostic only; flag it as a security regression if left on.
- **DocumentDB uses the RDS CA bundles.** In commercial Regions, RDS, Aurora and
  DocumentDB all trust `global-bundle.pem` from
  `truststore.pki.rds.amazonaws.com`, or the bundle for the DB's Region (the
  RDS SSL/TLS page lists the Region bundles, AWS GovCloud (US) included). The
  DocumentDB guide calls the same file the Amazon DocumentDB CA bundle. What
  differs is the driver: `tls=true` and `tlsCAFile` pointing at the bundle, in
  the connection string or the client options (a Java or .NET client imports
  the bundle into a trust store, .NET from the `.p7b` form), and the
  driver-version floors above.

**Control-plane decidability:** read `rds describe-certificates` for CA
validity windows, and `PendingModifiedValues` alongside
`CACertificateIdentifier` in ONE query: a pending CA change is a SCHEDULED
future break for any client whose trust store is not updated, and it explains
the common confusion where the console shows an unchanged validity date after
an authority change.

**Air-gapped customer-run confirmation (inside the recommend-only boundary, no
extension needed):** extract the chain the server actually presents with
`openssl s_client -connect <endpoint>:<port> -showcerts` (add
`-starttls postgres` for PostgreSQL), write it to a file, count the
certificates, then verify against it. Return codes: `0` valid chain; `20` the
issuer certificate was not found in the trust store (a missing root or a missing
intermediate, the usual post-rotation failure); `21` the server presented only
one certificate and it is not self-signed, so the leaf's signature cannot be
verified (the chain the server sends is incomplete, NOT a wrong hostname); `62`
hostname mismatch, which only appears when `-verify_hostname` is passed. The
same output prints the exact subject DN Oracle configuration needs. Works
without internet access. Keep the data-plane extension note for AUTOMATED
probing only; the manual confirmation above is always available.

## (h) VPC endpoints (DynamoDB and cross-service)

- **DynamoDB in-VPC:** a **gateway** VPC endpoint
  (`com.amazonaws.<region>.dynamodb`) MUST exist and be associated with the
  client subnet's route table (it injects a prefix-list route). Its **endpoint
  policy** MUST allow the DynamoDB action/table. No NAT/IGW is required once the
  gateway endpoint is present.
- **Client-side SG and NACL on 443.** Through a gateway endpoint the client
  still addresses DynamoDB's PUBLIC endpoint, so the client SG needs an egress
  rule to the DynamoDB prefix list on TCP 443, and the client subnet NACL needs
  outbound 443 to the DynamoDB CIDRs plus inbound on the ephemeral return
  range. NACL rules cannot reference a prefix list, so resolve the CIDRs from
  the prefix list first.
- **A gateway endpoint does not extend out of its VPC.** A client on the far
  side of VPC peering, a transit gateway, a VPN or Direct Connect, or
  on-premises, cannot use it. Those paths need the DynamoDB INTERFACE endpoint
  (PrivateLink), which costs extra. A gateway endpoint is also Region-scoped and
  IPv4 only.
- **Interface endpoints** (used by some services / PrivateLink): the endpoint
  ENI's SG must allow inbound 443 from the client, and private DNS must be
  enabled for the service name to resolve to the endpoint.

Read: `ec2 describe-vpc-endpoints` (type, `RouteTableIds`, `PolicyDocument`,
`PrivateDnsEnabled`), `ec2 describe-prefix-lists`, whose `cidrSet` carries the
service prefix list's CIDRs for the NACL rules, and
`ec2 describe-managed-prefix-lists`, which returns the prefix list id and its
metadata for the SG rule. A managed list's own entries come from
`GetManagedPrefixListEntries`, which this skill's policy does not grant: take
the CIDRs from `describe-prefix-lists`.

## (i) Reachability Analyzer (READ-only interpretation)

When hops (b)-(h) are individually inconclusive, RECOMMEND the user create and
run a VPC Reachability Analyzer path from the client ENI to the DB ENI - this is
an opt-in **write** a human performs. This skill only READS an existing result:

- `ec2 describe-network-insights-paths` - the defined source/destination paths.
- `ec2 describe-network-insights-analyses` - the analysis outcome; interpret
  `NetworkPathFound` and the `Explanations[].ExplanationCode` (for example
  `ENI_SG_RULES_MISMATCH`, `NO_ROUTE_TO_DESTINATION`, `ACL_RULES_MISMATCH`) to
  confirm the hop the manual trace suspected.

Never call `create-network-insights-path` or `start-network-insights-analysis`.

## IAM read-or-ask audit

Every check requires an IAM action. Where the skill cannot read, it asks the user and marks the check not performed.

| Check / Branch / Hop | API / CLI call | IAM action(s) | In AIDevOpsAgentAccessPolicy |
|---|---|---|---|
| Step 1: Caller identity | `sts get-caller-identity` | `sts:GetCallerIdentity` (¹) | ✓ |
| Step 2: DB target | `rds describe-db-instances` | `rds:DescribeDBInstances` | ✓ |
| Step 2: Aurora cluster | `rds describe-db-clusters` | `rds:DescribeDBClusters` | ✓ |
| Step 2: Certificates | `rds describe-certificates` | `rds:DescribeCertificates` | ✓ |
| Step 2: Events | `rds describe-events` | `rds:DescribeEvents` | ✓ |
| Step 2: DB parameters | `rds describe-db-parameters` | `rds:DescribeDBParameters` | ✓ |
| Step 2: Cluster parameters | `rds describe-db-cluster-parameters` | `rds:DescribeDBClusterParameters` | ✓ |
| Step 2: Proxy | `rds describe-db-proxies` | `rds:DescribeDBProxies` | ✓ |
| Step 2: Proxy targets | `rds describe-db-proxy-targets` | `rds:DescribeDBProxyTargets` | ✓ |
| Step 2: Proxy endpoints | `rds describe-db-proxy-endpoints` | `rds:DescribeDBProxyEndpoints` | ✓ |
| **KMS key state branch** | `kms describe-key` | `kms:DescribeKey` | ✓ |
| Lambda VPC config | `lambda list-functions`, `lambda get-function-configuration` | `lambda:ListFunctions`, `lambda:GetFunctionConfiguration` | ✓ |
| **(b) Security groups** | `ec2 describe-security-groups`, `ec2 describe-security-group-rules` | `ec2:DescribeSecurityGroups`, `ec2:DescribeSecurityGroupRules` | ✓ (ec2:Describe*) |
| **(c) Network ACLs** | `ec2 describe-network-acls` | `ec2:DescribeNetworkAcls` | ✓ (ec2:Describe*) |
| **(d) Route tables** | `ec2 describe-route-tables` | `ec2:DescribeRouteTables` | ✓ (ec2:Describe*) |
| **(d) VPC peering** | `ec2 describe-vpc-peering-connections` | `ec2:DescribeVpcPeeringConnections` | ✓ (ec2:Describe*) |
| **(d) Transit Gateway attachments** | `ec2 describe-transit-gateway-attachments` | `ec2:DescribeTransitGatewayAttachments` | ✓ (ec2:Describe*) |
| **(d) Transit Gateway route tables** | `ec2 describe-transit-gateway-route-tables` | `ec2:DescribeTransitGatewayRouteTables` | ✓ (ec2:Describe*) |
| **(d) Transit Gateway routes** | `ec2 search-transit-gateway-routes` | `ec2:SearchTransitGatewayRoutes` | ✓ |
| **(d) Transit Gateway associations** | `ec2 get-transit-gateway-route-table-associations` | `ec2:GetTransitGatewayRouteTableAssociations` | ✓ |
| **(e) Subnets** | `ec2 describe-subnets` | `ec2:DescribeSubnets` | ✓ (ec2:Describe*) |
| **(e) Internet gateway** | `ec2 describe-internet-gateways` | `ec2:DescribeInternetGateways` | ✓ (ec2:Describe*) |
| **(f) DNS, VPC** | `ec2 describe-vpcs`, `ec2 describe-vpc-attribute` | `ec2:DescribeVpcs`, `ec2:DescribeVpcAttribute` | ✓ (ec2:Describe*) |
| **(f) Route53 hosted zones** | `route53 list-hosted-zones`, `route53 get-hosted-zone` | `route53:ListHostedZones`, `route53:GetHostedZone` | ✓ |
| **(f) Route53 records** | `route53 list-resource-record-sets` | `route53:ListResourceRecordSets` | ✓ |
| **(h) VPC endpoints** | `ec2 describe-vpc-endpoints` | `ec2:DescribeVpcEndpoints` | ✓ (ec2:Describe*) |
| **(h) Prefix lists** | `ec2 describe-prefix-lists`, `ec2 describe-managed-prefix-lists` | `ec2:DescribePrefixLists`, `ec2:DescribeManagedPrefixLists` | ✓ (ec2:Describe*) |
| Client ENI | `ec2 describe-network-interfaces`, `ec2 describe-instances` | `ec2:DescribeNetworkInterfaces`, `ec2:DescribeInstances` | ✓ (ec2:Describe*) |
| **(i) Reachability Analyzer paths** | `ec2 describe-network-insights-paths` | `ec2:DescribeNetworkInsightsPaths` | ✓ (ec2:Describe*) |
| **(i) Reachability Analyzer analyses** | `ec2 describe-network-insights-analyses` | `ec2:DescribeNetworkInsightsAnalyses` | ✓ (ec2:Describe*) |
| Metrics | `cloudwatch get-metric-data`, `cloudwatch get-metric-statistics` | `cloudwatch:GetMetricData`, `cloudwatch:GetMetricStatistics` | ✓ |

**Total:** 38 actions. **AIDevOpsAgentAccessPolicy coverage:** 38 of 38.

**(¹) sts:GetCallerIdentity:** No permissions are required to perform this operation ([STS API Reference](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetCallerIdentity.html)).

## Fix templates (Step 4)

One template per hop class. Fill the resource ids from the reads; every fix is
a recommendation.

- **SG inbound missing (no proxy in path):** "DB SG `sg-DB` has no inbound rule
  allowing `sg-CLIENT` (or the client CIDR) on port `5432`. Add an inbound
  rule: source `sg-CLIENT`, protocol TCP, port `5432`." (Recommendation only.)
  **With a proxy in the path this template is WRONG:** the DB SG must allow the
  PROXY's SG, and the client-to-proxy leg needs its own pair - four rules
  total, per hop (b2). And a proxy can never be publicly accessible, so the
  PubliclyAccessible remedy below is invalid on a proxy path.
- **Server-rejected session (hop a2):** name the class, not a network fix.
  Connection limits: "`DatabaseConnections` is at the effective ceiling (this
  instance's `max_connections`, confirmed by the customer with `SHOW`) with
  `ERROR 1040`; raise `max_connections` as immediate relief (dynamic on MySQL,
  no reboot; on PostgreSQL it is set only at server start, so there the same
  change needs a reboot and is not immediate) and add pooling as the durable
  fix" - or the variant with
  ITS distinct remedy: a per-role or per-database `CONNECTION LIMIT`, where
  raising `max_connections` does nothing; reserved slots, held by
  `superuser_reserved_connections` and, on PostgreSQL 15 and earlier,
  `rds.rds_superuser_reserved_connections` (`reserved_connections` from 16),
  where the master user can still connect through the slots reserved for
  `rds_superuser` to investigate and terminate sessions, so the customer is not
  locked out; or a storm, churn or leak. Auth:
  the grant host-pattern (MySQL matches the most specific host first, so
  `'app'@'10.0.%'` shadows `'app'@'%'`; the customer-run
  `SELECT CURRENT_USER(), USER();` shows the grant that matched), IAM token
  lifetime / clock skew / `DbiResourceId` ARN / `rds_iam`, or
  partition-mismatch branch, each with its customer-run confirmation.
- **NACL return traffic:** "DB subnet NACL `acl-x` allows inbound `5432` but has
  no outbound allow for `1024-65535`; stateless return traffic is dropped. Add
  an outbound allow for TCP `1024-65535` to the client CIDR."
- **Route missing:** "Client subnet route table `rtb-x` has no route to the DB
  VPC CIDR; the peering connection `pcx-y` is not referenced. Add a route
  `10.1.0.0/16 -> pcx-y` and the mirror route in the DB subnet."
- **PubliclyAccessible:** "The DB is `PubliclyAccessible=false` in private
  subnets, but the client is on the internet. Either place the client in the
  VPC / peered network, or (if intended) set the DB publicly accessible in a
  public subnet with an IGW default route."
- **DNS:** "`enableDnsSupport` is false on VPC `vpc-x`; the endpoint cannot
  resolve. Enable DNS support, or correct the endpoint string (client is using a
  stale/instance endpoint instead of the cluster writer endpoint)."
- **DynamoDB endpoint:** "No gateway VPC endpoint for DynamoDB is associated with
  route table `rtb-x`, and there is no NAT/IGW path; add a
  `com.amazonaws.<region>.dynamodb` gateway endpoint to that route table and
  verify the endpoint policy allows the action."
- **TLS:** "The DB server cert is `rds-ca-rsa2048-g1` but the client trusts an
  expired bundle; download the current Amazon RDS global CA bundle and point the
  driver's `sslrootcert` at it." For DocumentDB, recommend the same bundle,
  `global-bundle.pem`, with the driver's TLS settings from section (g).
  (Recommend; confirm with the live TLS test in the separate data-plane MCP
  extension.)

## Severity definitions

| Severity | Meaning | Typical hop | Action |
|---|---|---|---|
| CRITICAL | A single misconfiguration fully blocks all connectivity | Missing SG inbound, no route, DB in wrong VPC, wrong endpoint, connection ceiling reached with active rejections | Recommend the exact fix now; connection cannot succeed until resolved |
| HIGH | Blocks this client path though others may work, or breaks on the next scale-out | NACL return-traffic gap, missing peering/TGW route, missing DynamoDB gateway endpoint, sustained above ~80 percent of the connection ceiling with no pooling | Recommend the fix; path-specific or imminent outage |
| MEDIUM | Intermittent or partial failure, or TLS trust mismatch | Expired/mismatched CA bundle, DNS attribute off for a subset, connection leak with headroom remaining, pending CA change with stale client trust stores | Recommend the fix and verify with the live test |
| LOW | Sub-optimal but not blocking | Overly broad SG, unused endpoint, cosmetic DNS naming | Note for hygiene; no outage |
| UNKNOWN | Control plane insufficient to decide | Data-plane-only signal needed (actual packet drop, live TLS) | Recommend Reachability Analyzer (opt-in); hand off packet-drop questions to `network-log-analyzer`; live TLS stays with the data-plane extension |

---

## Symptom -> most-likely hop (fast triage)

| Symptom | Start at hop |
|---|---|
| Server error WITH engine code / SQLSTATE | (a2) - network is proven good |
| `ERROR 1040` / SQLSTATE `53300` | (a2) connection limits |
| Auth denied (`1045`, `1130`, `28P01`, `28000`, DocumentDB 18/11/13) | (a2) auth |
| Connection **timeout** / hangs | (b) SG, then (c) NACL, then (d) route, then (e) placement |
| Connection **refused** | (a) port / endpoint / DB status, then (a2) limits |
| Client connects to a PROXY endpoint | (b2) proxy hop FIRST |
| **TLS / certificate** error | (g) TLS; through a proxy, (b2) trust note |
| **DNS** / unknown host | (f) DNS |
| Works from EC2, not Lambda/on-prem/other VPC | (e) placement, then (d) route |
| "Added readers, nothing improved" | (f) reader-endpoint caching |
| DynamoDB unreachable from VPC | (h) VPC endpoint + policy |
| Connects from one AZ, not another | (a) subnet-group coverage |

---

## Known false signals (short-circuit rule)

A matching signature here short-circuits to "expected behavior, not a break
point" INSTEAD of assigning FAIL verdicts to hops.

1. **Security groups and NACLs cannot filter traffic to the Amazon DNS
   server.** Stated flatly in VPC documentation: a DNS failure is never an
   SG/NACL finding on port 53 to the VPC `.2` resolver. Look at VPC DNS
   attributes, the client's route to the resolver, and entry 2.
2. **The link-local packet budget is shared and cannot be increased.** 1,024
   packets per second covers Route 53 Resolver DNS plus IMDS plus Time Service
   NTP plus Windows licensing IN AGGREGATE: heavy IMDS callers starve their own
   DNS. Signature: `could not translate host name ... Temporary failure in
   name resolution`, only at concurrency, classically a VPC-connected Lambda
   scaling out. Verdict: quota, not misconfiguration. Remedies: fewer lookups
   per interface, spread across interfaces, cache within the endpoint TTL,
   reduce IMDS volume.
3. **Managed events deliberately drop connections.** Failover, reboot,
   scaling, patching, maintenance all terminate sessions by design (an Aurora
   failover to an Aurora Replica typically restores service in under 60
   seconds, often under 30; a Multi-AZ DB cluster failover is typically under
   35 seconds). Correlate onset against `rds describe-events` BEFORE assigning
   any hop FAIL. The real finding is absent reconnect-with-backoff.
4. **Writing to a reader is not a connectivity failure.** `cannot execute ...
   in a read-only transaction` (confirm: `SELECT pg_is_in_recovery();` returns
   true) means endpoint choice, hops (a)/(f), not (b)-(e).
5. **On-premises TLS interception presents as a certificate mismatch.** A
   break-and-inspect gateway presents its own certificate. Confirmation:
   compare the certificate the client receives against the database's server
   certificate. Remedy: a bypass policy on the inspection device. Verdict:
   client-network, not AWS.
6. **Do not recommend clearing blocked hosts on Aurora MySQL.** Stock MySQL
   blocks a host after `max_connect_errors` failures, inviting `FLUSH HOSTS`; on
   Aurora MySQL the default is set so high that host blocking is not the cause
   in practice. Confirm with `SHOW VARIABLES LIKE 'max_connect_errors';` before
   acting on either.
7. **An I/O spike is not automatically storage, and a storage stall is not a
   network break.** Disconnects/stalls can come from exhausted instance-class
   EBS baselines (`EBSIOBalance%`, `EBSByteBalance%`) even with generous
   provisioned IOPS; I/O latency can equally be a SYMPTOM of CPU exhaustion.
   Verdict for this skill: out of scope, name it and route it.

## UNKNOWN verdict: break points outside the control plane

When every control-plane hop passes, work this list (each entry names the check
that resolves it) instead of stopping at Reachability Analyzer:

- **Client host or corporate firewall** (the most common and cheapest to
  test): host/OS firewall, corporate egress policy, any jump host or virtual
  desktop in the path. Fix: add the client address to the client-side
  allowlist.
- **Intermediary idle timeout.** An NLB in front of the database closes idle
  TCP connections (default idle timeout 350 seconds): periodic aborted
  connections clustered after idle periods, not a failure to connect. Fix: the
  pool must evict before the SHORTEST of intermediary, pool, and engine idle
  timeouts.
- **Source-address rewriting by an intermediary** breaks source-based rules
  and handshakes depending on it. Fix: compare the address the database sees
  against the client's actual address.
- **Client-side timeout shorter than the operation**: socket closed while the
  server still executes; increments aborted-client counters. Fix: compare
  client socket/statement timeouts against observed durations.
- **Packet size**: a payload above the engine's maximum packet size drops the
  connection mid-session with a specific log signature. Fix: compare effective
  max packet size against the largest payload; the client must match.
- **Application crash or forced termination** leaving connections unclosed;
  correlates with application restarts, not network events.
- **Client crypto policy** (FIPS): fails before authentication with no
  server-side cause; see hop (g).

If none of these resolves the hop and the open question is whether real packets
were dropped, and whether a security group or a network ACL rejected them, hand off to `network-log-analyzer` (see
"Traffic evidence: hand off to network-log-analyzer" below).

## Review mode checklist (proactive entry point)

In `review` mode, DISCOVER rather than ask: `rds describe-db-clusters`,
`rds describe-db-instances`, `docdb describe-db-clusters`, then each target's
network resources. Checks:

- Public-accessibility posture against intent, including the two-condition
  rule (flag + subnet with internet route).
- Subnet group AZ coverage, and any subnet ID that no longer resolves (the
  prevention for the `incompatible-network` state).
- SG rule shape: SG-reference vs CIDR sources, over-broad sources as LOW
  hygiene, stale rules referencing a deleted peer.
- NACL ephemeral-return coverage on both database and client subnets.
- VPC DNS attributes on both VPCs; DNS resolution enabled on any peering in
  the path.
- CA identifier vs the current published authority, plus pending changes,
  plus validity window (the highest-value single item: it predicts a dated
  outage).
- Connection headroom: `DatabaseConnections` peak vs the effective ceiling;
  whether any pooling layer exists; flag an elastically scaling client
  population with no proxy (the storm before it happens).
- Endpoint hygiene: cluster/reader endpoints in use rather than instance
  endpoints or addresses; reconnect with exponential backoff and jitter.
- DynamoDB in-VPC: gateway endpoint on each client route table; endpoint
  policy permits the actions in use.

Recommended alarms to emit with the review: `DatabaseConnections` approaching
the effective ceiling; login-failure and aborted-connection counters above
baseline; `EBSIOBalance%`/`EBSByteBalance%` sustained low; `FreeableMemory`
low; `DatabaseConnectionsCurrentlySessionPinned` rising where a proxy is in
use; and a scheduled control-plane read for certificate expiry (no metric
exists).

---

## Traffic evidence: hand off to network-log-analyzer

This skill does not read VPC Flow Logs or packet captures. That evidence belongs
to `network-log-analyzer`, which queries flow logs read-only in CloudWatch Logs
Insights or Athena, or reads an export or a text-converted capture the user
provides. Hand off to it when it's available for:

- VPC Flow Logs or a packet capture (tcpdump, Wireshark, tshark) that the user
  shares or asks about;
- the question of whether a security group or a network ACL rejected real
  traffic (REJECT records);
- a connection failure to a destination other than an RDS, Aurora, DocumentDB,
  or DynamoDB endpoint.

Handoff point inside the walk: a hop that stays UNKNOWN after the hop walk, the
UNKNOWN list above, and any existing Reachability Analyzer result, when only
traffic evidence can settle it. Pass the symptom, the two endpoints (client and
DB ENI or private IP, the DB port, TCP), and the UTC time window;
`network-log-analyzer` asks for these before it runs a query. Engine error
codes, RDS Proxy, IAM database authentication, TLS, connection limits, and
reader-endpoint caching stay with this skill.

## Data-plane extension (documented, NOT built here)

This check requires the data plane and a separate MCP server. It is out of scope
for this read-only control-plane skill and is recorded here so the interface is
known:

- **Live TLS handshake test.** Open a TLS connection to `endpoint:port`, report
  the negotiated protocol, cipher, and presented certificate chain, and verify
  it against the current CA bundle. Proposed interface: given
  `(endpoint, port, ca_bundle)`, return handshake success/failure and the chain.

It confirms at the handshake level what the control-plane trace can only infer.
The control-plane skill stops at the recommendation to run it.

**Existing servers that cover this extension** (AWS Labs MCP catalog,
https://awslabs.github.io/mcp/, verified 2026-09-08):

- **Live connection and TLS exercise, per engine:** the AWS Labs database MCP
  servers open a real connection to the endpoint, which exercises DNS, the
  network path, and the TLS handshake end to end:
  `awslabs.postgres-mcp-server` (Aurora/RDS PostgreSQL via RDS Data API),
  `awslabs.mysql-mcp-server` (Aurora/RDS MySQL via RDS Data API),
  `awslabs.mssql-mcp-server` (RDS SQL Server), `awslabs.oracle-mcp-server`
  (RDS Oracle), `awslabs.documentdb-mcp-server` (Amazon DocumentDB), and
  `awslabs.dynamodb-mcp-server` (DynamoDB). Each requires its own connection
  configuration (cluster or secret ARN, endpoint) at startup, which is exactly
  the data-plane boundary this skill stays behind.

A purpose-built raw TLS probe (the `(endpoint, port, ca_bundle)` interface
above) remains the only piece not covered by an existing server.

## Reference Links (additional)

- RDS connectivity troubleshooting: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_Troubleshooting.html
- Can't connect to RDS instance: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ConnectToInstance.Troubleshooting.html
- RDS SSL/TLS and CA certificates: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html
- Aurora connectivity: https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Aurora.Connecting.html
- DocumentDB connecting / TLS: https://docs.aws.amazon.com/documentdb/latest/developerguide/connect.html
- DynamoDB gateway VPC endpoints: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/vpc-endpoints-dynamodb.html
- Security groups: https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html
- Network ACLs (stateless / ephemeral ports): https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html
- VPC DNS attributes and link-local quota: https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html
- VPC Reachability Analyzer: https://docs.aws.amazon.com/vpc/latest/reachability/what-is-reachability-analyzer.html
- MySQL server error reference: https://dev.mysql.com/doc/mysql-errors/8.0/en/server-error-reference.html
- MySQL communication errors: https://dev.mysql.com/doc/refman/8.0/en/communication-errors.html
- PostgreSQL error codes: https://www.postgresql.org/docs/current/errcodes-appendix.html
- IAM database authentication: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.html
- Aurora max_connections and parameters: https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraMySQL.Managing.Performance.html
- RDS Proxy: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html
- RDS Proxy pinning: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy-managing.html#rds-proxy-pinning
- Aurora endpoints: https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Aurora.Overview.Endpoints.html
- Aurora high availability and failover: https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Concepts.AuroraHighAvailability.html
- Aurora best practices (client DNS cache TTL): https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Aurora.BestPractices.html
- VPC peering DNS resolution: https://docs.aws.amazon.com/vpc/latest/peering/modify-peering-connections.html
- Rotating the SSL/TLS certificate: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL-certificate-rotation.html
- SSL with RDS for Oracle: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Appendix.Oracle.Options.SSL.html
- DocumentDB encrypting data in transit: https://docs.aws.amazon.com/documentdb/latest/developerguide/security.encryption.ssl.html
- RDS instance status: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/accessing-monitoring.html
- KMS key states: https://docs.aws.amazon.com/kms/latest/developerguide/key-state.html
- NLB idle timeout: https://docs.aws.amazon.com/elasticloadbalancing/latest/network/network-load-balancers.html#connection-idle-timeout
- RDS CloudWatch metrics: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-metrics.html
