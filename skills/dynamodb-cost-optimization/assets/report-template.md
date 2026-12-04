# DynamoDB Cost Optimization Report Template

Output template for the Step 7 report artifact. Load this when generating the final
report so the structure, section order, and table schemas stay consistent.

Artifact naming: `dynamodb-cost-optimization-<account-id>-<YYYY-MM-DD>.md`
Example: `dynamodb-cost-optimization-123456789012-2026-11-19.md`

---

### Report Header

```
# Amazon DynamoDB Cost Optimization — <account-id>
Date: <YYYY-MM-DD> | Scope: <tables / Regions> | Analysis window: <start> to <end>
```

### Executive Summary

- Total DynamoDB spend in the window, from Cost Explorer, or "not available"
- Estimated total monthly saving from findings that are ready to act on
- Estimated monthly saving held in "needs review", shown separately
- Finding counts by severity
- Top 3 findings by estimated saving

### Spend Attribution

| Category | Window cost | Share |
|----------|-------------|-------|

Categories: read/write, storage, PITR/backup, replicated writes, streams, other.

| Table | Region | Mode | Class | Computed window cost | Share |
|-------|--------|------|-------|----------------------|-------|

Reconciliation: computed total vs Cost Explorer total, and the gap in percent.

### Savings Ranked

| # | Check | Table / index / replica | Region | Severity | Confidence | Current state | Recommendation | Evidence | Formula and prices | Est. monthly saving |
|---|-------|-------------------------|--------|----------|------------|---------------|----------------|----------|--------------------|---------------------|

Sort by estimated monthly saving, highest first. Include only findings the guardrails
did not downgrade.

### Needs Review

| # | Check | Table / index / replica | Est. monthly saving | Reason for review | Signal and value | Handoff |
|---|-------|-------------------------|---------------------|-------------------|------------------|---------|

### Could Not Evaluate

This section is required. List every non-empty reason code from the coverage matrix
here, written exactly as defined in SKILL.md (for example `SHORT_HISTORY` or
`NO_PRICE`). If every check was evaluated, write "None".

| Check | Table / index | Reason code | What would allow evaluation |
|-------|---------------|-------------|-----------------------------|

### Coverage Matrix

Required. One row per in-scope table. Each cell holds a finding number from the tables
above, "none", or a reason code. No cell may be empty.

| Table | §4.1 Idle | §4.2 GSI | §4.3 Backups | §4.4 Mode | §4.5 Scaling | §4.6 Max | §4.7 Class | §4.8 TTL | §4.9 Projection | §4.10 Replicas | §4.11 PITR | §4.12 CI/Kinesis | §4.13 Commit |
|-------|-----------|----------|--------------|-----------|--------------|----------|------------|----------|-----------------|----------------|------------|------------------|--------------|

### Priority Matrix

| # | Finding | Severity | Effort | Est. monthly saving |
|---|---------|----------|--------|---------------------|

### Next Steps

List actions in this order:
1. Remove waste (§4.1 to §4.3) after owner confirmation
2. Right-size capacity and auto scaling (§4.4 to §4.6), then observe for at least 14 days
3. Storage and feature changes (§4.7 to §4.12)
4. Commitments (§4.13), sized to the post-change baseline

### Appendix — Reference Links

- [DynamoDB cost optimization](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-cost-optimization.html)
- [Evaluate your DynamoDB table's capacity mode](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/CostOptimization_TableCapacityMode.html)
- [Evaluate your DynamoDB table class selection](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/CostOptimization_TableClass.html)
- [DynamoDB reserved capacity](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/reserved-capacity.html)
- [Database Savings Plans](https://aws.amazon.com/savingsplans/database-pricing/)
- [DynamoDB pricing](https://aws.amazon.com/dynamodb/pricing/)
