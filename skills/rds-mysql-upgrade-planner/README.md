# RDS for MySQL / Aurora MySQL — Proactive Upgrade Planner

A read-only skill for AWS DevOps Agent that assesses RDS for MySQL and Aurora
MySQL databases for major-version upgrade readiness **before any upgrade is
attempted**. It reads the live parameter group, matches it against a curated
blocker catalog for the target major (8.0 to 8.4, 5.7 to 8.0), scores upgrade
complexity, and lists the SQL-level checks a client-side pre-checker must still
run. It never modifies, upgrades, or reconfigures a resource.

## What it does

1. Finds RDS for MySQL and Aurora MySQL databases and their parameter groups.
2. Determines the upgrade path and target major (number of hops).
3. Scans the parameter group(s) against a known-blocker catalog and reports each
   match as BLOCKER / WARN / NOTICE with the fix.
4. Lists the SQL-level checks it cannot confirm from the API (pre-checker run).
5. Scores complexity LOW / MEDIUM / HIGH.

## Relationship to rds-upgrade-advisor

This skill is a **companion** to `rds-upgrade-advisor`, not a replacement. It adds
proactive, pre-attempt parameter analysis that `rds-upgrade-advisor` does not do
(it analyses blockers only from a FAILED upgrade's precheck log). For end-of-
support dates, failed-upgrade log analysis, and the Blue/Green vs in-place vs
snapshot method decision, use `rds-upgrade-advisor`.

## Prerequisites

### IAM permissions (read-only)

```
rds:DescribeDBInstances
rds:DescribeDBClusters
rds:DescribeDBParameters
rds:DescribeDBClusterParameters
rds:ListTagsForResource
```

## How to use it

Ask DevOps Agent, in a Chat task, questions such as:
- "Is my RDS MySQL database <name> ready for an 8.0 to 8.4 upgrade?"
- "What parameter-group settings will block an 8.0 to 8.4 upgrade on my fleet?"
- "How complex is the upgrade for my Aurora MySQL cluster <name>?"

Scope is RDS for MySQL and Aurora MySQL only.

## Non-production disclaimer

> This skill is sample code, not intended for production use without additional
> review and testing. Users should validate in a non-production environment
> first. It is strictly read-only and advisory: it never initiates or executes an
> upgrade or a parameter change. The parameter scan detects a known subset of
> blockers; the engine's own pre-upgrade check remains the source of truth.
> Confirm all blocker entries against current MySQL and AWS documentation.
