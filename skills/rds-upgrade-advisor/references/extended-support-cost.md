# RDS Extended Support — Cost-of-Inaction Estimate (MySQL / Aurora MySQL)

Estimates the monthly cost of staying on a version past its end of standard
support, so the readiness output can rank by cost exposure. Compute every figure
(show formula + inputs); never estimate mentally.

## Rate — do NOT hardcode
RDS Extended Support is billed per vCPU-hour and the rate changes by region, engine,
and year. Do NOT call the AWS Price List API (`pricing:GetProducts`): this skill's
read-only policy does not grant it. If the RDS pricing page or documentation you can
read states the rate, use it and cite it. Otherwise use the illustrative rate below,
mark every figure **illustrative**, and tell the user to confirm the rate in the AWS
Pricing Calculator. Do not retry or work around a denied call.

- Year 1–2: one rate (illustrative only, verify: ~$0.10/vCPU-hour for MySQL in many regions).
- **Year 3: the rate doubles.** Always state which year's rate was applied.

## Core formula
```
monthly_cost = total_vCPUs x rate_per_vCPU_hour x 730
```
`730` = average hours per month.

## vCPU count by deployment (sum the whole upgrade group)
Extended Support bills every billed instance in the group — primary, standby, and
each read replica (and its standby).

| Deployment | total_vCPUs |
|---|---|
| Single-AZ (SAZ) | instance vCPUs |
| Multi-AZ (MAZ) | instance vCPUs x 2 (primary + standby) |
| MAZ primary + SAZ replica | (instance vCPUs x 2) + replica vCPUs |
| MAZ primary + MAZ replica | (instance vCPUs x 2) + (replica vCPUs x 2) |
| SAZ primary + SAZ replica | instance vCPUs + replica vCPUs |

Check `readReplicaDBInstanceIdentifiers` on the primary and `multiAZ` on both the
primary and each replica before summing.

## vCPU map (common classes — extend as needed)
```
db.t3/t4g.micro|small|medium|large = 2
db.m5/m6g/m7g.large   = 2    db.r5/r6g/r7g.large   = 2
db.m5/m6g/m7g.xlarge  = 4    db.r5/r6g/r7g.xlarge  = 4
db.m5/m6g/m7g.2xlarge = 8    db.r5/r6g/r7g.2xlarge = 8
db.m5.4xlarge = 16           db.r5.4xlarge = 16
```
If a class is not listed, read its vCPU count from the instance-type documentation
rather than guessing.

## Billed status
Only compute cost for instances in a BILLED state: `available`, `backing-up`,
`modifying`, `maintenance`, `storage-optimization`, `upgrading`. Stopped instances
(`stopped`, `stopping`, `starting`) incur storage charges only — but note they WILL
incur Extended Support charges if started after end of standard support without
upgrading. `failed` / `incompatible-*` / `deleting` are not billed.

## Worked example (illustrative rate $0.10/vCPU-hour, Year 1–2)
```
db.r5.xlarge = 4 vCPUs
  SAZ:                4  x $0.10 x 730 = $292 / month
  MAZ:                8  x $0.10 x 730 = $584 / month
  MAZ + SAZ replica: 12  x $0.10 x 730 = $876 / month
  MAZ + MAZ replica: 16  x $0.10 x 730 = $1,168 / month
```
Flag: "Extended Support pricing is approximate — verify exact regional rates in the
AWS Pricing Calculator. Year-3 pricing doubles."

## Output
Report per-database monthly exposure and the total across the in-scope fleet, each
with its formula, inputs, applied rate, and the rate's source (or the illustrative
marker).
