# MediaLive Deep Investigation: Lookup Tables

Metric catalogs, status tables and field tables relocated from SKILL.md so they load
only when the step that uses them runs. Each heading names the SKILL.md step and
subsection the table belongs to; the surrounding instructions stay in SKILL.md.

## Step 1: Channel state analysis

| Field | Healthy | Unhealthy | Notes |
|---|---|---|---|
| `State` | RUNNING | IDLE, CREATE_FAILED, RECOVERING, STOPPING, DELETING | IDLE = not started; RECOVERING = auto-restart |
| `ChannelClass` | STANDARD or SINGLE_PIPELINE | — | Determines expected PipelinesRunningCount |
| `PipelinesRunningCount` | 2 (STANDARD) or 1 (SINGLE_PIPELINE) | Less than expected | Pipeline failure |
| `LogLevel` | ERROR, WARNING, INFO, DEBUG | DISABLED | DISABLED = no encoder logs available |
| `InputAttachments[]` | Non-empty | — | Lists all attached inputs |
| `Destinations[]` | Non-empty | — | Lists all output destinations |
| `EncoderSettings.OutputGroups[]` | Non-empty | — | Output group names for metric dimensions |

## Step 1: Channel state analysis: State interpretation

| State | Meaning | Action |
|---|---|---|
| RUNNING | Normal operation | Proceed with metric analysis |
| IDLE | Channel not started — metrics will not emit | Tell customer; this is not a failure |
| CREATE_FAILED | Channel failed to create | Check error reason in console events |
| RECOVERING | Automatic restart in progress | Expect metric gaps; wait 2–5 min and re-check |
| UPDATING | Config change in progress | Transient; re-check after completion |
| STOPPING/DELETING | Being stopped or removed | Explains sudden metric drop |

## Step 2: Input diagnosis: Input metric collection (per-pipeline)

| Metric | Statistic | Meaning |
|---|---|---|
| InputLossSeconds | Sum | Any > 0 = input not received for that duration |
| ChannelInputErrorSeconds | Sum | Any > 0 = seconds with unrecoverable packets in the input (RTP push, SRT, MediaConnect) |
| NetworkIn | Average | All traffic into MediaLive, not only input; compare against baseline, never read as 0 = loss |
| InputVideoFrameRate | Maximum, Average | Maximum = 0 = no frames received in the period (primary loss signal, all input types) |
| RtpPacketsReceived | Sum | RTP inputs only — packet count baseline |
| RtpPacketsLost | Sum | RTP inputs only — any > 0 = network loss |
| RtpPacketsRecoveredViaFec | Sum | RTP inputs only — FEC working (not an error) |

## Step 3: Encoding diagnosis: Core encoding metrics (per-pipeline)

| Metric | Statistic | Healthy | Unhealthy | Severity |
|---|---|---|---|---|
| ActiveAlerts | Maximum | 0 | > 0 | Critical |
| DroppedFrames | Sum | 0 | > 0 | High — encoder exhaustion |
| FillMsec | Maximum | 0 | > 0 | High — content gap in output |
| SvqTime | Maximum | Near the channel's own baseline | Sustained rise with DroppedFrames > 0 | Medium — quality at risk (no published bands) |
| NetworkOut | Average | Near the sum of the configured output bitrates | Drop or zero | High — query with `ChannelId` + `Pipeline` only; it has no `OutputGroupName` dimension |

## Step 4: Output diagnosis: Per-output-group metrics

| Metric | Statistic | Meaning |
|---|---|---|
| Output4xxErrors | Sum | Destination rejecting pushes (auth, config, not found) |
| Output5xxErrors | Sum | Destination server errors (downstream overloaded/down) |
| ActiveOutputs | Minimum | Below expected = output delivery failing |

## Step 5: Schedule verification: Check for a schedule

| Action type | What it does | Metric impact |
|---|---|---|
| `InputSwitchSettings` | Switches active input | Brief FillMsec spike during switch (normal) |
| `InputPrepareSettings` | Pre-loads next input | No metric impact |
| `PauseStateSettings` | Pauses or resumes pipelines (the listed pipelines are paused) | ActiveOutputs → 0 while paused (deliberate) |
| `Scte35TimeSignalSettings` | SCTE-35 time_signal (segmentation descriptors), the most common SCTE-35 action | No metric impact (signal only) |
| `Scte35SpliceInsertSettings` | SCTE-35 splice_insert | No metric impact (signal only) |
| `Scte35ReturnToNetworkSettings` | Return from a splice_insert break | No metric impact |
| `Scte35InputSettings` | Selects the input whose SCTE-35 messages pass through | No metric impact |
| `StaticImageActivateSettings` / `StaticImageDeactivateSettings` | Overlay on or off | No metric impact |

`describe-schedule` returns each action's `ScheduleActionSettings` under one of these keys; search the response for the key, not an action-type name.
