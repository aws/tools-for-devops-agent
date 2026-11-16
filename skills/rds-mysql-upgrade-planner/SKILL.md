---
name: rds-mysql-upgrade-planner
description: >
  Use this skill to assess Amazon RDS for MySQL and Aurora MySQL databases for
  major-version upgrade readiness BEFORE any upgrade is attempted — proactively,
  from the live configuration, with no precheck log required. It scans each
  database's parameter group for settings that block or change behavior on the
  target major (8.0 to 8.4, and 5.7 to 8.0), scores upgrade complexity
  (LOW / MEDIUM / HIGH) from topology and detected blockers, and lists the
  SQL-level checks that still need a client-side pre-checker run. Use it when a
  user asks whether a MySQL or Aurora MySQL database is ready to upgrade, what
  will block an 8.0 to 8.4 or 5.7 to 8.0 upgrade, or how risky an upgrade will be
  — especially when no upgrade has been attempted yet, so there is no
  PrePatchCompatibility log to read. Read-only. It defers end-of-support dating,
  failed-upgrade precheck-log analysis, and upgrade-method selection to the
  rds-upgrade-advisor skill.
metadata:
  version: "0.1.0"
  author: surucs
  aws-devops-agent-skills.agent-types: "Chat tasks"
  aws-devops-agent-skills.aws-services: "Amazon RDS"
  aws-devops-agent-skills.technical-domains: "Databases"
---

# RDS for MySQL / Aurora MySQL — Proactive Upgrade Planner (read-only)

A READ-ONLY planner that assesses RDS for MySQL and Aurora MySQL databases for
major-version upgrade readiness **before any upgrade is attempted**. It reads the
live parameter group, matches it against a curated blocker catalog for the target
major, and scores how hard the upgrade will be. It NEVER modifies, upgrades, or
reconfigures a resource.

## What it does / what it defers
This skill is a companion to **rds-upgrade-advisor**, not a replacement. It adds
the proactive, pre-attempt analysis that rds-upgrade-advisor does not do:
- **Does:** proactive parameter-group blocker detection (no prior upgrade needed),
  complexity scoring, and a list of the SQL-level checks a client-side pre-checker
  must still run.
- **Defers to rds-upgrade-advisor:** end-of-support / EOL dating, analysis of a
  FAILED or BLOCKED upgrade's PrePatchCompatibility log, and the final
  Blue/Green vs in-place vs snapshot method recommendation.

Scope is RDS for MySQL (`mysql`) and Aurora MySQL (`aurora-mysql`) only. For other
engines, say so and stop.

## Tools (all READ-ONLY, via built-in use_aws)
`rds:DescribeDBInstances`, `rds:DescribeDBClusters` (Aurora topology),
`rds:DescribeDBParameters` (instance parameter group),
`rds:DescribeDBClusterParameters` (Aurora cluster parameter group),
`rds:ListTagsForResource`. No mutating calls, ever.

---

# Steps

- [ ] Step 1: Identify MySQL / Aurora MySQL databases and their parameter groups.
- [ ] Step 2: Determine the upgrade path and target major.
- [ ] Step 3: Scan the parameter group(s) against the blocker catalog.
- [ ] Step 4: Score complexity LOW / MEDIUM / HIGH.
- [ ] Step 5: Output a per-database readiness card.

### Step 1: Identify databases and parameter groups
Discover the in-scope databases with `rds:DescribeDBInstances` and, for Aurora,
`rds:DescribeDBClusters`. Keep only `Engine` in (`mysql`, `aurora-mysql`). For
each, record: identifier, region, `EngineVersion`, `DBInstanceClass`, `MultiAZ`
(or Aurora cluster), read replicas, and the attached parameter group name(s).
Count an Aurora cluster once; fold members in as topology.

**Aurora has TWO parameter-group levels.** Read BOTH: the DB **cluster**
parameter group (`rds:DescribeDBClusterParameters`) and the DB **instance**
parameter group (`rds:DescribeDBParameters`). Some settings (e.g.
`innodb_io_capacity`) are cluster-level and won't appear at the instance level.
Treat non-modifiable parameters as informational, not blockers.

### Step 2: Determine the upgrade path and target major
- `mysql` 5.7.x  -> 5.7 to 8.0 (latest minor) to 8.4  (two hops)
- `mysql` 8.0.x below 8.0.28 -> minor to 8.0.28+ then 8.4  (two hops)
- `mysql` 8.0.28+ -> 8.4 direct  (one hop)
- `aurora-mysql` v2 (5.7-compatible) -> AMS v3 first (different process — flag separately)
- `aurora-mysql` v3 (`8.0.mysql_aurora.3.*`) -> evaluate Aurora 8.4 when available

Pick the blocker set that matches the hop: **5.7->8.0** and/or **8.0->8.4**.

### Step 3: Scan the parameter group(s) against the blocker catalog
Load [the MySQL upgrade blocker catalog](references/mysql-upgrade-blockers.md) and
match the database's user-set parameters against the catalog for its hop. For each
match, report the parameter, the risk level (BLOCKER / WARN / NOTICE), and why.
Also surface the catalog's **SQL-required** checks — the ones this skill cannot
confirm from the API (e.g. stored routines using removed replication syntax) — as
"requires a client-side pre-checker run," never as pass/fail.

Do not claim a database is "safe to upgrade." Report "no parameter-group blocker
detected" plus the outstanding SQL-level checks. The authoritative pre-check is
still the engine's own dry-run (which rds-upgrade-advisor reads if it has run).

### Step 4: Score complexity (LOW / MEDIUM / HIGH)
- **HIGH** if ANY: Multi-AZ; 2+ read replicas; custom parameter group with 5+
  user-set params; Aurora MySQL v2->v3; storage 500 GB+; or ANY BLOCKER-level
  parameter detected in Step 3.
- **MEDIUM** if not HIGH but ANY: two-hop path; 1 read replica; custom parameter
  group (<5 changes); production naming (prod/prd/live).
- **LOW** otherwise: single hop, default parameter group, no replicas/Multi-AZ,
  non-prod.

### Step 5: Output a per-database readiness card
For each database: identifier, engine+version, target major and hops, parameter
group(s), detected blockers (ordered BLOCKER -> WARN -> NOTICE with the fix), the
outstanding SQL-level checks, and the complexity score. Then hand off: "For the
end-of-support date and the Blue/Green vs in-place decision, use rds-upgrade-advisor."

## Guardrails
- READ-ONLY. Never recommend executing, nor initiate, any upgrade or parameter
  change.
- Do not assert upgrade safety from the API alone — the parameter scan finds a
  known subset of blockers; the engine dry-run remains the source of truth.
- The blocker catalog reflects published MySQL/RDS behavior; confirm against the
  MySQL 8.4 / 8.0 release notes before relying on any single entry.

## Not in this version (planned)
Extended Support cost estimation and CloudWatch performance-risk assessment are
planned follow-ups, not implemented here. Do not produce cost figures or
performance-risk claims in this version.
