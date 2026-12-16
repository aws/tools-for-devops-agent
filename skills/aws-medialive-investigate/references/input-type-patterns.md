# MediaLive Input Type Diagnostic Patterns

Per input type checks for Step 2 of SKILL.md. Read only the section for the
input `Type` returned by `describe-input`.


## MEDIACONNECT inputs

If upstream MediaConnect was confirmed healthy:
- Problem is at the MC→ML delivery path
- Check: MC output metrics (OutputConnected, OutputDisconnections)
- Check: MC `OutputBitRate` against ML `InputVideoFrameRate` (Maximum = 0 means no frames);
  `NetworkIn` includes non-input traffic, so it can only show a drop against baseline
- Input security groups are not used for MediaConnect inputs; do not check one

If upstream MediaConnect was NOT checked:
- Investigate the upstream flow first with aws-mediaconnect-investigate

## MEDIACONNECT_ROUTER inputs

- MediaLive receives input from a MediaConnect Router output (IP-based: RTP, RIST,
  SRT caller or listener, RTMP push)
- Similar diagnostics to MEDIACONNECT — check the router output health
- Verify the router input source is active via `get-router-input-source-metadata`
- Check router output metrics: `RouterOutputBitRate` with `RouterOutputName`,
  `RouterOutputID`, `AvailabilityZone` and `DownstreamMediaLiveInputID`, and
  `RouteBitRate` / `RouteNotRecoveredPackets` for the route feeding it
  (`OutputEnabled` is a flow-output metric, not a router one)

## RTP_PUSH inputs

- Source pushes RTP to MediaLive's IP:port
- Check `InputSecurityGroups` → CIDR allow-list includes source IP
- Key metrics: `RtpPacketsReceived`, `RtpPacketsRecoveredViaFec`, `RtpPacketsLost`
- `InputLossSeconds` > 0 or `InputVideoFrameRate` Maximum = 0 with security group OK →
  source encoder not sending

## RTMP_PUSH inputs

- Source pushes RTMP to MediaLive's endpoint
- Check input endpoint URLs from `describe-input → Destinations[]`
- `InputVideoFrameRate` Maximum = 0 (and the input loss alert) → source not publishing to
  the RTMP endpoint. `InputLossSeconds` does not apply to RTMP push.
- If RTMP_PUSH with two endpoints (STANDARD channel): both must receive for full redundancy

## RTMP_PULL / URL_PULL inputs

- MediaLive pulls from source URL
- Check `Sources[].Url` — is the source accessible?
- `InputLossSeconds` does not cover pull inputs (RTP Push and MediaConnect only);
  use `InputVideoFrameRate` Maximum = 0, the input loss alert (5302) and the HTTP
  Get alerts to see a failing pull (source down, auth expired, network)
- These inputs retry automatically on failure

## INPUT_DEVICE (Elemental Link)

```
aws medialive describe-input-device --input-device-id $DEVICE_ID \
  --no-cli-pager --output json
```

Check `ConnectionState` (CONNECTED/DISCONNECTED) and `DeviceState` (IDLE/STREAMING),
with `InputVideoFrameRate` Maximum = 0 on the channel as the loss signal.
`InputLossSeconds` does not apply to Link inputs.

## SRT_CALLER inputs

- MediaLive calls out to source SRT listener
- Check `SrtSettings.SrtCallerSources[]` (`SrtListenerAddress`, `SrtListenerPort`,
  `StreamId`, `MinimumLatency`); `Sources[]` is empty for SRT inputs
- `InputVideoFrameRate` Maximum = 0 with `ChannelInputErrorSeconds` or the input loss
  alert → SRT connection failed or lossy (firewall, wrong passphrase, endpoint down)

## SRT_LISTENER inputs

- The source calls in to MediaLive's SRT listener
- Check `SrtSettings.SrtListenerSettings` (`StreamId`, `MinimumLatency`, `Decryption`)
  and the input's `Destinations[]` for the listener address the source must reach
- Same loss signals as SRT_CALLER: `InputVideoFrameRate` Maximum = 0,
  `ChannelInputErrorSeconds`, the input loss alert
