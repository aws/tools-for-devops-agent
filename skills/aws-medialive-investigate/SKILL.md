---
name: aws-medialive-investigate
description: >-
  Deep investigation of a single AWS Elemental MediaLive channel. Use when a customer reports a
  MediaLive problem or when evidence points at the encoding layer: input loss, dropped frames,
  fill or black frames in output, active alerts, output 4xx/5xx push errors, pipeline
  desynchronization on STANDARD channels, or schedule and input-switch anomalies, including
  SCTE-35 schedule actions. Covers channel state, per-input-type diagnosis (MediaConnect, RTP/RTMP
  push, pull, Link input devices, SRT), encoding health (ActiveAlerts, DroppedFrames, FillMsec,
  SvqTime), per-output-group analysis including the MQCS quality score on CMAF Ingest output
  groups, STANDARD pipeline synchronization, and schedule verification. Not for upstream
  transport loss on a MediaConnect flow (use
  aws-mediaconnect-investigate), downstream packaging and origin faults (use
  aws-mediapackage-investigate), or SCTE-35 field meanings (use aws-media-spec-reference).
metadata:
  author: blends
  version: "1.0.0"
  summary: "Read-only investigation of a MediaLive channel: input loss, dropped frames, fill, alerts, output 4xx/5xx, pipeline sync and schedule actions."
  aws-devops-agent-skills.agent-types: "CHAT, INCIDENT_RCA"
  aws-devops-agent-skills.aws-services: "AWS Elemental MediaLive"
  aws-devops-agent-skills.technical-domains: "Operations, Observability"
---
# MediaLive Deep Investigation

## Purpose

Perform a comprehensive investigation of a single MediaLive channel when either:
1. Evidence from a broader media pipeline investigation points at the encoding layer
2. The customer asks specifically about a MediaLive channel issue

This skill goes deeper than a metric snapshot — it layers
input-type-specific diagnosis, per-output-group analysis, pipeline sync
evaluation, encoder log retrieval, and schedule verification.

## Prerequisites

- Channel ID known (from the customer, or by enumerating with `aws medialive list-channels`)
- Time window established (the customer's impact window, or the anomaly window
  observed in CloudWatch)
- Upstream MediaConnect (if present) confirmed HEALTHY (see
  aws-mediaconnect-investigate), OR MediaLive is the layer the evidence points at
- Evidence of a MediaLive anomaly

## Investigation checklist

Copy this list into your working notes and tick each step as you complete it. Run the
steps in order; skip a conditional step only when its condition says so, and say so.

- [ ] Step 1: Channel state analysis
- [ ] Step 2: Input diagnosis
- [ ] Step 3: Encoding diagnosis
- [ ] Step 4: Output diagnosis (with the MQCS check when a CMAF Ingest group exists)
- [ ] Step 5: Schedule verification
- [ ] Step 6: Compile findings

## Step 1: Channel state analysis

```
aws medialive describe-channel --channel-id $CHANNEL_ID \
  --no-cli-pager --output json
```

Extract and evaluate:

