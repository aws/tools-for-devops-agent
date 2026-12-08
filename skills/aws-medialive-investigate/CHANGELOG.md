# Changelog

## 1.0.0 (2026-10-27)

- Initial contribution to aws/tools-for-devops-agent: MediaLive Deep Investigation.
- Covers channel state, per input type diagnosis (MediaConnect, RTP/RTMP push, pull, Link input devices, SRT), encoding health (ActiveAlerts, DroppedFrames, FillMsec, SvqTime), per output group 4xx/5xx analysis, STANDARD pipeline synchronization, schedule verification including SCTE-35 schedule actions, and encoder log parsing.
- Read-only diagnostics throughout; write operations are surfaced as customer recommendations only.
- Shaped to the AWS Ops Agent (formerly AWS DevOps Agent) skill-eval best practices: a step checklist the agent copies and ticks, a self-check before findings are presented, and the metric, status and field tables relocated to references/lookup-tables.md so they load only with the step that uses them.
- Per input type diagnostic patterns and per destination type checks moved to references/input-type-patterns.md and references/output-destination-checks.md, loaded for the type found. Review round: medialive:ListClusterAlerts, ListMultiplexAlerts and events:ListRules added to the IAM policy for the alert retrieval reference.
- Review round 3, from a field run where the agent reported MQCS as unavailable because the MediaPackage channel had PublishMQCS off: an MQCS subsection in Step 4 (automatic emission for CMAF Ingest output groups, name discovery with list-metrics, OutputGroupName required on the minimum score metric, the six components with ChannelId and Pipeline, the reading of a loss signature) with references/mqcs-metrics.md; ChannelInputErrorSeconds restated as unrecoverable packets in the input with a hand-off to aws-mediaconnect-investigate; the input loss behaviour sequence under FillMsec. Two eval cases cover availability and the loss signature.
- Maintainer review: the IAM policy reduced to the delta against AIDevOpsAgentAccessPolicy v16 (only mediaconnect:GetRouterInputSourceMetadata for MEDIACONNECT_ROUTER inputs; every medialive, CloudWatch, Logs and EventBridge read is covered by the managed policy); README prerequisites say what the managed policy covers instead of restating every action.
