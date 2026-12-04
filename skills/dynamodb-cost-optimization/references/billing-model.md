# DynamoDB Billing Model

Reference for how DynamoDB charges accrue and how to compute each cost. Load this
before computing any dollar figure, and when explaining a charge to the user.

Sources:
- [DynamoDB pricing for on-demand capacity](https://aws.amazon.com/dynamodb/pricing/on-demand/)
- [DynamoDB pricing for provisioned capacity](https://aws.amazon.com/dynamodb/pricing/provisioned/)
- [Evaluate your DynamoDB table's capacity mode](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/CostOptimization_TableCapacityMode.html)
- [Evaluate your DynamoDB table class selection](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/CostOptimization_TableClass.html)
- [DynamoDB reserved capacity](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/reserved-capacity.html)
- [Database Savings Plans](https://aws.amazon.com/savingsplans/database-pricing/)

All unit prices come from the Pricing API for the table's own Region (see
[data-collection.md](data-collection.md)). Never use a remembered price.

## What is billed

| Charge | Unit | Notes |
|--------|------|-------|
| On-demand reads | Read request unit (RRU) | One RRU is a strongly consistent read of up to 4 KB. An eventually consistent read is half an RRU. A transactional read is two RRUs. |
| On-demand writes | Write request unit (WRU) | One WRU is a write of up to 1 KB. A transactional write is two WRUs. |
| Provisioned reads | RCU-hour | Billed on capacity provisioned each hour, used or not |
| Provisioned writes | WCU-hour | Billed on capacity provisioned each hour, used or not |
| Storage | GB-month | Table plus all indexes. Standard-IA has a lower storage price and higher throughput prices. |
| Replicated writes (Global Tables) | rWCU-hour or replicated WRU | Billed in every replica Region, plus cross-Region data transfer |
| PITR | GB-month of table and LSI size | Recovery-window length does not change the price |
| On-demand backups | GB-month of backup storage | Includes backups that AWS Backup creates for the table |
| Restore and export | GB | Export to S3 requires PITR to be enabled at export time |
| DynamoDB Streams | Streams read request units | Reads by Lambda triggers are free |
| Kinesis Data Streams for DynamoDB | Change data capture unit | Plus the Kinesis stream's own charges |
| Contributor Insights | Rule-month plus events processed | Billed in CloudWatch. Throttled-keys mode bills only throttled requests. |

## Formulas

Use these formulas exactly. State every input in the finding.

`H` is the number of hours in the window. Prices: `p_rcu` and `p_wcu` per
capacity-unit-hour, `p_rru` and `p_wru` per request unit, `p_gb` per GB-month.

**Provisioned throughput cost for the window**

    cost_prov = Σ_hours (ProvisionedReadCapacityUnits_avg × p_rcu)
              + Σ_hours (ProvisionedWriteCapacityUnits_avg × p_wcu)

**On-demand cost of the same traffic**

    cost_od = (Σ ConsumedReadCapacityUnits) × p_rru
            + (Σ ConsumedWriteCapacityUnits) × p_wru

Consumed capacity units and request units are counted the same way, so the
consumed totals price directly at on-demand rates.

**Provisioned with auto scaling, for traffic now on on-demand**

    per hour: needed = max(min_capacity, (consumed_sum_hour / 3600) / target)
    cost_prov_as = Σ_hours (needed_read × p_rcu + needed_write × p_wcu)

Use `target = 0.70` (the console default) unless the user gives another. This ignores
scaling lag, so label the result as a simulation and set confidence no higher than
Medium.

**Provisioned utilization**

    utilization = Σ consumed_units / Σ_hours (provisioned_avg × 3600)

**Break-even utilization (computed per Region)**

    u_break_even_read  = p_rcu / (3600 × p_rru)
    u_break_even_write = p_wcu / (3600 × p_wru)

Below the break-even, on-demand costs less for that dimension. AWS guidance states
that on-demand costs less below about 35% average provisioned utilization. Cite that
guidance, but base the decision on the break-even computed from current prices.

**Monthly cost from a window**

    monthly = window_cost × (730 / H)

**Storage**

    storage_gb = (TableSizeBytes + Σ GSI IndexSizeBytes) / 1024^3
    cost_storage_month = storage_gb × p_gb

**Table class comparison**

    cost_std = billed Standard storage + throughput cost at Standard prices
    cost_ia  = storage_gb × p_gb_ia  + throughput cost at Standard-IA prices

Billed Standard storage applies the free 25 GB once per Region (see Free tier), so a
table that uses the allowance saves less by moving to Standard-IA.

AWS guidance: Standard-IA suits tables whose storage cost is about 50% or more of the
table's monthly cost.

## Eligibility rules

- **Reserved capacity:** provisioned, single-Region RCU and WCU on Standard-class
  tables and their GSIs, in the Region of purchase. Not available for rWCU,
  Standard-IA tables, or on-demand tables.
- **Database Savings Plans:** a 1-year commitment covering eligible DynamoDB usage,
  with up to 35% off. It cannot be combined with reserved capacity on the same
  workload.
## Free tier

Each month, per Region and per payer account, the DynamoDB free tier includes 25 WCU,
25 RCU, 25 GB of storage for **Standard-class** tables, 25 rWCU for global tables, and
2.5 million DynamoDB Streams read requests. The Pricing API shows this as a price tier
starting at zero (for example, storage is $0.00 for the first 25 GB-months).

- **Price savings at the margin.** The free allowance is shared by every table in the
  Region. Compute the Region's billed cost before and after a change, and report the
  difference. Capacity or storage that fits inside the free allowance saves $0 when
  removed.
- **Standard-IA gets no free storage.** Moving a table to Standard-IA removes it from
  the 25 GB Standard allowance. Include that in `cost_ia`.
- **On-demand requests are not free.** The allowance covers provisioned capacity only.
- **Linked accounts share the payer's allowance.** In a member account, state that the
  free tier may already be used by other accounts, and reconcile against Cost Explorer.
- Cost Explorer reports the billed amount after the free tier. Use it to check the
  computed figures.
