# Changelog

## 1.0.0

- Initial version
- Guided IDR workload onboarding: workload discovery, alarm coverage review, integration path selection, `awsidr` command generation, plan validation, and hand-off
- Read-only: the operator runs the generated `awsidr` commands; the skill never creates alarms, deploys stacks, or opens a support case
- `awsidr` config templates match the CLI's unattended-mode schema; every config is generated with `"dry_run": true`
- Reference guides for workload discovery, alarm coverage, APM integration paths, and `awsidr` CLI commands
