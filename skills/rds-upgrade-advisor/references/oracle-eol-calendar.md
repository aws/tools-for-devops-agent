# Oracle Database (RDS) Support-Date Calendar

Authoritative support dates, cross-referenced from AWS documentation and Oracle
support lifecycle (verified 2026-12-10). Oracle is RDS-only (no Aurora). RDS for
Oracle does NOT use RDS Extended Support; instead RDS tracks Oracle's own
Premier/Extended Support lifecycle and performs mandatory ("forced") upgrades as
a version nears its end-of-support date.

Version-major parsing: RDS reports Oracle `EngineVersion` like
`19.0.0.0.ru-2024-01.rur-2024-01.r1`; the major is the leading release number
(`19`, `21`, `26`). Common majors: 19c (long-term support), 21c (innovation),
26ai (latest, Enterprise Edition only). Engine identifiers: `oracle-ee`
(Enterprise), `oracle-se2` (Standard Edition 2), plus BYOL/LI
(`oracle-ee-cdb`, `oracle-se2-cdb` for the CDB architecture).

## RDS for Oracle (by major release)
Sources:
- https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_UpgradeDBInstance.Oracle.Overview.html
- https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_UpgradeDBInstance.Oracle.Major.html

| Major | RDS expected upgrade date: BYOL Premier Support or License Included (LI) | RDS expected upgrade date: BYOL Extended Support (extra cost) | Recommended target |
|-------|-----------------------------|-----------------------------|--------------------|
| 12.1  | deprecated (2022-07-31)     | n/a                         | 19c                |
| 12.2  | deprecated (2022-03-31)     | n/a                         | 19c                |
| 18c   | deprecated                  | n/a                         | 19c                |
| 19c   | 2029-12-31 (BYOL Premier; fees waived for Extended Support) and 2029-12-31 (LI) | 2032-12-31 (BYOL Extended Support or Unlimited License Agreement) | 26ai when a move is required; 19c is supported until then |
| 21c   | 2027-07-31                  | n/a (not available for Extended Support) | 26ai       |
| 26ai  | 2031-12-31 (BYOL Premier)   | to be announced             | (latest; Enterprise Edition only) |

Dates are the "expected date for upgrading to a newer version" in the AWS
"Support dates for major releases of RDS for Oracle" table (verified 2026-12-10).
They are the earliest date an upgrade might be required, not an exact cutoff.
AWS updates the table if it extends a version, so re-verify it before quoting
dates to a user. RDS notifies customers at least 12 months before a required major
upgrade. The licensing model (BYOL vs License Included) decides which 19c date
applies; if it is not known, give both and say so.

Classification: treat the first date column as end of standard support. Past that
date, a BYOL customer with Oracle Extended Support can stay on the version until the
second date at extra cost. That is an Oracle licensing arrangement, not RDS Extended
Support, so still report the database as DEPRECATED and mention the option.

## Supported major upgrade paths
Source: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_UpgradeDBInstance.Oracle.Major.html

| Current               | Supported upgrade targets |
|-----------------------|----------------------------|
| 12.1.0.2              | 12.2.0.1, 19c              |
| 12.2.0.1              | 19c                        |
| 18c                   | 19c                        |
| 19c (CDB)             | 21c, 26ai                  |
| 21c (CDB)             | 26ai                       |

Confirm with `aws rds describe-db-engine-versions --engine oracle-ee
--engine-version <v> --query "DBEngineVersions[*].ValidUpgradeTarget[*].EngineVersion"`.

## Notes
- A major upgrade must target a Release Update (RU) released in the SAME month or
  later than the source RU. Major downgrades are not supported.
- 19c is the long-term-support release and the usual landing target.
- Option groups and licensing (BYOL vs License Included) matter on every Oracle
  upgrade — a target-version option group must be prepared first (see the
  strategy skill). 26ai is Enterprise Edition only.
