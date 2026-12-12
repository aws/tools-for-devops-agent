---
name: dynamodb-access-denied-investigation
description: "Diagnose an Amazon DynamoDB access denial: name the policy layer that denied the call and the exact statement to add or remove there. Use this skill, not general IAM knowledge, whenever a DynamoDB request fails with AccessDeniedException or an 'is not authorized to perform' error: no identity-based policy allows the action; an explicit deny in a service control, resource control, permissions boundary, session, VPC endpoint or resource-based policy; cross-account GetItem denied when both sides look right; Query on a GSI denied while the table works; denied only inside the VPC; a table resource policy locking out its own role; INACCESSIBLE_ENCRYPTION_CREDENTIALS; an export, stream mapping or DAX client denied. Not for throttling (dynamodb-throttling-investigation), timeouts (aws-db-connectivity-pathtrace), what-changed forensics (iam-access-navigator), Lake Formation (datalake-access-analyzer) or Bedrock and SageMaker roles (aiml-access-diagnostics). Read-only, recommend-only, control-plane only."
metadata:
  version: "1.0.0"
  author: vgaglia-aws
  summary: "Names the policy layer that denied a DynamoDB call (IAM, boundary, SCP or RCP, resource policy, session, VPC endpoint, KMS, export) and the exact statement to fix. Read-only."
  aws-devops-agent-skills.agent-types: "CHAT, INCIDENT_RCA"
  aws-devops-agent-skills.aws-services: "Amazon DynamoDB, AWS IAM"
  aws-devops-agent-skills.technical-domains: "Databases, Security"
---

# DynamoDB Access Denied Investigation

Answer one question with evidence: which policy layer denied this DynamoDB call, and what is the exact
statement to add or remove at that layer? An `AccessDeniedException` names the principal, the action
and usually the resource, and its context phrase usually names the policy type that denied it. The
usual advice, "attach a policy that allows dynamodb:*", is the wrong layer whenever a permissions
boundary, an organization policy, a resource-based policy, a session policy, a VPC endpoint policy or a
KMS key is the cause, and it is never least privilege. Read the error first and then the policy
documents Steps 4 to 6 name that reach the agent by one of the two routes in Inputs and discovery;
give every layer one verdict token and write each scoped fix that Step 8 gives.

**Operating constraints (read first):**

- **Read-only.** Only Describe, List and Get calls, plus CloudTrail `LookupEvents`. Never
  `PutResourcePolicy`, `PutRolePolicy`, `AttachRolePolicy`, `UpdateAssumeRolePolicy`, `PutKeyPolicy`,
  `EnableKey`, `ModifyVpcEndpoint` or any other write.
- **Recommend-only.** Give each fix that Step 8 gives and the policy it belongs in; the user, the table
  owner or an organization administrator applies it. Never offer to attach, edit or remove a policy
  yourself.
- **Control-plane only.** No item data: never `GetItem`, `Query`, `Scan` or `PutItem` to reproduce a
  denial. The user repeats the denied call after the fix.
- **No simulation, no decoding.** Never call `iam:SimulatePrincipalPolicy`, `iam:SimulateCustomPolicy`
  or `sts:DecodeAuthorizationMessage`. They are not available to the agent: it uses the policy documents
  that reach it by the two routes in Inputs and discovery instead, and each layer takes its token from
  the token order in section (a) of the reference; the IAM policy simulator in the console stays a
  human verification step after the fix.

## Verdict tokens (closed set)

