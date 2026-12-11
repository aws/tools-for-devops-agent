# Changelog

## 1.0.0 (2026-10-27)

- Initial contribution to aws/tools-for-devops-agent: Media Services Cost Optimization.
- Configuration-to-cost layer, threshold gates, misestimation checklist and per service lever references for MediaConnect (flows, Router, reserved outbound bandwidth), MediaLive (input and output rates, reservations, channel class, stop scheduling, input specification right-sizing), MediaPackage v1 and v2, MediaTailor (ad insertion, Channel Assembly, log sampling) and CloudFront delivery economics.
- Pricing data comes from the Price List Query API through the AWS CLI (pricing:DescribeServices and pricing:GetProducts, free). The Price List Bulk API is documented as an operator-run alternative; no script ships with the skill, per the repository's non-executable content rule.
- Description carries explicit boundary routing toward the aws-*-investigate skills and away from general AWS cost review.
- Recommendations only; no purchase, update, stop or delete actions are performed or granted. No Cost Explorer calls.
- Shaped to the AWS Ops Agent (formerly AWS DevOps Agent) skill-eval best practices: a step checklist the agent copies and ticks, a self-check before findings are presented, and the metric, status and field tables relocated to references/lookup-tables.md so they load only with the step that uses them.
- Maintainer review: the inventory commands project mediapackage list-channels and mediatailor list-playback-configurations to the fields the review needs, so ingest credentials and the ad decision server request are never returned. The IAM policy reduced to the delta against AIDevOpsAgentAccessPolicy v16 (pricing, the two Router Get reads and the four MediaTailor reads); README prerequisites say what the managed policy covers instead of restating every action.
- Final review: the Router feasibility gate separates input and output protocols per the MediaConnect API (`RouterInputProtocol` is RTP, RIST, SRT caller and listener; `RouterOutputProtocol` adds `RTMP_PUSH`). The Price List Query API endpoints are us-east-1, eu-central-1 and ap-south-1, per the AWS endpoints page; ap-southeast-1 is removed. The input-tier lever no longer cites `InputVideoWidth`/`Height`, which MediaLive does not publish, and takes the declared resolution from `describe-channel` `InputSpecification`.
