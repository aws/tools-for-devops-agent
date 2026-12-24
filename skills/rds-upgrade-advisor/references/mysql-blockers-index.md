# MySQL Upgrade Blocker Catalog — index (per-hop modules)

Parameter-group settings and SQL-level conditions that block or change behavior on
a MySQL major upgrade, split into ONE module per hop. SKILL Step 6: determine the
hop from Phase 1, then load the matching module below.

**Adding a new major (e.g. 8.4 → 9.x) = add ONE module file here — no core edit.**

| Hop | Module |
|---|---|
| 5.7 → 8.0 | [mysql-blockers-5.7-to-8.0.md](mysql-blockers-5.7-to-8.0.md) |
| 8.0 → 8.4 | [mysql-blockers-8.0-to-8.4.md](mysql-blockers-8.0-to-8.4.md) |

Each module has two sections:
- **API-detectable** — found by reading the parameter group
  (`DescribeDBParameters` / `DescribeDBClusterParameters`).
- **Requires-SQL** — needs a client-side pre-checker run; cannot be confirmed from
  the control plane.

## Module contract (every hop module states this)
> **Pre-attempt heuristic — NOT authoritative.** A module flags likely blockers
> from the parameter group BEFORE any attempt. The authoritative pre-check is the
> engine's own dry-run (Phase 2: `PrePatchCompatibility.log` / `upgrade-prechecks.log`).
> Never report "safe to upgrade" from a module alone. Verify every entry against
> the MySQL release notes for the target major before relying on it —
> removed-parameter and reserved-keyword lists shift between releases.

## Shared notes
- MySQL Shell `util.checkForServerUpgrade()` is the primary client-side pre-checker;
  each hop has its own check set.
- `mysql_upgrade` is removed from 8.0.16+ (the server upgrades automatically).
- Aurora MySQL: read BOTH cluster and instance parameter groups; treat
  non-modifiable parameters as informational.
