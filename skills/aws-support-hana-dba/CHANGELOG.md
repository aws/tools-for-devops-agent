# Changelog

## 1.0.0

- Initial release of the SAP HANA database administration skill for AWS Ops Agent (`aws-support-hana-dba`).
- `SKILL.md` is a router: connection-map step, routing table, safety contract, answer rules, "before you present", common wrong answers, severity and error handling.
- 55 read-only checks, each defined once, in seven chapters under `references/check-*.md`.
- Statements end with `|| echo "SQL_ERROR rc=$?"` so a failed statement shows its SQL code. The wrapper adds an SQL guard and a truncation marker once per script.
- Bundles (`first-look`, `memory`, `locks`, `sql`, `backup-capacity`, `config-drift`, `restart`) are defined in `run-protocol.md`: one approval per bundle.
- Database user and IAM setup are in `README.md`. The grant list is derived from the SQL of the checks.
- Findings catalog with stable IDs and severities, common wrong answers, severity definitions, related-skill fallbacks and a report template.
- `evals/` with trigger, negative and safety cases, and `.skilleval.yaml`. `evals/additional-permissions.json` lists the actions beyond the default role.
