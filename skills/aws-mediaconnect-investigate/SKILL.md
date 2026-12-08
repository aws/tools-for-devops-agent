---
name: aws-mediaconnect-investigate
description: >-
  Deep investigation of a single AWS Elemental MediaConnect flow. Use when a customer reports a
  MediaConnect problem or when evidence in a media pipeline investigation points at the
  contribution/transport layer: source disconnections, packet loss, zero or degraded source
  bitrate, entitlement issues between accounts, bridge/gateway faults, or router problems. Covers
  source connectivity, a mandatory loss gate (SourceNotRecoveredPackets before any verdict),
  protocol-aware packet loss (ARQ/FEC recovery layering), TR 101 290
  transport stream health, per-output delivery, content quality monitoring, entitlement
  verification, bridge/gateway inspection, and router diagnostics. MediaConnect emits no
  CloudWatch Logs, so diagnosis works from CloudWatch metrics, describe-flow error messages, and
  EventBridge events. Not for MediaLive encoding faults or MediaPackage packaging faults;
  investigate those layers with aws-medialive-investigate or aws-mediapackage-investigate.
metadata:
  author: blends
  version: "1.0.0"
  summary: "Read-only investigation of a MediaConnect flow or Router path: source loss, packet recovery, TR 101 290 health, entitlements, bridges and gateways."
  aws-devops-agent-skills.agent-types: "CHAT, INCIDENT_RCA"
  aws-devops-agent-skills.aws-services: "AWS Elemental MediaConnect"
  aws-devops-agent-skills.technical-domains: "Operations, Observability"
---
# MediaConnect Deep Investigation

## Purpose

Perform a comprehensive investigation of a single MediaConnect flow when either:
1. Evidence from a broader media pipeline investigation points at the contribution/transport layer
2. The customer asks specifically about a MediaConnect flow issue

This skill goes deeper than a metric snapshot — it layers
protocol-aware analysis, transport stream health checks, per-output inspection,
and checks surfaces unique to MediaConnect (entitlements, bridges, routers,
EventBridge events).

## Critical constraint: NO native CloudWatch Logs

MediaConnect does NOT emit CloudWatch Logs. Unlike MediaLive (which has encoder
logs) or MediaPackage (which has access logs), MediaConnect has zero log output.

The only log-equivalent diagnostic surfaces are:

1. **`describe-flow` → `Messages.Errors[]`** — Active error messages on the flow
2. **EventBridge events** (source: `aws.mediaconnect`) — State change and health events
3. **CloudWatch metrics** — The primary diagnostic surface

Always report this asymmetry explicitly:
```
DATA GAP: MediaConnect has no native CloudWatch Logs. Diagnostic surfaces
are limited to: CloudWatch metrics, describe-flow Messages.Errors[], and
EventBridge events (if a rule forwarding "aws.mediaconnect" exists).
```

## Prerequisites

- Flow ARN known (from the customer, or by enumerating with `aws mediaconnect list-flows`)
- Time window established (the customer's impact window, or the anomaly window
  observed in CloudWatch)
- Evidence of a MediaConnect anomaly, OR direct customer request to investigate
  a specific flow

## Investigation checklist

Copy this list into your working notes and tick each step as you complete it. Run the
steps in order; skip a conditional step only when its condition says so, and say so.

- [ ] Step 1: Flow state and error messages
- [ ] Step 2: Source connectivity analysis (ends with the loss gate; no verdict before it)
- [ ] Step 3: Packet loss analysis (protocol-layered; mandatory, never skipped)
- [ ] Step 4: Transport stream health (TR 101 290)
- [ ] Step 5: Per-output health
- [ ] Step 6: Content quality monitoring
- [ ] Step 7: Entitlement verification (if applicable)
- [ ] Step 8: Bridge and gateway inspection (if applicable)
- [ ] Step 9: Router inspection (if applicable)
- [ ] Step 10: EventBridge event check
- [ ] Step 11: Compile findings

## Step 1: Flow state and error messages

```
aws mediaconnect describe-flow --flow-arn $FLOW_ARN \
  --no-cli-pager --output json
```

