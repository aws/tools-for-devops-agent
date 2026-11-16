# Changelog

## [0.1.0] - initial draft

### Added
- Read-only proactive upgrade planner for RDS for MySQL and Aurora MySQL.
- Parameter-group blocker detection against a curated catalog for the 8.0->8.4 and
  5.7->8.0 hops (API-detectable blockers plus the SQL-level checks that require a
  client-side pre-checker run).
- Upgrade-path / hop determination and LOW/MEDIUM/HIGH complexity scoring.
- Explicit hand-off to rds-upgrade-advisor for EOL dating, failed-upgrade
  precheck-log analysis, and upgrade-method selection.

### Not yet implemented
- Extended Support cost estimation.
- CloudWatch performance-risk assessment.
- evals (structure / best-practices / functional) — to be added before PR.
