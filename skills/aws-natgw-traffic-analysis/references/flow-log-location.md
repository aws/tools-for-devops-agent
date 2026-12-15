# Flow Log Location

Use this when the user asks about a NAT Gateway but hasn't supplied flow log data. Find out whether flow logs exist for the NAT Gateway, where they are delivered, and how to read them, before running any query.

## Step 1 — Get the NAT Gateway's network interface, addresses, subnet, and VPC

```
aws ec2 describe-nat-gateways --region <region> --nat-gateway-ids <nat-gw-id>
aws ec2 describe-vpcs --region <region> --vpc-ids <vpc-id>
```

Record:

- `natGatewayAddresses[].networkInterfaceId` — the NAT Gateway ENI. Every flow-log query in this skill must be filtered to it.
- **Every** `natGatewayAddresses[].privateIp`. A NAT Gateway can have more than one private IP; the default-format queries in Step 3 need all of them.
- `subnetId`, `vpcId`, and `availabilityMode` (`zonal` or `regional`).
- Every CIDR block of the VPC (`cidrBlockAssociationSet[].cidrBlock`), including secondary CIDRs.

If `availabilityMode` is `regional`, the gateway is not tied to one network interface and logs differently. Use [Regional NAT Gateways](#regional-nat-gateways) below instead of the ENI-based queries.

## Step 2 — Find flow logs that capture the NAT Gateway ENI

Flow logs can be created on a network interface, a subnet, or a VPC. A subnet-level or VPC-level flow log also captures the NAT Gateway ENI, and VPC-level flow logs delivered to a central S3 bucket are a common setup. Check all three levels:

```
aws ec2 describe-flow-logs --region <region> --filter Name=resource-id,Values=<nat-eni-id>
aws ec2 describe-flow-logs --region <region> --filter Name=resource-id,Values=<subnet-id>
aws ec2 describe-flow-logs --region <region> --filter Name=resource-id,Values=<vpc-id>
```

For each flow log found, record:

| Field | Why it matters |
|---|---|
| `logDestinationType` | `cloud-watch-logs`, `s3`, or `kinesis-data-firehose` — decides how to read the data (Step 3) |
| `logGroupName` / `logDestination` | Where the records are |
| `logFormat` | Which fields exist, and so which query to run (Step 3) |
| `trafficType` | `ALL` is needed; `ACCEPT`-only is fine for volume; `REJECT`-only is not usable for this analysis |
| `flowLogStatus`, `deliverLogsStatus` | An inactive or failing flow log may have gaps |
| `creationTime` | How far back the data can go (feeds the analysis-window check) |

If more than one flow log covers the ENI, prefer the most specific level (ENI, then subnet, then VPC) and say which one you used. Prefer a flow log whose format has `pkt-srcaddr`, `pkt-dstaddr`, and `flow-direction` over one that doesn't.

## How a NAT Gateway ENI logs one flow

The NAT Gateway ENI records each flow as four legs. On this interface, `dstaddr` is **not** the destination for download traffic (Hard Rule 15):

| Leg | `srcaddr` | `dstaddr` | `pkt-srcaddr` | `pkt-dstaddr` | `flow-direction` |
|---|---|---|---|---|---|
| Inside, upload (sender → NAT) | inside IP | NAT private IP | inside IP | **remote** | ingress |
| Outside, upload (NAT → internet) | NAT private IP | **remote** | NAT private IP | remote | egress |
| Outside, download (internet → NAT) | **remote** | NAT private IP | remote | NAT private IP | ingress |
| Inside, download (NAT → sender) | NAT private IP | inside IP | **remote** | inside IP | egress |

Source: [Traffic through a zonal NAT gateway](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs-records-examples.html#flow-log-example-nat) in the Amazon VPC User Guide.

Grouping by `dstaddr` puts download bytes on the NAT Gateway's own private IP and on inside addresses — for download-heavy traffic, most of the bytes. Count each flow once by keeping only one pair of legs:

- **Custom format with `pkt-srcaddr`, `pkt-dstaddr`, and `flow-direction` (preferred):** keep the two **inside** legs, where the packet address differs from the interface address. Egress rows are downloads (`pkt-srcaddr` = remote, `pkt-dstaddr` = inside IP). Ingress rows are uploads (`pkt-srcaddr` = inside IP, `pkt-dstaddr` = remote). These rows also tie each remote to the inside IP that sent the flow.
- **Default format (fallback):** keep the two **outside** legs: rows where one side is a NAT Gateway private IP and the other side is outside the VPC CIDRs. The remote is the side that isn't the NAT Gateway's IP. The destination breakdown is complete, but the logs can't say which instance sent each flow. Say so in the findings, and recommend adding `pkt-srcaddr`, `pkt-dstaddr`, and `flow-direction` to the flow log for a full run.

## Step 3 — Read the records by destination type

### CloudWatch Logs

Each network interface has its own log stream in the flow log's log group. Find the NAT Gateway ENI's stream first, then limit every query to it rather than scanning the whole VPC:

```
aws logs describe-log-streams --log-group-name <log-group> --log-stream-name-prefix <nat-eni-id>
```

`@logStream` is a default field index for log groups in the Standard log class, so `filterIndex @logStream in [...]` scans only that stream. For a log group in another class, use `filter @logStream in [...]` instead. If no stream matches the ENI ID, filter on the interface ID field instead and say so.

**Custom format with the packet fields.** Logs Insights doesn't discover custom-format fields. Use `parse @message` with the field order from `logFormat`. For example, for the default fields followed by `pkt-srcaddr pkt-dstaddr flow-direction`:

```
filterIndex @logStream in ["<nat-eni-log-stream>"]
| parse @message "* * * * * * * * * * * * * * * * *" as version, accountId, interfaceId, srcaddr, dstaddr, srcport, dstport, protocol, packets, bytes, start, end, action, logStatus, pktsrc, pktdst, flowdir
| filter (flowdir = "egress" and pktsrc != srcaddr) or (flowdir = "ingress" and pktdst != dstaddr)
| stats sum(bytes) as totalBytes by flowdir, pktsrc, pktdst
| sort totalBytes desc
| limit 10000
```

Match the `parse` pattern and names to the actual `logFormat`. Read egress rows as downloads and ingress rows as uploads, as in the table above.

**Default format (fallback).** Logs Insights discovers the default fields automatically (`interfaceId`, `srcAddr`, `dstAddr`, `bytes`, and others). Run one query per direction, listing **every** NAT Gateway private IP and **every** VPC CIDR:

```
filterIndex @logStream in ["<nat-eni-log-stream>"]
| filter srcAddr in ["<nat-private-ip-1>", "<nat-private-ip-2>"]
| filter not isIpInSubnet(dstAddr, "<vpc-cidr-1>") and not isIpInSubnet(dstAddr, "<vpc-cidr-2>")
| stats sum(bytes) as uploadBytes by dstAddr
| sort uploadBytes desc
| limit 10000
```

```
filterIndex @logStream in ["<nat-eni-log-stream>"]
| filter dstAddr in ["<nat-private-ip-1>", "<nat-private-ip-2>"]
| filter not isIpInSubnet(srcAddr, "<vpc-cidr-1>") and not isIpInSubnet(srcAddr, "<vpc-cidr-2>")
| stats sum(bytes) as downloadBytes by srcAddr
| sort downloadBytes desc
| limit 10000
```

The first query gives upload bytes by remote (`dstAddr`); the second gives download bytes by remote (`srcAddr`). Add the two for total bytes per remote. Warn that the logs can't say which instance sent each flow.

**Result limits.** A Logs Insights query returns up to the `limit` you set; it can return up to 100,000 rows, read in pages of up to 10,000 ([CloudWatch Logs announcement](https://aws.amazon.com/about-aws/whats-new/2026/05/cloudwatch-logs-query-results/)). If a query returns exactly as many rows as its limit, the list is truncated. On a busy gateway, run one query per hour of the analysis window and add the results up, rather than one query over the whole window. Never present a truncated list as complete.

Run every query over the analysis window chosen in Step 2 of the main procedure, not a default short window.

### Amazon S3

The default DevOps Agent role can't read S3 objects or run Athena queries. Both are opt-in permissions the customer must add to the agent role (`s3:GetObject` and `s3:ListBucket` on the flow-log bucket, `kms:Decrypt` if the bucket is encrypted with a customer managed key, or `athena:StartQueryExecution` with a workgroup that uses managed query results). Handle S3 in this order:

1. **An existing Athena table over the flow-log bucket.** If the customer already has one and the agent can query it, read the table schema first — column names depend on how the table was defined. Don't create tables or other catalog objects. Apply the same leg selection as above, filtered to the NAT Gateway ENI and the analysis window:
   - With the packet fields:
     ```
     SELECT flow_direction, pkt_srcaddr, pkt_dstaddr, SUM(bytes) AS total_bytes
     FROM <flow_log_table>
     WHERE interface_id = '<nat-eni-id>' AND <partition or time filter for the window>
       AND ((flow_direction = 'egress' AND pkt_srcaddr <> srcaddr)
         OR (flow_direction = 'ingress' AND pkt_dstaddr <> dstaddr))
     GROUP BY flow_direction, pkt_srcaddr, pkt_dstaddr
     ORDER BY total_bytes DESC
     ```
   - Default format: two queries, as in the Logs Insights fallback — `srcaddr` in the NAT Gateway's private IPs and `dstaddr` outside the VPC CIDRs (uploads, grouped by `dstaddr`), then `dstaddr` in the NAT Gateway's private IPs and `srcaddr` outside the VPC CIDRs (downloads, grouped by `srcaddr`).
2. **No table, or no permission.** Don't try to read the raw objects one by one. A week of flow logs for a busy NAT Gateway is thousands of compressed objects. Tell the user where the flow logs are (bucket and prefix), and give two options:
   - add the opt-in permissions above and point the skill at an Athena table; or
   - provide a per-remote summary from their own query, using the leg selection above, over the window.
3. Until data arrives, answer from the configuration checks that don't need flow logs (Gateway Endpoints, Interface Endpoints, peering and route tables) and say the traffic breakdown is pending.

### Kinesis Data Firehose

The records are delivered to wherever the Firehose stream sends them (often S3 or a third-party tool). The agent can't read the stream itself. Tell the user where the stream delivers, and ask for a per-remote summary built with the leg selection above.

## Step 4 — Check the log format has what the analysis needs

| Format has | What to run | What the findings can say |
|---|---|---|
| `pkt-srcaddr`, `pkt-dstaddr`, `flow-direction`, `bytes` | Inside-leg query | Bytes by remote, direction, and the inside IP that sent them |
| Default fields only (`srcaddr`, `dstaddr`, `bytes`, `interface-id`) | Outside-leg fallback | Bytes by remote and direction; **not** which instance sent each flow |
| No `bytes`, or no `srcaddr`/`dstaddr` | Nothing | The traffic breakdown can't be computed — say so and recommend a flow log with the fields above |

Also useful: `start`/`end` (time window), `traffic-path`. The `pkt-src-aws-service` and `pkt-dst-aws-service` fields may be present. Don't attribute traffic from them (Hard Rule 13).

## Step 5 — Check coverage against the NAT Gateway's CloudWatch metrics

Compare the bytes the queries kept with the NAT Gateway's own CloudWatch metrics (statistic Sum) for the **same** window and direction:

| Query | Upload compares with | Download compares with |
|---|---|---|
| Inside legs (packet fields) | `BytesInFromSource` | `BytesOutToSource` |
| Outside legs (default format) | `BytesOutToDestination` | `BytesInFromDestination` |

Report coverage as kept GB, the CloudWatch GB, and the percent. Coverage close to, but not exactly, 100% is normal. Well below that points to a cause to name: a truncated result set, a log stream left out, `SKIPDATA` records, an `ACCEPT`-only or partly failing flow log, or a window that doesn't match the metrics.

## Step 6 — No flow logs exist

If no flow log covers the NAT Gateway ENI at any level:

- Say so plainly, and give the enable command as a **recommendation** (this skill never creates resources). Include the packet fields so the first run can tie remotes to the instances that sent them:
  ```
  aws ec2 create-flow-logs --resource-type NetworkInterface --resource-ids <nat-eni-id> \
    --traffic-type ALL --log-destination-type cloud-watch-logs \
    --log-group-name <log-group> --deliver-logs-permission-arn <role-arn> \
    --log-format '${version} ${account-id} ${interface-id} ${srcaddr} ${dstaddr} ${srcport} ${dstport} ${protocol} ${packets} ${bytes} ${start} ${end} ${action} ${log-status} ${pkt-srcaddr} ${pkt-dstaddr} ${flow-direction}'
  ```
  Tell the user to wait at least 7 days before analysis.
- In the meantime, report only what doesn't need flow logs: the NAT Gateway's CloudWatch byte metrics (when traffic flows and how much), and the configuration checks (Gateway Endpoints, Interface Endpoints, peering, route tables). Don't categorize destinations without flow-log data.

## Regional NAT Gateways

A regional NAT Gateway (`availabilityMode` = `regional`) logs differently from a zonal one ([flow log record fields](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html), [regional NAT gateway example](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs-records-examples.html#flow-log-example-regional-nat)):

- Its records show `-` for `interface-id` and `subnet-id`. The `resource-id` field carries the NAT Gateway ID. `resource-id` exists only in a custom format that includes it.
- The inside legs already show the real addresses: `srcaddr` is the sender and `dstaddr` the final destination on uploads, and `srcaddr` is the remote on downloads. The outside legs show the NAT Gateway's public IP.
- The ENI-based leg selection above does not apply. Don't filter to an ENI or its log stream.

Query the VPC-level flow log, filtered to `resource-id` = the NAT Gateway ID, and keep only the inside legs: rows where one side is in the VPC CIDRs. Uploads are rows with `srcaddr` in the VPC (remote = `dstaddr`). Downloads are rows with `dstaddr` in the VPC (remote = `srcaddr`). These rows also show which inside IP sent each flow.

If the format has no `resource-id`, rows with `interface-id` = `-` belong to regional NAT Gateways. Use that filter only when the flow log covers a single VPC with one regional NAT Gateway, and say so. Otherwise say the gateway's traffic can't be separated, and recommend adding `resource-id` to the format.

For the coverage check, regional NAT Gateway metrics use the `NatGatewayId` and `AvailabilityZone` dimensions together ([NAT gateway metrics](https://docs.aws.amazon.com/vpc/latest/userguide/metrics-dimensions-nat-gateway.html)); sum across zones, and compare the kept inside legs with `BytesInFromSource` and `BytesOutToSource`.

## Output for this step

State in the findings:

- where the data came from — the log group, the S3 location with the Athena table, or a user-supplied file — and the flow-log level (ENI, subnet, or VPC);
- that every query was limited to the NAT Gateway ENI (or, for a regional NAT Gateway, its `resource-id`), and which legs were kept;
- the coverage figure from Step 5;
- for a default-format run, that the logs can't say which instance sent each flow.
