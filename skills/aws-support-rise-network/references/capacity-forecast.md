# Capacity forecast: will the links to RISE carry the next peak

Use when the user asks whether the network to RISE has enough bandwidth: before a month-end, quarter-end or year-end close, a go-live, a migration wave or a new interface. It reads up to 60 days of hourly CloudWatch data for each link on the RISE path, fits a straight-line trend to the hourly peaks, and reports headroom and when the peak reaches 80% of the link's limit. It changes nothing and buys nothing.

## 1. Inputs

| Input | From |
|---|---|
| The links that carry RISE traffic: the RISE-facing Transit Gateway attachment, each VPN tunnel, Direct Connect connections, a NAT gateway if integrations use it, the busiest source instances | The connection map |
| Up to 60 days of hourly data per link and direction: `BytesIn`, `BytesOut`, `PacketsIn`, `PacketsOut` (Transit Gateway); `TunnelDataIn`, `TunnelDataOut` (each VPN tunnel); `ConnectionBpsEgress`, `ConnectionBpsIngress` (Direct Connect) | `check_capacity_trend` (3600-second period, at most 1,440 data points per call) |
| The limit of each link, with its source | The table in `check_capacity_trend`, `check_direct_connect` (`Bandwidth`), `check_zone_placement` (`BaselineGbps`) |
| Forecast horizon | The user, as a whole number of days from 1 to 30. Default 30. A longer request is cut to 30 days, and the answer says so |
| Known synthetic or one-off load: load tests, migration runs, generated traffic | Ask the user once. List those periods; the trend then reflects them and not production growth |

## 2. Method

- [ ] Step 1: For each link and direction, convert each hourly value to a rate. Bytes metrics: `bit/s = Sum * 8 / 3600`. Direct Connect `ConnectionBps*` is already bits per second: use `Maximum`.
- [ ] Step 2: Record the history used: start and end UTC time, number of days, the number of missing hourly data points and the missing share of the hours expected over that history, per metric source.
- [ ] Step 3: Classify confidence: **NA** if the history is shorter than 14 days; otherwise **Low** if more than 10% of the hourly data points are missing; otherwise **Medium** if the history is 14 to 29 days; otherwise **High** (30 days or more, at most 10% missing).
- [ ] Step 4: If confidence is NA, do not forecast. Report the history length and the 14-day minimum, the current throughput (the most recent complete hour), the observed peak (the highest hour) and the headroom, and stop.
- [ ] Step 5: Fit a least-squares straight line to the hourly values, `rate(hour) = a + b * hour`, and project it over the horizon. Report the slope per 30 days. An hourly average hides spikes inside the hour: say so, and for a link near its limit also read the last 5 days at a 300-second period and report the highest 5-minute rate.
- [ ] Step 6: Headroom per link uses the direction with the higher peak: `headroom % = (limit - peak) / limit * 100`, rounded to one decimal place.
- [ ] Step 7: At risk when the observed peak, or the forecast within the horizon, reaches 80% of the limit. Give the projected UTC date and time of the crossing, or say the threshold is already reached.
- [ ] Step 8: If the limit is unknown, name the link, say the limit is unknown, report the peak (and forecast) without a headroom percentage, and do not flag it as at risk.
- [ ] Step 9: Check business peaks: compare the peaks on the last working days of each month with the other days. If month-end peaks are higher, say that the straight line underestimates them.

## 3. Thresholds (defaults)

| Result | Severity | Meaning |
|---|---|---|
| Headroom 50% or more, no crossing within the horizon | Pass | Room for growth |
| Headroom 20% to 50% | MEDIUM | Plan within the next review |
| Peak at or above 80% of the limit now, or forecast to reach it within the horizon | HIGH | Plan capacity before the next peak |
| Peak at or above 100% of a hard limit (for example a VPN tunnel) in any hour | CRITICAL | The link already queues or drops at peak |

80% is a common planning threshold, not an AWS or SAP rule. Use the customer's threshold if given.

## 4. Things that limit before the link does

- **A single VPN tunnel.** A standard tunnel carries up to 1.25 Gbps and 140,000 packets per second. Check `PacketsIn` and `PacketsOut` as well as bytes. With static routing all traffic uses one tunnel, and the busy tunnel can change over time: read both. ECMP across tunnels needs BGP and a Transit Gateway.
- **The source instance.** An instance above its `BaselineGbps` is limited by the instance. `probe_host_network` shows the ENA allowance counters.
- **A Direct Connect LAG at its minimum links.** Losing one member reduces bandwidth and can take the LAG down.
- **Failover capacity.** If the backup path is a VPN, the Direct Connect peak must fit the VPN. Say whether failover would carry it.
- **Service Quotas.** If the Agent Space role cannot read Service Quotas, use the documented limits and name that source.

## 5. Report

1. Verdict, one line: enough headroom, plan within the review, or plan before the next peak, with the link that limits first.
2. Per link and direction: link id, Region, limit and its source, observed peak (bit/s, UTC hour), current throughput, forecast peak at the horizon, headroom %, slope per 30 days, projected 80% crossing, confidence.
3. History used: start, end, days, missing data points and missing share, per source.
4. Synthetic or one-off load periods, or "none reported".
5. Failover check: does the peak fit the backup path.
6. "RISE-side capacity (the SAP front door, load balancer and SAP hosts behind the connection point) is not visible from the customer side; raise it with SAP if the forecast is close to a limit."
7. Not read and why (missing metrics, links not in the map, denied calls).
8. Next step and owner. Describe the capacity options (more tunnels with BGP and ECMP, a larger Direct Connect connection, a second connection, a larger instance) in words, naming the resource. The agent changes nothing.
