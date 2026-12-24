# Engine-specific upgrade caveats (SKILL.md Phase 3 Step 3)

Load this when ranking upgrade methods in Phase 3. Include the caveats for the
database's engine in the strategy output. Read-only advice; never execute.

- **MySQL / Aurora MySQL**: upgrade read replicas BEFORE the source. Resolve all
  ERROR precheck findings first. Reserved-word + removed-syntax routines are the
  common blocker.
- **PostgreSQL / Aurora PostgreSQL**: in-Region read replicas upgrade
  AUTOMATICALLY with the primary (you CANNOT upgrade them first — the opposite of
  MySQL); Multi-AZ DB CLUSTER replicas are not auto-upgraded. Prepare a
  TARGET-version parameter group first. Upgrade EXTENSIONS (e.g. PostGIS) to a
  target-compatible version first. Clear prepared transactions, logical
  replication slots, `reg*` types, and invalid databases first.
- **MariaDB**: no major skipping — upgrade along the chain (10.5->10.6->10.11->
  11.4); 10.11/11.4 are LTS targets. No Aurora MariaDB. No Extended Support, so EOL
  is a hard auto-upgrade deadline. Remove removed system variables from the
  parameter group first.
- **Oracle**: NO Blue/Green. Prepare a TARGET-version OPTION GROUP matching the
  source options (OEM, APEX, SQLT, Spatial/Locator) first; options are
  uninstalled/reinstalled across majors. Target RU must be same-month-or-later than
  source RU. Honor licensing (BYOL/LI) and edition (26ai is EE-only). No downgrade.
- **SQL Server**: NO Blue/Green. Confirm the target is in the upgrade matrix
  (2016->2017/19/22/25; can't skip from 2008). Bind a target-version OPTION GROUP
  (audit, native backup/restore, TDE) and parameter group. Edition can't change
  during the upgrade. Review database compatibility level post-upgrade.
- **Db2**: NO Blue/Green. Supported major path 11.5.9 -> 12.1. Read replicas
  auto-upgrade WITH the source (like PostgreSQL, NOT MySQL). IBM Customer ID + Site
  ID must be set in the parameter group for Standard/Advanced upgrades. Community
  Edition is 12.1-only and compute-limited. No RDS Extended Support — IBM base EOS
  is the deadline. Pre-11.5 migrates in via backup/restore (not in-place).
