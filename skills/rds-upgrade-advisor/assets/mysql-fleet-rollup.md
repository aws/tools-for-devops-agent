# MySQL / Aurora MySQL Fleet Roll-up Format

Adds a fleet layer on top of the per-database upgrade-readiness output for
account-wide audits. Always show Tier 1 and Tier 2; offer Tier 3 on demand.

## Tier 1 — Executive summary (always first)
Account x region x version distribution, with status counts and total Extended
Support exposure.

```
| Account      | Region     | 5.7 | 8.0 | 8.4 | Total | Status           | ES $/month |
|--------------|------------|-----|-----|-----|-------|------------------|------------|
| 123456789012 | eu-west-1  |  0  | 10  | 25  |  35   | 8 avail, 2 stop  | $2,400     |
| 123456789012 | us-east-1  |  0  |  2  |  8  |  10   | 2 available      | $580       |
| TOTAL        |            |  0  | 15  | 40  |  55   | 10 avail, 5 stop | $3,272     |
```
Use placeholder account IDs in any shared artifact. ES $ from Step 9 (billed-status
instances only; mark illustrative if the rate was not sourced).

## Tier 2 — Priority list
In-scope databases (needing upgrade) ordered by: nearest deadline, then highest
cost exposure, then complexity.

```
| # | Database        | Ver | Target | Deadline   | Complexity | ES $/mo | Blockers |
|---|-----------------|-----|--------|------------|------------|---------|----------|
| 1 | prod-orders     | 8.0 | 8.4    | 2026-07-31 | HIGH       | $584    | 2 BLOCKER|
| 2 | prod-billing    | 8.0 | 8.4    | 2026-07-31 | MEDIUM     | $292    | 0        |
```

## Tier 3 — Action cards (on demand)
Per-database detail: path + hops, parameter group(s), detected blockers
(BLOCKER -> WARN -> NOTICE with fixes), outstanding SQL checks, complexity
rationale, perf-risk flags, ES cost formula, snapshot-readiness, and the 8.4
param-prep card. Do NOT auto-expand Tier 3 when more than 10 databases need
upgrade — list them in Tier 2 and offer cards on request.

## Pattern detection (surface in Tier 1)
Scan the in-scope set for groupings that let fixes batch:
- **Shared parameter group** — one custom group attached to many databases: fix
  once, apply widely (and one blocker hits all of them).
- **Account / region concentration** — most exposure in one account or region.
- **Environment clustering** — prod vs staging vs dev naming; sequence non-prod
  first to rehearse the prod upgrade.
