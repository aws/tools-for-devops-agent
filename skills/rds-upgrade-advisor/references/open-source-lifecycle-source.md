# Open-source engine lifecycle — sourced LIVE (single source of truth)

Source engine versions, support status, end-of-support dates, and valid upgrade
targets for the **open-source engines** LIVE from the RDS control plane — never
from a hardcoded table. One shared primitive for the whole skill: Phase 1
classification, the MySQL / Aurora MySQL deep dive (Extended-Support cost), and
Horizon all call this, so a database gets ONE support answer. Read-only.

Applies to: `mysql`, `aurora-mysql`, `postgres`, `aurora-postgresql`, `mariadb`.
Commercial engines (`oracle-*`, `sqlserver-*`, `db2-*`) return NO lifecycle dates
from this API — they keep their curated calendar files (see engine-dispatch).

Load this whenever you need an open-source engine version's standard/Extended
support dates or its valid upgrade targets.

## Tools (read-only, via use_aws)
Call per engine value — RDS and Aurora of the same community version have
DIFFERENT dates, so `mysql` and `aurora-mysql` (and `postgres` vs
`aurora-postgresql`) are separate calls.

1. **Lifecycle dates** — `rds:DescribeDBMajorEngineVersions`
   ```
   aws rds describe-db-major-engine-versions --engine <engine> --no-cli-pager --output json
   ```
   Returns `DBMajorEngineVersions[]`, each with `MajorEngineVersion` and
   `SupportedEngineLifecycles[]`. Each lifecycle object:
   - `LifecycleSupportName` — `open-source-rds-standard-support` or
     `open-source-rds-extended-support`
   - `LifecycleSupportStartDate`, `LifecycleSupportEndDate` (UTC timestamps)
   MariaDB returns standard-support only (no Extended tier).

2. **Version status + valid upgrade targets** — `rds:DescribeDBEngineVersions`
   ```
   aws rds describe-db-engine-versions --engine <engine> --no-cli-pager --output json
   ```
   Per version: `Status` (`available`, `deprecated`, …) and
   `ValidUpgradeTarget[]` (`EngineVersion`, `IsMajorVersionUpgrade`).

## Classify a running version (compare TODAY to the live dates)
Parse the database's major per `references/engine-dispatch.md`, match it to the
`MajorEngineVersion` row, read its lifecycle objects, then:
- Past Extended-support end (or no Extended lifecycle and past standard-support
  end) → **DEPRECATED**.
- Past standard-support end, on/before Extended-support end → **EXTENDED_SUPPORT** (paid).
- Within 180 days before standard-support end → **UPCOMING_EOL**.
- Otherwise → **SUPPORTED**.
- Major not returned by the API → **UNKNOWN** (manual review).

## Recommended target (live, not a static column)
From `ValidUpgradeTarget[]` take entries with `IsMajorVersionUpgrade = true` and
pick the highest major. Do NOT assume the target list is LTS-only: RDS can offer a
newer major as soon as it launches (for example MySQL 8.4 -> 9.7 is a valid major
upgrade, 9.7.4 was available from 8.4.13 on 2026-12-17). If the API returns no
lifecycle entry for the target major, take its dates from the engine's AWS version
page (cite the page), or say they are unavailable; never reuse another engine's or
another major's dates. Say plainly whether the target is confirmed LTS or unverified.
No major target returned → the database is on the latest RDS-offered major → hand to
Horizon.

**One rule for every engine: recommend the highest valid major**, and name an
alternative for each database.
- **Alternative:** the newest valid major that the engine vendor designates LTS
  (MySQL and Aurora MySQL 8.4; MariaDB's LTS releases), if it differs from the
  recommendation. If the highest valid major is already the LTS, or the engine has no
  LTS designation (PostgreSQL), name the next-highest valid major instead. The API
  does not mark LTS, so cite the AWS version-management page for the LTS designation.
- Report the recommended major, the alternative, and ALL other valid major targets,
  each with its standard-support end date from the live source, plus a one-line
  rationale ("highest valid major; <alt> is the LTS alternative").
- Never silently recommend a lower major than the highest. If you do, say it is a
  judgment call and why (extension or application compatibility), not the API's answer.
- If the recommended major is itself past standard support, apply the
  stepping-stone rule in SKILL.md Step 4.

## Scope
`DescribeDBMajorEngineVersions` returns `SupportedEngineLifecycles` only for the
open-source engines above.
Source: https://docs.aws.amazon.com/AmazonRDS/latest/APIReference/API_SupportedEngineLifecycle.html

## Fallback (API unreachable only)
Fall back to the dated rows in the engine's `*-eol-calendar.md`, state the figures
are a cached fallback with their verification date, and tell the user to confirm
via `describe-db-major-engine-versions`. Never present fallback dates as current.
