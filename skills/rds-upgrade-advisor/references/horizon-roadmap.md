# Horizon Roadmap — forward view for databases already on the latest major

Dispatched by engine. Answers "I'm current — what's next?" for a database with no
upgrade currently due. Covers the same engines as this skill's EOL classification:
the open-source engines (MySQL, PostgreSQL, MariaDB) plus the vendor-licensed ones
(Db2, Oracle, SQL Server). For the vendor engines the forward view is a vendor
roadmap, not a community release track.

> **Verify at runtime — do not trust the specifics below as current.** The version
> anchors and cadences here are starting points as of the last calendar update.
> The skill MUST confirm the latest RDS-offered major with
> `rds:DescribeDBEngineVersions`, read all end-of-support / Extended Support dates
> from the engine's EOL calendar file, and cite a source. Where a "next major" is
> not yet announced for an engine, report that — never invent a version or date.

Re-assessment cadence (all engines, default): re-run Horizon at the earlier of
**180 days before end of standard support** or the **next quarter**.

---

## RDS for MySQL (`mysql`)
- **Latest major on RDS:** the current MySQL LTS (anchor: 8.4 LTS). Confirm via the API.
- **Next major to watch:** MySQL ships frequent **Innovation** releases (9.x) that
  are short-lived and NOT LTS; RDS tracks **LTS** majors, so plan for the next
  MySQL **LTS** (not yet announced at the anchor date). Innovation 9.x is generally
  not offered on RDS — note it as a track to watch, not an upgrade target.
- **Pre-test now:** features deprecated in the current LTS release notes (they are
  the removals in the next major); `mysql_native_password` already disabled-by-default.
- **Source:** Oracle MySQL release model + `references/mysql-eol-calendar.md`.

## Aurora MySQL (`aurora-mysql`)
- **Latest major on Aurora:** Aurora MySQL v3 is MySQL 8.0-compatible; the
  8.4-compatible Aurora version is the forward target — confirm GA/availability.
- **Next major to watch:** the Aurora release that tracks the next community MySQL LTS.
- **Pre-test now:** same MySQL 8.4 deprecations; cluster- vs instance-level params.
- **Source:** Aurora MySQL release notes + `references/mysql-eol-calendar.md` (Aurora rows).

## RDS for PostgreSQL (`postgres`)
- **Latest major on RDS:** current community major RDS offers (RDS adds a new major
  some months after community GA). Confirm via the API.
- **Next major to watch:** community PostgreSQL ships **one major per year**
  (~Sept/Oct GA), each supported ~5 years. The next major = current + 1; watch the
  PostgreSQL beta/roadmap and the RDS availability lag.
- **Pre-test now:** extension compatibility (PostGIS, pg_stat_statements, etc.) on
  the target major; deprecated features in the target release notes; `reg*` types,
  logical replication slots, prepared transactions.
- **Source:** PostgreSQL versioning policy + `references/postgresql-eol-calendar.md`.

## Aurora PostgreSQL (`aurora-postgresql`)
- **Latest major on Aurora:** the Aurora PostgreSQL version tracking the current
  community major; lands after community GA. Confirm via the API.
- **Next major to watch:** tracks the next community PostgreSQL major.
- **Pre-test now:** as RDS PostgreSQL, plus Babelfish compatibility if in use.
- **Source:** Aurora PostgreSQL release notes + `references/postgresql-eol-calendar.md`.

## RDS for MariaDB (`mariadb`)
- **Latest major on RDS:** the current MariaDB **LTS** (anchor: 11.4 LTS; prior LTS 10.11).
- **Next major to watch:** the next MariaDB **LTS**. MariaDB does not allow major
  skipping — the forward path is along the LTS chain. No Aurora MariaDB.
- **Pre-test now:** removed/renamed system variables and plugin/engine changes in
  the target LTS release notes. No RDS Extended Support — EOL is a hard
  auto-upgrade deadline, so plan earlier.
- **Source:** MariaDB maintenance policy + `references/mariadb-eol-calendar.md`.

## RDS for Db2 (`db2`) — IBM-licensed, no community track
- **Latest major on RDS:** the current RDS Db2 major (anchor path 11.5.9 -> 12.1). Confirm via the API.
- **Next major to watch:** per the **IBM Db2 roadmap** (continuous delivery /
  mod-pack model) and IBM's support lifecycle — there is no community release track.
  Where IBM has not published the next major, report "not yet announced."
- **Pre-test now:** IBM upgrade/migration notes for the target; confirm IBM
  Customer ID + Site ID are set in the parameter group (required for Db2 upgrades).
- **Source:** IBM Db2 support lifecycle docs + `references/db2-eol-calendar.md`.

## RDS for Oracle (`oracle-*`) — Oracle-licensed, no community track
- **Latest major on RDS:** the current RDS Oracle major (e.g. the latest offered of
  19c / 21c / 23ai). Confirm the offered majors and editions via the API.
- **Next major to watch:** per the **Oracle Database roadmap** and Oracle's
  Lifetime Support policy (Premier -> Extended -> Sustaining) — there is no
  community release track. Note that Oracle designates long-term vs innovation
  releases; plan to the long-term release. Where Oracle has not published/positioned
  the next major for RDS, report "not yet announced."
- **Pre-test now:** option-group contents (OEM, APEX, SQLT, Spatial/Locator) must be
  reinstalled across majors — validate target-version option availability; confirm
  licensing (BYOL/LI) and edition (some majors are Enterprise-Edition only); target
  RU should be same-month-or-later than the source RU. No in-place downgrade.
- **Source:** Oracle Database release/lifetime-support docs + `references/oracle-eol-calendar.md`.

## RDS for SQL Server (`sqlserver-*`) — Microsoft-licensed, no community track
- **Latest major on RDS:** the current RDS SQL Server major (e.g. the latest offered
  of 2019 / 2022 / 2025). Confirm the offered versions and editions via the API.
- **Next major to watch:** per the **Microsoft SQL Server product lifecycle**
  (Mainstream -> Extended support) and Microsoft's release roadmap — no community
  track. Within a major, the servicing model is cumulative updates (CUs). Where
  Microsoft has not published the next major for RDS, report "not yet announced."
- **Pre-test now:** confirm the next version is in the RDS upgrade matrix (no major
  skipping from very old versions); option-group features (audit, native
  backup/restore, TDE) must be re-bound to the target version; edition cannot change
  during an upgrade; review database compatibility level for the target.
- **Source:** Microsoft SQL Server lifecycle docs + `references/sqlserver-eol-calendar.md`.