Six tokens, exactly one per layer of each denial: `DENIED_BY` (this layer denies the call; the
operative layer), `WOULD_ALSO_DENY` (a further layer that would deny once the operative layer is
fixed), `ALLOWED_BUT_UNVERIFIABLE` (the reads or the user's statement show that the layer allows the call, but it cannot be proven to pass),
`CANNOT_DETERMINE` (the layer's token depends on a fact that no permitted read returns and no AWS
page states), `NOT_APPLICABLE` (the layer takes no part in this call) and `NOT_EVALUATED` (a read that the layer's token depends on was not made in this answer). Load
[references/REFERENCE.md](references/REFERENCE.md) section (a) Verdict tokens before writing any
verdict, for when each token applies and what it must never be collapsed into.

**Verdict discipline.** The report names one operative layer per denial in a one-line verdict: layer,
token, quoted evidence. The set has no plain allow token, because no simulation proves an allow; the
token order in section (a) of the reference gives the token of a layer whose documents allow the call.
`ALLOWED_BUT_UNVERIFIABLE` is never reported as allowed. A further layer that would deny is `WOULD_ALSO_DENY`, never a contradiction of
the message, because AWS names only one policy type in a message even when several deny. A layer
whose read is denied is never reported clean. Every token, in a live check or a chat answer, comes from
the token order in section (a) of the reference.

## When to Use

Any DynamoDB authorization failure, named table or not: "my Lambda gets AccessDeniedException calling
dynamodb:Query but its role has the permission", an error ending `because no identity-based policy
allows the dynamodb:PutItem action`, a cross-account GetItem denied when both sides look right, "the
error says with an explicit deny in a service control policy, who do I talk to?", a table in
`INACCESSIBLE_ENCRYPTION_CREDENTIALS`, `ExportTableToPointInTime` to a bucket in another account denied,
Query on a GSI denied while Query on the table works, denied only when the app runs inside the VPC, a
table resource-based policy that locked out the team's own role, a Lambda event source mapping on the
table stream stopped with access denied, a DAX client denied, or "which layer is denying my DynamoDB
call: IAM, SCP, resource policy or KMS?".

Referred out (bidirectional boundary; some companion skills publish separately, so name the job if the skill is not in your catalog):

- `dynamodb-throttling-investigation` owns throttling: `ProvisionedThroughputExceededException`,
  `ThrottlingException`, `RequestLimitExceeded` and every throttle ceiling.
- `aws-db-connectivity-pathtrace` owns DynamoDB endpoint reachability: connection timeouts, DNS,
  routes and security groups. An access denied that names the VPC endpoint policy stays here.
- `iam-access-navigator` owns change forensics (what changed, when and by whom), IAM risk triage and
  posture audits. When the user says the deny is new, name the current layer here and hand the
  timeline to `iam-access-navigator` by name. This skill does not run a speculative IAM audit without
  an observed failure.
- `datalake-access-analyzer` owns denials on a Lake Formation governed path (Athena, Glue Data Catalog,
  EMR, Redshift Spectrum, QuickSight), including DynamoDB reached through such a path. A direct
  DynamoDB API denial stays here.
- `aiml-access-diagnostics` owns Bedrock and SageMaker service role chains; attribute only the
  DynamoDB layer, and only when asked.
- `dynamodb-data-health-inspection` owns item-level data health and `dynamodb-latency` owns latency;
  both list access denied, IAM and cross-account failures as out of scope, so those stay here.

Do NOT use it for an IAM question with no DynamoDB call, for a posture audit with no observed failure,
or to apply a fix.

## Reference map

The lookup tables, the per-layer reads, the fix statements and the DynamoDB specifics live in one file.
Load only the section the current step needs:

- Load [references/REFERENCE.md](references/REFERENCE.md) section (a) Verdict tokens when assigning or writing any verdict.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (b) The access denied message and the 15 context phrases and KMS signal when the user supplied an error text (pasted or in a context file; Read routes in Inputs and discovery), to map its context phrase or signal to a layer (Step 1).
- Load [references/REFERENCE.md](references/REFERENCE.md) section (c) Layers L0 to L10 before any read in Steps 4 to 6, for what to read per layer and the IAM action of each read.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (d) Evaluation rules when combining layers into verdicts (Step 7), and for every cross-account, boundary, SCP or RCP case.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (e) Fix catalog when writing a Step 8 fix, for the exact statement shape of each layer.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (f) Fine-grained condition keys when an allow carries a `Condition`, or the denial depends on the key, attribute or parameter values.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (g) KMS and encrypted tables when the table has `SSEDescription`, the status is `INACCESSIBLE_ENCRYPTION_CREDENTIALS`, or the error names KMS.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (h) Export to and import from Amazon S3 when the denied call is `ExportTableToPointInTime` or `ImportTable`, or the denied action is an `s3:` action.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (i) Streams, Lambda event source mappings, Kinesis destinations and DAX when the denial involves a stream, an event source mapping, a Kinesis destination or a DAX client.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (j) Resource-based policy considerations when the table, index or stream has a resource-based policy or one is recommended.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (k) CloudTrail corroboration before Step 3, and whenever the user asks to find the denied call in CloudTrail.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (l) Escalation packet fields when the operative layer stays `CANNOT_DETERMINE`, a denial is High or Critical, or the user asks what to put in a support case.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (m) Severity examples when the severity of a finding is not obvious.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (n) DynamoDB API to IAM action mapping when the denied call is a batch, a transaction, PartiQL, a stream read or DAX, to name the IAM action the fix must allow.
- Load [references/REFERENCE.md](references/REFERENCE.md) section (o) Permission tier of the agent's reads when a read is refused, when the principal is an IAM user, or when asked which reads the default agent role has.
- Load [references/REFERENCE.md](references/REFERENCE.md) section Reference Links when the user asks for the AWS documentation behind a fact.
- Load [assets/sample-auth-context.json](assets/sample-auth-context.json) only when the user asks for a worked example or wants the attribution tested without a live account; it is fictional data for the smoke test (six denials across two accounts of one organization).

## Inputs and discovery

The user may give the error text verbatim (the best evidence), the principal or role, the table name
or ARN, the operation, the Region, the time window and its time zone, the account IDs on each side of
a cross-account call, and whether the call runs through a VPC endpoint. Discover the rest before
asking, with calls only in a live check:

- **Principal:** from the error's `User:` ARN. An `assumed-role` session ARN maps to the role
  `arn:aws:iam::<account>:role/<name>`; read the role, not the session.
- **Table:** from the error's resource ARN, or `dynamodb:DescribeTable` on the name in the agent's
  Region; an index or stream ARN names its table.
- **Region:** the Region in the resource ARN, or the agent's default Region, stated in the report.
- **Window:** the user's window in UTC, or the last 24 hours for CloudTrail management events.

Ask only for what the control plane cannot show: the exact error text, the session policy passed at
`AssumeRole` time, the names of an IAM user's policies when the role cannot list them, and access to
the other account of a cross-account call. Run Steps 3 to 6 (the live check) when asked to check or
investigate, or when an incident is open.

**Read routes.** A policy document or a setting reaches the agent by one of two routes: its own calls
in Steps 3 to 6 of a live check, or the user, who pastes it or supplies it in a context file, in or
outside a live check. An error text comes from the user only, pasted or in a context file; a CloudTrail
event that Step 3 finds corroborates the denial and is not an error text (section (k) of the
reference). The sample file is such a context file (the Reference map says when it loads). Section (a)
of the reference counts a document or a setting from either route as a read; an input that brings none
has no reads.

**Outside a live check** (no request for one and no open incident), Steps 3 to 6 do not run and every
other step runs when its own When line holds. Every layer takes its token from the token order in
section (a) of the reference, with the documents and settings the user supplied as its reads. The
answer is in chat (Report) and ends with a one-line offer of the live check.

## Workflow

Work the steps in order; each line says when the step applies and what it produces. Outside a live
check, Inputs and discovery says which steps run.

- [ ] Step 1: Read the error text first. When: the user supplied an error text (pasted or in a context file; Read routes in Inputs and discovery). Output: principal, action, resource ARN, the context phrase or signal and the layer section (b) of the reference names for it, or "no context phrase".
- [ ] Step 2: Rule out "not authorization". When: always. Output: an authorization failure confirmed, or a hand-off by skill name.
- [ ] Step 3: Corroborate in CloudTrail. When: a live check. Output: the event ID, or "not corroborated" with the reason.
- [ ] Step 4: Read the principal side. When: a live check. Output: identity policies, boundary and trust policy read or marked denied (layers L1, L2, L3, L6).
- [ ] Step 5: Read the resource side. When: a live check. Output: resource-based policies, endpoint policy, key, export or stream settings read or marked denied (layers L5, L7, L8, L9, L10).
- [ ] Step 6: Read the organization side. When: a live check in which section (b) of the reference names L4 for the context phrase, or in which the other layers allow. Output: the SCP and RCP documents, or, when a member account's reads are refused, the refused reads, the quoted error and the L4 token from section (a).
- [ ] Step 7: Assign one token per layer. When: every earlier step whose When line holds is done. Output: the per-layer verdicts and the one-line operative verdict.
- [ ] Step 8: Write the fix and its verification. When: a layer is `DENIED_BY` or `WOULD_ALSO_DENY`; or no layer is `DENIED_BY` and a reference section ties the described symptom to one layer that stays `NOT_EVALUATED` (the conditional fix). Output: the exact statement, the policy it goes in, who applies it, and the check the human runs after (for the conditional fix, the section (e) fix shape in place of the exact statement, and the reads that settle the layer).
- [ ] Validate, then report. When: the verdicts are complete. Output: the report, after the checks in "Validate before reporting" pass.

### Step 1: Read the error text first

Load section (b) of the reference to map the context phrase or signal to a layer before any API call;
section (a), clause 1, gives when it names one and the precedence. When there are reads (Read routes
in Inputs and discovery), they corroborate it.

- Parse the `User:` principal ARN, the action, the resource ARN and the context after it.
- `because no <type> policy allows the <action> action` is an implicit denial;
  `with an explicit deny in a <type> policy` is an explicit denial, sometimes followed by the policy
  ARN. Section (b) gives the layer, if any, that each phrase names for the denied action. Quote the
  phrase in the verdict.
- An index ARN (`table/<name>/index/<index>`) in the resource means the statement must name the index.
- An encoded authorization message is opaque: report it as opaque, ask the user to decode it with their
  own credentials, and continue with the reads, when there are any (section (b)).

### Step 2: Rule out "not authorization" (L0)

- A throttling exception goes to `dynamodb-throttling-investigation`; a connection timeout goes to
  `aws-db-connectivity-pathtrace`. Say so by name and stop for that part.
- `ResourceNotFoundException` on a cross-account call usually means a bare table name resolved in the
  caller's own account (wrong Region or account); recommend the full table ARN (section (d)).
- `ValidationException` is a request shape error, not a policy layer.

### Step 3: Corroborate in CloudTrail

Load section (k) of the reference first. Management events are in `cloudtrail:LookupEvents`; item
calls are data events, logged only when a trail logs data events for the table or stream, which
`cloudtrail:GetEventSelectors` shows. No event found: proceed on the error text the user supplied
(Read routes in Inputs and discovery) and say the event was not corroborated, and that a propagation
delay cannot be ruled out without it.

### Step 4: Read the principal side (L1, L2, L3, L6)

Load section (c) of the reference for the reads and their IAM actions.

- Role: `iam:GetRole` (boundary ARN, trust policy), then its attached and inline policies with their
  default versions. Look for the allow on the exact action and ARN, every `Deny`, and every `Condition`.
- Permissions boundary: the boundary ARN from `iam:GetRole` for a role or `iam:GetUser` for an IAM
  user, then the boundary policy document.
- IAM user: list the user's inline and attached policies and its groups' policies
  (`iam:ListUserPolicies`, `iam:ListAttachedUserPolicies`, `iam:ListGroupsForUser`,
  `iam:ListGroupPolicies`, `iam:ListAttachedGroupPolicies`). These are not in the default permissions
  (section (o)); when the role cannot run them, read a policy by name with `iam:GetUserPolicy` when the
  user gives the name, caveat the finding, and report the listing as refused. The identity layers take
  their tokens from section (a).
- Session policy: not readable; it was passed at `AssumeRole` time. Ask the user; L6 takes its token
  from section (a).

### Step 5: Read the resource side (L5, L7, L8, L9, L10)

- Table, index and stream resource-based policies: `dynamodb:GetResourcePolicy` on the table ARN and on
  the stream ARN from `DescribeTable` (sections (c), (j)).
- VPC endpoint: `ec2:DescribeVpcEndpoints` for the endpoint of the denied action's service (section (c))
  and its `PolicyDocument`, when section (b) names L7 for the context phrase or the call runs inside a VPC. Skip it for the
  calls that section (a), clause 2, names as having no VPC endpoint on the path (sections (h) and (i)).
- Encryption: `SSEDescription` and `TableStatus` from `DescribeTable`, then the key reads (section (g))
  and the caller's statements on `kms:` actions (section (c)). A grant for the caller that
  `kms:ListGrants` shows counts as an allow for the `kms:` actions it gives (section (d)).
- Export or import: point-in-time recovery state, the export record and the bucket policy (section (h)).
- Streams, event source mappings and DAX: section (i).

### Step 6: Read the organization side (L4)

Read the SCPs that apply to the caller's account and the RCPs that apply to the account that owns the
denied action's resource, each with its organizational units and the root (section (c); section (d)
says which side each limits).
From a member account that is not a delegated administrator these reads are refused (`ListRoots`,
`ListParents`, `ListPoliciesForTarget` and `DescribePolicy`; `DescribeOrganization` works from any
account in the organization). L4 then takes its token from section (a); when section (b) names L4 for
the context phrase, section (a), clause 1, gives the evidence (the error text and any policy ARN it
quotes).

### Step 7: Assign one token per layer

Load sections (a) and (d) of the reference. Walk L1 to L10 for each denial and give each layer the token
that the token order in section (a) gives it. A cross-account call is judged by the cross-account rule
in section (d), with the operations it excludes. Never give `DENIED_BY` to two layers of one denial.

### Step 8: Write the fix and its verification (recommend only)

Load section (e) of the reference, and (n) for the IAM action of a batch, transaction, PartiQL, stream
or DAX call. One fix per `DENIED_BY` and `WOULD_ALSO_DENY` layer, at that layer (the conditional fix
below covers the second case of the When line):

- the exact statement (action and ARN, the index ARN for index reads, never `dynamodb:*` on `*`), or
  the exact `Deny` or `Condition` to remove or correct;
- the policy it goes in and who applies it (the caller's team, the table owner, the bucket owner, the
  key administrator, the organization administrator, or whoever calls `AssumeRole`);
- the verification the human runs after applying it: the same call again, or the IAM policy simulator
  in the console.

**Conditional fix.** In the second case of the When line, give the fix shape from section (e) for the
layer the reference section ties the symptom to (section (f), for example, ties a Query denied for one
partition key value and allowed for another to a `dynamodb:LeadingKeys` condition on the caller's
identity-based allow, at the caller's layer for the action in section (a)), name the reads that settle
the layer (in that example, the caller's identity-based policies and, for a table in the caller's
account, the table's resource-based policy, by the resource-based policy rule in section (a), clause
1), and say that the fix holds only if those reads show the cause. The layer's token
stays `NOT_EVALUATED`. A described symptom that no reference section ties to a single layer ("my
Lambda gets AccessDeniedException calling dynamodb:Query but its role has the permission") gets no
fix.

When asked to make the change, decline: this skill is read-only and recommend-only. Give the fix that
Step 8 gives, if any, for the user to apply.

## False-signal rules (do not report these as defects)

- A deny that an organization or a fine-grained condition is meant to produce (a `dynamodb:LeadingKeys`
  condition keeping a tenant to its own partition) is the policy working: report it as Low and name
  the intent.
- One policy type in the message does not prove the other layers allow; never report the unread layers
  as clean.
- No CloudTrail event for a data plane call with data events off is expected, not evidence of a
  misattributed error.
- A missing simulation is a limit of the agent, not an IAM gap to fix with a policy change.

Suppressing a false signal is itself an Info observation: say what was suppressed and why.

## Severity definitions

Severity is assigned per denial; a denial is never downgraded because another is more severe. The
levels are Critical (production access denied now and the fix is outside the caller's account, or an
encrypted table losing access to its key), High (a production path denied with a fix the team can
apply), Medium (a non-production or batch path denied, or a denial with a working fallback), Low (an
intended deny, or a configuration that would deny a planned call) and Info (hand-offs, suppressed false
signals and caveats). Load [references/REFERENCE.md](references/REFERENCE.md) section (m) for the
examples that anchor each level when a severity is not obvious.

## Escalation packet

Add the packet to the report when the operative layer stays `CANNOT_DETERMINE`, a denial is High or
Critical, or the user asks what to put in a support case: what AWS Support or the other account's
owner will ask for, pre-filled. Load section (l) of the reference for the field list and fill every
field or mark it "not available"; it covers the principal ARN, action, resource ARN and Region, a UTC
time window with the timezone stated and the exact error text, the CloudTrail event ID and whether data
event logging was enabled, the per-layer verdict table with the policy documents read for each layer,
and what changed before onset.

## Validate before reporting

Before writing the report or the chat answer, check every denial against these lines; a failed check
means the verdict is corrected first, not footnoted.

- [ ] Every layer carries exactly one token from the closed set, given by the token order in section (a), and each denial has at most one `DENIED_BY` (section (a), clause 1; a denial can have none).
- [ ] The operative layer is the one section (b) names for the error's context phrase or signal (quoted), or the one a read shows (named), by the token order in section (a), never a guess.
- [ ] Every fix is one that Step 8 gives, at the layer Step 8 names, with what Step 8 lists for it, on the exact table, index or stream ARN, and never `dynamodb:*` on `*`.
- [ ] `iam:SimulatePrincipalPolicy` and `sts:DecodeAuthorizationMessage` are stated as not available, with the human step that replaces each.
- [ ] Every refused read is reported as refused and every read not attempted as not checked, never as clean, and its layer's token follows the token order in section (a).
- [ ] A cross-account denial states what the cross-account rule in section (d) gives for its operation; every hand-off names the skill.

## Report

For a live check write `dynamodb-authz-<table>-<YYYY-MM-DD>.md`; outside a live check (Inputs and
discovery), answer in chat with the same verdict lines and no file.
Sections: (1) summary, one verdict
line per denial (operative layer, token, quoted context phrase or the read that decided it, severity),
then the posture line **read-only and control-plane only; nothing was changed and no item data was
read**; (2) the per-layer verdicts L1 to L10 with the policy documents read and the reads that were
denied or not performed; (3) why this layer: the phrase or the statement that decided it and the
layers ruled out; (4) each fix that Step 8 gives, as review-only guidance, with what Step 8 lists for
it; (5) what was not determinable, suppressed false signals (Info), hand-offs by skill name, and the
packet when it applies.

**Questions are plain text.** Write the complete answer first. Any question or offer to the user
(every ask and offer in this file and in the reference) then follows it in plain text, as the
answer's last line. Never call the `ask_user` tool, not even to offer choices: that call ends the
turn without a final answer, so the user never sees the verdicts or the fixes.

OUTPUT RULES. State these facts in full whenever they apply, in chat as well as in the report:

- Name the layer and quote the context phrase. `because no identity-based policy allows` means an
  implicit denial in the caller's identity-based policy, at the layer section (b) names for row 1. Whichever form the message carries, state that an
  explicit denial carries the phrase `with an explicit deny in a <type> policy` and may include the
  policy ARN.
- For each fix that Step 8 gives, give what Step 8 lists for it, with the action and the ARN. For a
  Query or Scan on a GSI or LSI, name the index ARN form `table/<name>/index/<index>` as well as the
  table ARN.
- Say that the agent cannot run `iam:SimulatePrincipalPolicy` or `sts:DecodeAuthorizationMessage`;
  that it uses instead the policy documents that reach it by the read routes in Inputs and discovery;
  that each layer takes its token from the token order in section (a); that an encoded message stays
  opaque until the user decodes it with their own credentials; and that the human runs the IAM policy
  simulator in the console as the verification after applying the fix.
- For a cross-account denial state what the cross-account rule in section (d) gives. For an operation
  the rule covers, that is both sides: the resource-based policy on the table, index or stream
  must allow the caller, and the caller's identity-based policy must allow the action, at the caller's
  layer for that action (section (a); not for the account root user's own calls, section (d)), on that resource's full ARN (the stream ARN for `DescribeStream`,
  `GetRecords` and `GetShardIterator`; `ListStreams` takes `"*"`, section (d)). The caller must
  reference the table by its full ARN, otherwise the request is performed against the caller's own
  account. For an operation the rule excludes (no cross-account support), say that no
  resource-based policy can grant it across accounts and give no resource-based policy fix.
  Cross-account access is not supported for a table encrypted with an AWS managed
  KMS key. Say that the SCPs that apply to the caller's account and the RCPs that apply to the account
  that owns the resource take part (section (d)), and that L4 takes its token from the token order in
  section (a).
- For a table, index or stream resource-based policy fix, say that the policy has a maximum size of
  20 KB, whitespace counted, that after a successful update further updates to the same resource's
  policy are blocked for 15 seconds, and that Block Public Access for DynamoDB rejects a resource-based
  policy that grants public access (for example `"Principal": "*"` without a restricting condition).
- For a stream or event source mapping denial, name the stream's own resource-based policy, separate
  from the table's, as the read that settles that policy's verdict (`dynamodb:GetResourcePolicy` on the
  stream ARN from `DescribeTable`), and offer to run it when it has not been read.
- For an SCP or RCP denial, quote any policy ARN the message quotes, say that no identity-based or
  resource-based policy change in the member account can override it, and name the organization
  administrator as the party that changes it. Whichever of the two denied the call, state both
  message forms so the reader can tell them apart: a service control policy produces
  `with an explicit deny in a service control policy`, and can also deny implicitly with
  `because no service control policy allows the <action> action`; a resource control policy produces
  `with an explicit deny in a resource control policy`.
- For a permissions boundary denial, say that adding identity policy allows cannot exceed the boundary,
  and recommend widening the boundary.
- For a VPC endpoint policy denial, say that connection timeouts, DNS and route problems go to
  `aws-db-connectivity-pathtrace` by name and that the endpoint policy denial itself stays here.
- When the user says the deny is new or asks what changed, say that the current layer is named here,
  that the what-changed-when timeline goes to `iam-access-navigator` by name, and that this skill
  does not run a speculative IAM audit without an observed failure.
- For an encrypted table in `INACCESSIBLE_ENCRYPTION_CREDENTIALS`, say that archival begins when the key
  remains inaccessible for more than seven days, with the statuses `ARCHIVING` and `ARCHIVED`, and that
  cross-account access through a resource-based policy is not supported for a table encrypted with an
  AWS managed KMS key (a cross-account caller needs a customer managed key).
- For an IAM user, say that the default agent permissions do not include the listing actions. When
  the role cannot list the user's policies, say that the user's inline and attached policies and group
  memberships could not be listed, and ask for the policy names.
