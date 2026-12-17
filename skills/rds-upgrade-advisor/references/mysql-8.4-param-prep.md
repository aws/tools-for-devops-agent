# MySQL 8.4 Target Parameter-Group Prep Card

MySQL 8.4 requires a parameter group in the `mysql8.4` family — the existing
`mysql8.0` group cannot be reused. Prepare and validate the target group BEFORE the
upgrade window.

## Steps for the action card
1. Create a new parameter group in family `mysql8.4` (Aurora: the matching Aurora
   MySQL target family).
2. Copy the custom (user-set) values from the current group into the new group.
   A new group starts from the engine defaults. Nothing carries over automatically,
   so a value you set explicitly (for example `innodb_io_capacity = 400`) reverts to
   the new 8.4 default unless you copy it. State this for each user-set value.
3. For each default that changes in 8.4 (below), decide: **pin** the old value or
   **accept** the new default — and record the decision.
4. Validate the group has no removed/renamed parameters (cross-check the BLOCKER
   catalog) before attaching it during the upgrade.

## Defaults that change in 8.4 (review each)
| Parameter | 8.0 default | 8.4 default | Why it matters |
|---|---|---|---|
| `innodb_adaptive_hash_index` | ON | OFF | May affect read performance — pin ON if the workload benefits from AHI. |
| `innodb_change_buffering` | ALL | NONE | Write-heavy workloads may see more I/O — pin ALL if needed. |
| `innodb_io_capacity` | 200 | 10000 | Large jump can cause an I/O burst — pin the old value if ReadIOPS is already high. |
| `innodb_io_capacity_max` | 2000 | 2x `innodb_io_capacity` | Scales with the above. Treat any computed value as unconfirmed and verify it in the AWS parameter documentation. |
| `temptable_max_ram` | 1 GiB | 3% of total memory, min 1 GiB, max 4 GiB | Small instances keep 1 GiB; larger ones can get up to 4 GiB. Pin 1 GiB only if you need the old behavior. |
| `temptable_max_mmap` | 1 GiB | 0 | mmap temp files are disabled by default. |
| `temptable_use_mmap` | ON | OFF | Temp tables that outgrow `temptable_max_ram` spill to InnoDB on-disk temp tables instead of mmap files. Review for temp-heavy workloads. |

## Card template
```
Parameter group preparation — <db-id>
  Current group: <name> (family: mysql8.0)  [non-default]
  Action: create <name>-84 in family mysql8.4, copy custom values
  Defaults changing in 8.4 — decision needed (pin vs accept):
    innodb_adaptive_hash_index  ON -> OFF   [decision: ____]
    innodb_change_buffering     ALL -> NONE [decision: ____]
    innodb_io_capacity          200 -> 10000[decision: ____]
    temptable_max_ram           1GB -> 3% (1-4GB) [decision: ____]
    temptable_max_mmap          1GB -> 0   [decision: ____]
    temptable_use_mmap          ON -> OFF   [decision: ____]
```

Reference: AWS "Working with parameter groups" documentation — confirm the current
8.4 default list there before relying on any single row above.