Extract and evaluate:

Table: [Step 1: Flow state and error messages](references/lookup-tables.md#step-1-flow-state-and-error-messages). Load it when you run this step.

If `Messages.Errors[]` is non-empty, report each error verbatim — these are
the closest thing to logs that MediaConnect provides.

If `Status` ≠ ACTIVE:
- STANDBY → Flow not started; metrics are only generated while the flow is
  active and ingesting/transmitting data; tell customer to start the flow
- ERROR → Flow has a fatal configuration issue; quote Messages.Errors[]
- UPDATING/DELETING → Transient state; wait and re-check

**Topology check.** Compare the source address and the receivers against the
flow's Region. When both are far from it (source in one continent, flow in
another, receiver back near the source), the stream crosses the public internet
twice. Recommend placing the ingest flow in the Region closest to the source and
reaching distant receivers through an entitlement or a MediaConnect Router
cross-Region route rather than a long SRT pull.

## Step 2: Source connectivity analysis

### Protocol-specific metric availability

Not all metrics emit for all protocols. Check the source protocol first:

Table: [Step 2: Source connectivity analysis: Protocol-specific metric availability](references/lookup-tables.md#step-2-source-connectivity-analysis-protocol-specific-metric-availability), with the NDI, CDI and deprecated protocol notes. Load it when you run this step.

For protocols without SourceConnected (RIST, RTP, UDP, CDI, ST 2110):
connectivity is inferred from SourceBitRate > 0 and SourceTotalPackets > 0.
For RIST, also check the flow-level `Connected` metric (which includes RIST).

### Connectivity check

Run dimension discovery then query:

```
aws cloudwatch list-metrics \
  --namespace AWS/MediaConnect \
  --metric-name SourceConnected \
  --dimensions Name=FlowARN,Value=$FLOW_ARN \
  --no-cli-pager --output json
```

If no results: protocol does not emit SourceConnected — note this and fall back
to SourceBitRate analysis.

If results exist, query with discovered dimensions:
- `SourceConnected` Minimum = 1 → Connected throughout window
- `SourceConnected` Minimum = 0 → Disconnection occurred in window
- Correlate with `SourceDisconnections` Sum to count events

Valid dimensions for source metrics: `SourceARN`, `FlowARN`,
`AvailabilityZone`, and the aggregate `All flows` dimension.

### Bitrate analysis

```
SourceBitRate Average vs MaxBitrate from describe-flow → Source.Transport.MaxBitrate
```

Classification:
- Within 10% of MaxBitrate → Healthy
- 50%–90% of MaxBitrate → Possible concern (check protocol)
- < 50% of MaxBitrate → Investigate (but check Zixi exception below)
- = 0 → Source not delivering content

**Zixi/entitled flow exception**: On Zixi and entitled flows, null-packet
substitution reduces SourceBitRate when content is repetitive (e.g., slate,
color bars). This is normal behavior. Only classify as a real issue when
accompanied by:
- SourceTotalPackets declining or zero
- NotRecoveredPackets Sum > 0
- SourceRoundTripTime or SourceJitter rising

**Link device sources.** When the flow source is fed by an AWS Elemental Link
device (check `aws medialive list-input-devices` for a device whose MediaConnect
settings name this flow), short bursts of `SourceBitRate` drop together with PCR
and continuity errors, while `SourceConnected` stays 1 and `SourceDisconnections`
stays 0, are consistent with the device encoder pausing rather than network
loss. Check `describe-input-device` for the device's configured bitrate and
latency, ask the customer whether the device's video input or uplink changed at
those times, and compare `SourceNotRecoveredPackets`: network loss raises it, an
encoder pause does not.

### Loss gate (mandatory before any verdict)

`SourceConnected` = 1 and a steady `SourceBitRate` prove that packets are
arriving. They say nothing about packets that did not arrive. Do not report the
transport as clean, healthy or ruled out from this step. Query the loss counters
now, over the whole incident window, and carry the numbers into Step 3:

```
aws cloudwatch get-metric-statistics --namespace AWS/MediaConnect \
  --metric-name SourceNotRecoveredPackets \
  --dimensions Name=FlowARN,Value=$FLOW_ARN \
  --start-time $START --end-time $END --period 60 --statistics Sum \
  --no-cli-pager --output json
```

Repeat for `SourceDroppedPackets` (Sum). Read the two together:
- `SourceNotRecoveredPackets` Sum > 0 in any period: content loss left the flow;
  the flow is impaired, and Step 3 says how badly and why.
- `SourceNotRecoveredPackets` = 0 with `SourceDroppedPackets` Sum > 0: recovered
  loss. Report it as such with the Step 3 raw loss percentage, never as clean.
- Both 0 with datapoints present: no loss on this source in the window; say so.
- No datapoints on an ACTIVE flow: wrong dimension or window. Fix the query;
  never record a zero.

With failover or merge, `FlowARN` shows only the active source; repeat the
queries per `SourceARN`.

## Step 3: Packet loss analysis (protocol-layered)

Packet loss analysis must layer metrics by error correction mechanism.

### Layer 1: Raw loss detection

Table: [Step 3: Packet loss analysis (protocol-layered): Layer 1: Raw loss detection](references/lookup-tables.md#step-3-packet-loss-analysis-protocol-layered-layer-1-raw-loss-detection). Load it when you run this step.

For SRT, Zixi and RIST, `SourceDroppedPackets` is the raw loss before ARQ. Raw
loss percent over the window is `SourceDroppedPackets` Sum divided by
`SourceTotalPackets` Sum, times 100, or `SourcePacketLossPercent` Maximum where
that metric emits. Raw loss describes the network; what the downstream encoder
received is Layer 3.

### Layer 2: Recovery mechanisms

Table: [Step 3: Packet loss analysis (protocol-layered): Layer 2: Recovery mechanisms](references/lookup-tables.md#step-3-packet-loss-analysis-protocol-layered-layer-2-recovery-mechanisms). Load it when you run this step.

Recovery > 0 is the error correction system working correctly.
Only escalate when NotRecoveredPackets > 0.

### Layer 3: Unrecoverable loss (THE critical metric)

| Metric | Meaning | Severity |
|---|---|---|
| NotRecoveredPackets (flow-level) | Packets lost despite all recovery | High |
| SourceNotRecoveredPackets (per-source) | Same, per source granularity | High |

**Any NotRecoveredPackets Sum > 0 indicates packet loss that may cause
viewer-visible corruption** depending on the affected payload (reference
frames vs. B-frames) and downstream decoder error concealment. Treat as
high severity regardless.

A large raw loss with a small unrecovered count (a quarter of the packets
dropped, a few dozen not recovered) means ARQ recovered nearly everything, and
not everything. The unrecovered packets are what the encoder decoded; a handful
is enough for continuity errors, fill frames and a visible glitch. Report the
flow as impaired and hand off to aws-medialive-investigate with the window:
`ChannelInputErrorSeconds`, `MqcsContinuityCounterErrors` and
`MqcsFillFrameInsertion` are the downstream evidence.

### Layer 4: Network path health

Table: [Step 3: Packet loss analysis (protocol-layered): Layer 4: Network path health](references/lookup-tables.md#step-3-packet-loss-analysis-protocol-layered-layer-4-network-path-health). Load it when you run this step.

SRT, Zixi and RIST: compare `SourceRoundTripTime` Maximum with the source's
configured `MinLatency` (describe-flow, `Source.Transport.MinLatency`; SRT
defaults to 2000 ms). Latency below 3 times the peak RTT leaves too few
retransmission rounds, and MediaConnect reports the stream error "Latency may
be too low for RoundTripTime" with an increased risk of NotRecoveredPackets.
`SourceJitter` Maximum above 40 ms is a concern; above 500 ms, disconnects and
downstream frame loss follow.

### CDI-specific loss detection

For CDI flows, use payload metrics instead of transport-stream metrics:

Table: [Step 3: Packet loss analysis (protocol-layered): CDI-specific loss detection](references/lookup-tables.md#step-3-packet-loss-analysis-protocol-layered-cdi-specific-loss-detection). Load it when you run this step.

### Packet loss decision tree

```
NotRecoveredPackets > 0?
  ├─ YES → CONTENT LOSS CONFIRMED
  │   ├─ SourceARQRequests also rising? → Network path degrading, ARQ buffer exhausted
  │   ├─ SourceRoundTripTime Maximum × 3 > MinLatency? → Latency too low for the RTT; retransmissions cannot complete in time
  │   ├─ SourceFECRecovered also rising? → FEC partially recovering, but overwhelmed
  │   └─ No recovery metrics rising? → Sudden packet loss (routing change, burst)
  │
  └─ NO → Check SourceRecoveredPackets
       ├─ RecoveredPackets > 0? → Recovery working — network impaired but content intact
       │   └─ RecoveredPackets rate increasing? → Degrading path, may eventually exceed recovery
       └─ RecoveredPackets = 0? → No loss detected or no recovery mechanism configured
```

## Step 4: Transport stream health (TR 101 290)

TR 101 290 metrics detect transport stream structural errors that survive
network delivery intact but corrupt the content. These apply to transport-stream
protocols (Zixi, SRT, RIST, RTP, UDP) — not to CDI or NDI.

### Priority 1 indicators (P1)

Table: [Step 4: Transport stream health (TR 101 290): Priority 1 indicators (P1)](references/lookup-tables.md#step-4-transport-stream-health-tr-101-290-priority-1-indicators-p1). Load it when you run this step.

**Read ContinuityCounter against the Step 2 loss gate before attributing it.**
The metric counts incorrect packet order or lost packets, so it rises with
network loss as well as with a malformed stream. ContinuityCounter errors in
the same periods as `SourceNotRecoveredPackets` > 0 point at loss on the
contribution path. ContinuityCounter or other P1 errors with
`SourceNotRecoveredPackets` = 0 point at the source encoder or a device
upstream of MediaConnect.

### Priority 2 indicators (P2)

Table: [Step 4: Transport stream health (TR 101 290): Priority 2 indicators (P2)](references/lookup-tables.md#step-4-transport-stream-health-tr-101-290-priority-2-indicators-p2). Load it when you run this step.

### Reading PCR errors

- `SourcePCRError` counts PCR intervals over 100 ms, the ISO 13818-1 limit.
  Third-party analyzers usually alarm at 40 ms, the DVB limit, so a stream can
  fail the analyzer and still show 0 in CloudWatch.
- PCR errors rising together with `SourceNotRecoveredPackets` or
  `SourceContinuityCounter` point at packet loss. PCR errors with clean packet
  counters point at the source's PCR cadence.
- Errors on the flow source pass unchanged to every output. When a receiver
  reports errors, check the flow source before blaming the output protocol.

### TR 101 290 investigation flow

```
ContinuityCounter Sum > 0?
  ├─ YES → SourceNotRecoveredPackets Sum in the same periods (Step 2 gate)?
  │   ├─ > 0 → Packet loss on the contribution path, not a malformed stream
  │   ├─ = 0 → Source encoder producing a malformed TS, upstream of MediaConnect
  │   └─ Not published for this protocol → DATA GAP: attribution stays open
  └─ NO → Any other P1 > 0? → Source encoder problem (same gate applies)
       └─ None → Any P2 > 0? → Structural issue (less critical, may be transient)
```

## Step 5: Per-output health

Each flow output delivers to a different downstream consumer. Check EVERY output.

```
aws mediaconnect describe-flow --flow-arn $FLOW_ARN \
  --query 'Flow.Outputs[].{Name:Name,ARN:OutputArn,Protocol:Transport.Protocol,Destination:Destination,MediaLiveInput:MediaLiveInputArn,Status:OutputStatus}' \
  --no-cli-pager --output json
```

**Check `OutputStatus` first**: Since July 2024, outputs can be individually
disabled (`OutputStatus=DISABLED`) while remaining attached to the flow. A
disabled output stops streaming and does not incur data transfer costs. If
`OutputStatus=DISABLED`, `OutputBitRate=0` is expected — not a failure.

For each ENABLED output, run dimension discovery and query:

Table: [Step 5: Per-output health](references/lookup-tables.md#step-5-per-output-health). Load it when you run this step.

Valid dimensions for output metrics: `OutputARN`, `FlowARN`,
`AvailabilityZone`, and the aggregate `All flows` dimension.

**SRT latency.** For SRT outputs and sources, compare the configured
`MinLatency` against the measured round-trip time and recommend at least 3 to 4
times the RTT. Flag intercontinental receivers configured at 1000 ms or lower,
and cellular receivers at any setting.

**NDI output metrics** (if protocol is `ndi-speed-hq`):

Table: [Step 5: Per-output health (2)](references/lookup-tables.md#step-5-per-output-health-1). Load it when you run this step.

**CDI output metrics** (if protocol is `cdi`):

Table: [Step 5: Per-output health (3)](references/lookup-tables.md#step-5-per-output-health-2). Load it when you run this step.

### Output-level decision tree

```
For each output:
  OutputStatus = DISABLED?
    → EXPECTED: Output intentionally disabled. Not a failure.

  OutputConnected = 0 OR OutputDisconnections > 0?
    ├─ YES → Output delivery failure
    │   ├─ Source healthy? → Problem is between MC and downstream
    │   ├─ MediaLiveInputArn set? → Check ML input state via describe-input
    │   └─ Check network path: security groups, CIDR allow-lists, destination reachability
    │
    └─ NO → Output delivering
         └─ OutputBitRate << SourceBitRate? → Possible output throttling or mismatch
```

**Critical pattern**: Source healthy + Output disconnected = the flow is receiving
content but cannot deliver it downstream. This is DIFFERENT from a source issue
and points to output configuration, network path, or downstream availability.

## Step 6: Content quality monitoring (load on demand)

Only available if `SourceMonitoringConfig` is enabled on the flow. When black,
frozen or silent content is in question, load
[references/secondary-checks.md](references/secondary-checks.md) and run the
content quality section; it carries the metric table and the DATA GAP text for
flows without content quality analysis.

## Step 7: Entitlement verification (if applicable)

Entitlements are the cross-account sharing mechanism. A flow may CONSUME an
entitlement (subscriber side) or GRANT one (granter side).

**Note**: MediaConnect does not support source failover on entitlement flows.

### Subscriber side (this flow consumes an entitlement)

Check `describe-flow → Flow.Source.EntitlementArn`:

```
aws mediaconnect describe-flow --flow-arn $FLOW_ARN \
  --query 'Flow.Source.EntitlementArn' \
  --no-cli-pager --output json
```

If non-null:
- This flow receives content from ANOTHER account's MediaConnect flow
- The upstream flow is NOT directly observable from this account
- Report: "This flow consumes an entitlement from another account. Upstream
  source health cannot be directly verified from this account."

Check entitlement status:
```
aws mediaconnect list-entitlements --no-cli-pager --output json
```

### Granter side (this flow grants entitlements)

Check `describe-flow → Flow.Entitlements[]`:

```
aws mediaconnect describe-flow --flow-arn $FLOW_ARN \
  --query 'Flow.Entitlements[].{Name:Name,ARN:EntitlementArn,Subscribers:Subscribers,Status:EntitlementStatus}' \
  --no-cli-pager --output json
```

| Status | Meaning |
|---|---|
| ENABLED | Entitlement active and available to subscriber |
| DISABLED | Entitlement suspended — subscriber receives nothing |

If a subscriber reports issues and the entitlement is ENABLED, the problem
is likely at the source level (check Steps 1–4 on this flow).

### Two-sided verification

When entitlements are involved, always state which side you CAN observe:
```
Observed: Entitlement [ARN] is ENABLED on the granter side.
Cannot verify: Whether the subscriber's flow is correctly consuming this
entitlement (subscriber account not accessible from this session).
Question: Has the subscriber confirmed their flow Status=ACTIVE?
```

## Step 8: Bridge and gateway inspection (if applicable, load on demand)

If the flow uses bridges or MediaConnect Gateway, load
[references/secondary-checks.md](references/secondary-checks.md) and run the
bridge and gateway section. Skip it for a single-region, single-account flow.

## Step 9: Router inspection (if applicable)

MediaConnect Router (GA November 2025) enables dynamic routing of live video
between sources and destinations. Check if the flow is connected to a router:

```
aws mediaconnect list-router-inputs --no-cli-pager --output json
aws mediaconnect list-router-outputs --no-cli-pager --output json
```

If router resources exist:

```
aws mediaconnect get-router-input --arn $ARN \
  --no-cli-pager --output json
aws mediaconnect get-router-output --arn $ARN \
  --no-cli-pager --output json
```

Router metrics use their own names (`RouterInput*`, `RouterOutput*`, `Route*`),
not the flow-output names. Discover them with `aws cloudwatch list-metrics
--namespace AWS/MediaConnect` on the router dimension.

Table: [Step 9: Router inspection (if applicable)](references/lookup-tables.md#step-9-router-inspection-if-applicable). Load it when you run this step.

`OutputEnabled` is a flow-output metric: use it on the flow output that feeds a
router input, not on the router output.

Router input source metadata and thumbnails: `aws mediaconnect
get-router-input-source-metadata --arn $ARN` and `aws mediaconnect
get-router-input-thumbnail --arn $ARN`.

If no router resources found, skip this step.

## Step 10: EventBridge event check

MediaConnect emits state change and health events to EventBridge. Check for a
rule whose pattern names `mediaconnect` (`aws events list-rules`); if one
forwards to CloudWatch Logs, filter that log group for `"aws.mediaconnect"` in
the window. If no rule exists, report the DATA GAP: state change events are
emitted but not captured, and only metrics and `Messages.Errors[]` remain.
Commands, the DATA GAP wording and the event taxonomy are in
[references/eventbridge-events.md](references/eventbridge-events.md). Load it
when you run this step.

## Step 11: Compile findings

Structure each finding as Observed (the value plus the API or metric it came
from), Expected (the threshold or benchmark plus its source), and Question:
why? Do not declare a definitive root cause; surface evidence and the precise
question that follows from it. Report sections:

1. **Flow identity**: ARN, status, source protocol, source address
2. **Source health**: Connected/disconnected, bitrate vs expected, packet loss layers (the Step 3 counters stated with their window, even when zero)
3. **Transport stream**: TR 101 290 P1/P2 findings (or CDI payload metrics)
4. **Output health**: Per-output status (connected, bitrate, disconnections, enabled/disabled)
5. **Content quality**: Monitoring results or DATA GAP
6. **Cross-account**: Entitlement status or N/A
7. **Bridge/gateway**: Status or N/A
8. **Router**: Status or N/A
9. **EventBridge events**: Findings or DATA GAP
10. **Open questions**: Ranked by severity using the classifications in the steps above

Reference the [flow-health-checklist](references/flow-health-checklist.md) for
the mechanical pass/fail evaluation, and
[redundancy-patterns](references/redundancy-patterns.md) if the flow uses
failover or merge mode.

### Before presenting

Check the compiled findings and fix anything that fails before presenting them:

- Every Observed value names the API field or metric it came from, with its dimensions and time window.
- Every Expected value names its source: a threshold, a documented limit, or the resource's own configuration.
- No section asserts a definitive root cause; each finding ends in a question or a named handoff.
- Every signal that was not observable is reported as a DATA GAP with its reason, never as a healthy zero.
- No account IDs, ARNs, secrets or passphrases are reproduced; resources are named by type and name.
- Loss findings cite NotRecoveredPackets, not PacketLossPercent alone, before loss is said to have reached an output.
- The transport layer is called clean, healthy or ruled out only after the Step 2 loss gate and Step 3 ran; the finding states the `SourceNotRecoveredPackets` Sum, the `SourceDroppedPackets` Sum and the window. Connectivity and bitrate alone never support that verdict.