Table: [Step 1: Channel state analysis](references/lookup-tables.md#step-1-channel-state-analysis). Load it when you run this step.

### State interpretation

Table: [Step 1: Channel state analysis: State interpretation](references/lookup-tables.md#step-1-channel-state-analysis-state-interpretation). Load it when you run this step.

**Note:** UPDATING is captured in the console but is NOT emitted via
EventBridge. Do not rely on EventBridge state-change events to detect
config updates in progress.

**EventBridge delivery caveat:** MediaLive state-change events are
delivered on a best-effort basis. STARTING/RUNNING events are less
reliable than STOPPING/CREATED/DELETED. For deterministic state checks,
always poll `describe-channel.State` rather than relying on EventBridge
events alone.

### RECOVERING state handling

RECOVERING means MediaLive detected a pipeline failure and is automatically
restarting. During RECOVERING:
- Metrics may gap for 30–120 seconds
- Transient ActiveAlerts are expected
- If RECOVERING persists > 5 minutes → likely stuck; escalate

```
Observed: Channel $ID in RECOVERING state for > 5 minutes.
Expected: RECOVERING typically resolves within 2 minutes.
Question: Is there an underlying resource or configuration issue
preventing successful pipeline restart?
```

### Pipeline count evaluation

| ChannelClass | Expected PipelinesRunningCount | Pipeline failure if |
|---|---|---|
| STANDARD | 2 | < 2 |
| SINGLE_PIPELINE | 1 | < 1 (= 0, channel not encoding) |

A STANDARD channel with PipelinesRunningCount = 1 is degraded but still
operational on a single pipeline. Viewers may not notice until the remaining
pipeline also fails — but redundancy is gone.

## Step 2: Input diagnosis

### Gather input details

For each input in `InputAttachments[]`:

```
aws medialive describe-input --input-id $INPUT_ID \
  --no-cli-pager --output json
```

Extract: `Type`, `State`, `AttachedChannels[]`, `Sources[]`, `MediaConnectFlows[]`

### Per-input-type diagnostic patterns

Read only the section for the input `Type` you found in
[references/input-type-patterns.md](references/input-type-patterns.md)
(MEDIACONNECT, MEDIACONNECT_ROUTER, RTP_PUSH, RTMP_PUSH, RTMP_PULL / URL_PULL,
INPUT_DEVICE, SRT_CALLER). Load it when Step 2 reaches the per-type checks.

### Failover channel handling (ActiveInputFailoverLabel)

If the channel has automatic input failover configured:

```
aws medialive describe-channel --channel-id $CHANNEL_ID \
  --query 'InputAttachments[].AutomaticInputFailoverSettings' \
  --no-cli-pager --output json
```

When failover is configured:
- Metrics emit with the `ActiveInputFailoverLabel` dimension
- Query metrics PER failover label to see each input's health independently
- Track failover events by querying `PrimaryInputActive` per pipeline — value
  changes from 1 → 0 indicate a switch away from the primary input
- Correlate `InputVideoFrameRate` and `InputLossSeconds` per
  `ActiveInputFailoverLabel` to determine which input degraded first
- Rapid alternation in `PrimaryInputActive` = both inputs degraded (same pattern as MC flapping)

**Dimension trap**: Adding `ActiveInputFailoverLabel` on a non-failover channel
returns empty data. Only add this dimension when failover is confirmed configured.

### Input metric collection (per-pipeline)

Query with dimensions `ChannelId` + `Pipeline` ("0" and "1" for STANDARD):

Table: [Step 2: Input diagnosis: Input metric collection (per-pipeline)](references/lookup-tables.md#step-2-input-diagnosis-input-metric-collection-per-pipeline). Load it when you run this step.

**Note:** `InputLossSeconds` only applies to RTP Push and MediaConnect
inputs. For other input types, use `NetworkIn = 0` and
`InputVideoFrameRate = 0` as the input-loss indicators.

### Input diagnosis decision tree

```
InputLossSeconds > 0?
  ├─ YES, with upstream MC issues → PROPAGATED from MediaConnect
  ├─ YES, MEDIACONNECT input, MC healthy → MC output → ML input path issue
  ├─ YES, RTP_PUSH input → Source not sending or blocked by security group
  ├─ YES, PULL input → Source URL unreachable or auth failure
  └─ YES, INPUT_DEVICE → Link device disconnected or misconfigured

ChannelInputErrorSeconds > 0?
  → Seconds with unrecoverable packets in the input (RTP push, SRT, MediaConnect)
  ├─ MEDIACONNECT input → hand off to aws-mediaconnect-investigate with the window;
  │   its Step 3 loss counters are the upstream evidence
  └─ Other push input → loss on the path to the channel or a malformed source

NetworkIn = 0?
  → No data reaching channel at all — upstream delivery failure

InputVideoFrameRate unstable or zero?
  → Source signal quality issue (variable frame rate, no video in stream)
```

## Step 3: Encoding diagnosis

Encoding metrics assess the channel's internal processing health.

### Core encoding metrics (per-pipeline)

Dimensions: `ChannelId` + `Pipeline`

Table: [Step 3: Encoding diagnosis: Core encoding metrics (per-pipeline)](references/lookup-tables.md#step-3-encoding-diagnosis-core-encoding-metrics-per-pipeline). Load it when you run this step.

### DroppedFrames analysis

DroppedFrames > 0 means the encoder cannot keep up with the input:
- Check `InputSpecification` from describe-channel — is the input resolution/bitrate
  within the channel's `MaximumBitrate` and `Resolution` specification?
- High-complexity content (fast motion, many scene cuts) with constrained
  `InputSpecification` → expected under peak load
- Sustained DroppedFrames → channel is undersized for this content

### FillMsec analysis

**Dimensions**: `ChannelId` + `Pipeline`

FillMsec measures the duration of inserted fill/black frames in the output,
capped at 60,000 ms (1 minute). After the cap, the metric stays at 60,000
until it drops to zero.

Fill content follows `GlobalConfiguration.InputLossBehavior`: repeat the last
frame for `RepeatFrameMsec` (default 1000 ms), then black for `BlackFrameMsec`
(default 1000 ms), then the `InputLossImageType` slate or color for as long as
the loss lasts. Viewers seeing black during an upstream loss is this behaviour,
scored by `MqcsFillFrameInsertion` in Step 4, not by the black frame detector.

FillMsec > 0 WITH input issues (InputLossSeconds > 0):
→ **PROPAGATED** from input — fill frames replace missing input content

FillMsec > 0 WITHOUT input issues:
→ Encoding pipeline timing issue (PTS discontinuity, GOP alignment problem)
→ Check if a scheduled input switch occurred in the same window

FillMsec > 0 on only ONE pipeline of a STANDARD channel:
→ Single-pipeline issue — possible pipeline-specific processing failure

### SvqTime analysis

SvqTime measures the percentage of time MediaLive has reduced quality
optimizations to maintain real-time output (SVQ = speed versus quality):
- < 50% → comfortable headroom
- 50–80% → normal operation
- > 80% sustained → encoder approaching capacity; quality degradation (ABR ladder affected)
- Near 100% → frames will be dropped imminently; DroppedFrames expected

### Alert detail retrieval

ActiveAlerts > 0 tells you something is wrong but not WHAT.

To get alert details, see [references/alert-retrieval.md](references/alert-retrieval.md).

Three paths:
1. ListAlerts API: `aws medialive list-alerts --channel-id $CHANNEL_ID`
   (added October 2025; `--state-filter SET|CLEARED|ALL`, SET for active alerts only)
2. Encoder logs (if LogLevel ≥ WARNING): search for "Setting alert" pattern
3. EventBridge events (if rule configured): `MediaLive Channel Alert` events

If none are available:
```
DATA GAP: ActiveAlerts=$COUNT but alert detail unavailable.
LogLevel=DISABLED and no EventBridge rule captures MediaLive alerts.
Cannot determine the specific alert condition(s).
```

## Step 4: Output diagnosis

### Gather output group names

```
aws medialive describe-channel --channel-id $CHANNEL_ID \
  --query 'EncoderSettings.OutputGroups[].{Name:Name,Type:OutputGroupSettings|keys(@)[0]}' \
  --no-cli-pager --output json
```

This returns the OutputGroupName values needed as metric dimensions.

### Per-output-group metrics

For EACH output group, query with dimensions ChannelId + Pipeline + OutputGroupName:

Table: [Step 4: Output diagnosis: Per-output-group metrics](references/lookup-tables.md#step-4-output-diagnosis-per-output-group-metrics). Load it when you run this step.

Pipeline locking (only where it applies; see PipelinesLocked below) — query
with dimensions `ChannelId` + `Pipeline`:

| Metric | Statistic | Meaning |
|---|---|---|
| PipelinesLocked | Minimum | 0 = at least one eligible pair out of sync, only where locking applies (see below) |

### Output error analysis

```
Output5xxErrors > 0?
  ├─ Check downstream service (MediaPackage, S3, RTMP destination)
  ├─ Correlate timing with MP IngressResponseTime / IngressBytes
  └─ If destination is MediaPackage: check MP health first

Output4xxErrors > 0?
  ├─ 401/403 pattern → Authentication/authorization failure at destination
  ├─ 404 pattern → Destination endpoint doesn't exist or wrong URL
  └─ 409 pattern → MediaPackage channel ID conflict or duplicate push

ActiveOutputs = 0 (unexpected)?
  ├─ Check per-output-group InputLossAction setting:
  │   HLS:  EncoderSettings.OutputGroups[].OutputGroupSettings.HlsGroupSettings.InputLossAction
  │   UDP:  ...UdpGroupSettings.InputLossAction
  │   RTMP: ...RtmpGroupSettings.InputLossAction
  │   MSS:  ...MsSmoothGroupSettings.InputLossAction
  │   └─ HLS/MSS/RTMP PAUSE_OUTPUT, or UDP/SRT DROP_PROGRAM/DROP_TS → deliberate on input loss (not a bug)
  ├─ Check if all destinations are unreachable (multiple Output5xx)
  └─ Check if channel is in RECOVERING state
```

**Note:** `InputLossAction` is a per-output-group setting, not a global
channel setting, and its values depend on the group type. HLS, Microsoft Smooth
and RTMP groups use `EMIT_OUTPUT` (continue with fill content) or
`PAUSE_OUTPUT` (stop sending output). UDP and SRT groups use `EMIT_PROGRAM`
(continue with fill content), `DROP_PROGRAM` (drop the program, keep the
transport stream) or `DROP_TS` (stop the transport stream). Groups on the same
channel can differ.

### PipelinesLocked (where locking applies)

**Dimensions**: `ChannelId` + `Pipeline`

The metric applies only to STANDARD channels with pipeline locking, STANDARD
and SINGLE_PIPELINE channels with epoch locking, and single-pipeline linked
channels. **Where it doesn't apply, it is always 0**, so read the configuration
before the value: `EncoderSettings.GlobalConfiguration.OutputLockingMode`
(`PIPELINE_LOCKING`, `EPOCH_LOCKING` or `DISABLED`), `ChannelClass` and
`LinkedChannelSettings`. A 0 where locking doesn't apply is not divergence.

Where it applies, 1 means all eligible pipeline pairs are synchronized and 0
means at least one eligible pair is not. Eligible outputs: HLS (live),
MediaPackage, CMAF Ingest, UDP and SRT with segmented output, and Microsoft
Smooth with source timecode locking. Locking is best effort; losing it is not a
fault on its own.

Causes of sync loss:
- One pipeline experienced transient input loss while the other didn't
- One pipeline is processing more slowly (resource contention)
- After a pipeline restart (RECOVERING), sync may take 30–60 seconds to re-establish

### MQCS quality score (CMAF Ingest output groups)

MediaLive generates a media quality confidence score (MQCS, 0 to 100, where 100
means no problem detected) for every output in a CMAF Ingest output group whose
destination is a MediaPackage channel. Emission is automatic. No MediaLive
setting turns it on or off, and the MediaPackage v2 channel settings
`OutputHeaderConfiguration.PublishMQCS` (CMSD headers to the CDN) and
`InputSwitchConfiguration.MQCSInputSwitching` (input switching) only consume the
score. Never conclude that MediaLive's MQCS metrics are unavailable from either
MediaPackage setting.

1. From the output group list above, note each group whose type is
   `CmafIngestGroupSettings` and its `Name`. No such group: MQCS is not
   applicable to this channel; say so, not "unavailable".
2. Discover the metric names. The documented minimum score metric is `MinMQCS`;
   the console and field runs have shown `MinMqcs` and `MinVideoMqcs`, and
   CloudWatch metric names are case sensitive:
   ```
   aws cloudwatch list-metrics --namespace AWS/MediaLive \
     --dimensions Name=ChannelId,Value=$CHANNEL_ID \
     --query "Metrics[?contains(MetricName,'qcs')]" --no-cli-pager --output json
   ```
3. Query each minimum score metric found with `ChannelId` + `Pipeline` +
   `OutputGroupName` (the CMAF Ingest group's Name), statistic Minimum, period
   60. Without `OutputGroupName` the query returns no datapoints.
4. Query the six components with `ChannelId` + `Pipeline` only, Minimum:
   `MqcsBlackFrameDetected`, `MqcsFreezeFrameDetected`, `MqcsFillFrameInsertion`,
   `MqcsVideoFrameDrops`, `MqcsContinuityCounterErrors`, `MqcsSvq`. Pipeline is
   0 only on SINGLE_PIPELINE, 0 and 1 on STANDARD.

Reading the values: any Minimum below 100 is degradation in that period; below
80 is the level at which MediaLive logs the drop, and alert 6045 (low MQCS)
fires at a level AWS does not publish. Black and freeze score valid source
frames that are black or frozen. Loss damage shows in the other components:
`MqcsFillFrameInsertion` (input loss handling active), `MqcsVideoFrameDrops` and
`MqcsContinuityCounterErrors` (unrecovered packets). A minimum score dip with
black and freeze at 100 is therefore a real event; read the other four
components for its cause and compare `ChannelInputErrorSeconds` and
`InputLossSeconds` in the same minutes. A CMAF Ingest group present with no
MQCS datapoints means the query is wrong (missing `OutputGroupName`, wrong
casing, wrong Pipeline), not that the score is off.

Table, queries and the MediaPackage side of the score:
[references/mqcs-metrics.md](references/mqcs-metrics.md). Load it when a CMAF
Ingest group exists.

### Destination type-specific checks

When Output4xxErrors, Output5xxErrors or NetworkOut anomalies point at a destination,
read the section for that output group's destination type in
[references/output-destination-checks.md](references/output-destination-checks.md)
(MediaPackage v1, HLS/DASH/MSS to S3, RTMP, UDP/RTP).

## Step 5: Schedule verification

MediaLive channels can have scheduled actions (input switches, SCTE-35
insertions, pause/unpause).

### Check for a schedule

```
aws medialive describe-schedule --channel-id $CHANNEL_ID \
  --no-cli-pager --output json
```

MediaLive removes actions that started more than about an hour ago, so
`describe-schedule` shows only recent and future actions. For an older window,
use the as-run log below.

If schedule actions exist in the investigation time window:

Table: [Step 5: Schedule verification: Check for a schedule](references/lookup-tables.md#step-5-schedule-verification-check-for-a-schedule). Load it when you run this step.

### Schedule correlation

If a metric anomaly (FillMsec spike, ActiveOutputs drop, input switch)
aligns with a scheduled action timestamp:
→ The anomaly is DELIBERATE, not a failure
→ Report as: "Metric deviation at [time] correlates with scheduled
[action type] — this is expected behavior, not a fault."

### As-run log verification

MediaLive always writes as-run logs, at any LogLevel including DISABLED, to a
log stream named after the channel ARN and pipeline with `_as_run` appended.
Search them for schedule execution entries:

```
aws logs filter-log-events \
  --log-group-name ElementalMediaLive \
  --log-stream-name-prefix "arn_aws_medialive_${REGION}_${ACCOUNT}_channel_${CHANNEL_ID}" \
  --start-time $START_MS --end-time $END_MS \
  --filter-pattern '"ActionTriggered"' \
  --limit 50 --no-cli-pager --output json
```

See [references/encoder-log-parsing.md](references/encoder-log-parsing.md)
for log format details and as-run entry structure.

## Step 6: Compile findings

Structure each finding as Observed (the value plus the API or metric it came
from), Expected (the threshold or benchmark plus its source), and Question:
why? Do not declare a definitive root cause; surface evidence and the precise
question that follows from it. Report sections:

1. **Channel identity**: ID, state, class, pipelines running, log level
2. **Input health**: Per-input status, type-specific findings, failover state
3. **Encoding health**: Alerts, dropped frames, fill, SvqTime
4. **Output health**: Per-output-group status (4xx/5xx, ActiveOutputs, PipelinesLocked), MQCS minimum and components for CMAF Ingest groups or "not applicable"
5. **Schedule**: Any actions in window and correlation with anomalies
6. **Data gaps**: LogLevel=DISABLED, missing EventBridge rules, etc.
7. **Open questions**: Ranked by severity using the classifications in the steps above

Reference the [channel-health-checklist](references/channel-health-checklist.md)
for the mechanical pass/fail evaluation.

### Before presenting

Check the compiled findings and fix anything that fails before presenting them:

- Every Observed value names the API field or metric it came from, with its dimensions and time window.
- Every Expected value names its source: a threshold, a documented limit, or the resource's own configuration.
- No section asserts a definitive root cause; each finding ends in a question or a named handoff.
- Every signal that was not observable is reported as a DATA GAP with its reason, never as a healthy zero.
- No account IDs, ARNs, secrets or passphrases are reproduced; resources are named by type and name.
- Every metric finding states which Pipeline dimension it came from; a dual-pipeline average is never reported as a pipeline finding.
- MQCS is reported as not applicable only when the channel has no CMAF Ingest output group; a MediaPackage `PublishMQCS` or `MQCSInputSwitching` setting is never given as the reason MQCS data is missing.
