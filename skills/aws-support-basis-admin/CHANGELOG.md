# Changelog

## 1.0.0

- Initial release of the SAP Basis administration skill for AWS Ops Agent (`aws-support-basis-admin`).
- `SKILL.md` is a router: connection-map step, routing table, safety contract, answer rules, "before you present", common wrong answers, severity and error handling.
- Read-only checks, each defined once, in seven chapters under `references/check-*.md`. HANA-side routing and SQL-guard rules are in `check-database-checks.md`.
- ABAP-table statements end with `|| echo "SQL_ERROR rc=$?"` so a failed statement shows its SQL code.
- Database user and IAM setup are in `README.md`. The read-only database user does not include user-master tables. The agent-role policy does not include `secretsmanager:GetSecretValue`, `ssm:SendCommand` or cost-management permissions.
- Findings catalog with stable IDs and severities, common wrong answers, severity definitions, related-skill fallbacks and a report template.
- `evals/` with trigger, negative and safety cases, and `.skilleval.yaml`. `evals/additional-permissions.json` lists the actions beyond the default role.
