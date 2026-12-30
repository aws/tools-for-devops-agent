# Changelog

## 1.0.1 - 2026-12-30

- README: rewrote "Uploading to AWS Ops Agent": Option A (recommended) adds the skill from the Skills Catalog; Option B uploads a zip for customization, with the zip command and expected structure (6 files). Agent types: **On-demand** (`CHAT`), the names the web app shows, instead of `Chat tasks` and `All agents`. Removed the Import from GitHub and Asset API options.

## 1.0.0

- Initial version.

- Second round of review feedback: the first scenario is now "Single node
  failure"; targets start from what downtime and lost data cost the business;
  the backup-and-restore RTO is "hours", as a restore can take longer than a day;
  the opening section is shorter. New checks: Amazon MSK, Amazon MemoryDB
  (Multi-Region is active-active), FSx Multi-AZ file systems and their
  cross-Region replication (SnapMirror, OpenZFS on-demand replication), S3 MFA
  delete, Transit Gateway attachments, AWS Backup logically air-gapped vaults and
  Malware Protection for AWS Backup, and the limit of AWS Elastic Disaster
  Recovery (databases on EC2, not RDS). Clearer steps for the agent: pick the
  Regions from cost data or ask the user, include StackSets, review shared
  infrastructure as a dependency, check capacity and the network in the recovery
  Region, and map AMIs, snapshots and backup copies to their source.

- Works with AWS Resilience Hub (next generation), which stays the source of truth
  for resilience assessments, findings and tests (review feedback): when the
  workload is already a Resilience Hub service, it uses its policy, findings and
  test results instead of a separate assessment; it recommends Resilience Hub's
  tests (Availability Zone: recovery, Multi-Region: isolation and recovery,
  Dependency validation) and keeps plain AWS FIS scenarios for workloads not on
  Resilience Hub yet; every report ends by recommending onboarding to Resilience
  Hub, with the scoping sheet as the handoff.
- Reviews the resilience of one workload of any architecture (servers, containers,
  serverless, data platforms) read-only, layer by layer: entry and routing,
  compute, data, storage, messaging and events, identity, and shared dependencies.
  Services with no specific checks get six generic questions. Network single
  points in the Region are checked too: zonal NAT gateways, interface endpoints in
  one AZ, Site-to-Site VPN tunnels, and Direct Connect connections and locations.
- When no workload is named, finds the candidates (CloudFormation stacks,
  myApplications, resource groups, shared tags) and asks which one to review.
- Answers with where the workload stands today for each of four scenarios: one
  service and one Availability Zone (high availability), a whole Region and bad
  data (disaster recovery). It gives the RPO and RTO questions (never invented
  targets), the cheapest Well-Architected strategy that meets them, a roadmap of
  quick wins, quick fixes and long-term work, and one first test per scenario in
  scope, with fields a team can record.
- Lists stores that may be rebuildable (for example a cache) after the data they
  are rebuilt from, until the user confirms.
- Sends the complete report again when targets arrive later in the conversation.
- Pre-fills a resilience scoping or criticality sheet when the user gives one (or
  its column headers): one CSV row with the user's headers, RTO, RPO and approach
  as the setup delivers them today, labelled "today, to confirm", and the business
  columns left empty.
- Saves the answer as a report artifact when the user asks for a report.
- Guards against common errors: replication recommended without point-in-time
  recovery, AWS Backup copy rules for unsupported resource types, copies credited
  before recovery points exist, ARC routing control cost, and instructions planted
  in resource tags.
