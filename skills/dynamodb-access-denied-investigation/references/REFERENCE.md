# Reference: DynamoDB authorization layers, context phrases and fixes

`SKILL.md` carries the workflow and points here, section by section, for the lookup material: the
verdict tokens, the context phrases and the layer each names, the reads per layer, the evaluation
rules, the exact fix statements, the DynamoDB specifics (condition keys, KMS, export and import,
streams and DAX, resource-based policies, CloudTrail), the escalation packet, severity examples, the
API to IAM action mapping, the permission tier of every read, and the AWS documentation behind every
fact. All account IDs, names and ARNs below are documentation placeholders.

## (a) Verdict tokens

Every layer of a denied call gets exactly one token. The set is closed; never invent another.

| Token | Meaning | Never |
|---|---|---|
| `DENIED_BY` | this layer denies the call; the operative layer | give it to more than one layer of one denial |
| `WOULD_ALSO_DENY` | this layer would deny the call once the operative layer is fixed | call it a contradiction; AWS names only one policy type in a message even when several deny |
| `ALLOWED_BUT_UNVERIFIABLE` | the reads or the user's statement show that this layer allows the call, but the agent cannot prove the layer passes | collapse it into "allowed" |
| `CANNOT_DETERMINE` | the layer may apply, and its read was refused or no call can read it, or the read of the resource-based policy its test depends on was refused (clause 1), or the listing of the caller's identity-based policies was refused after a read of only some of them (the partial-read rule), or no AWS page says whether the call involves it (L8 in the case before clause 1) | report it as clean |
| `NOT_APPLICABLE` | the layer does not take part in this call | use it for a layer that takes part but was not read |
| `NOT_EVALUATED` | the layer was not checked in this answer, or the resource-based policy its test depends on was not read (clause 1), or the listing of the caller's identity-based policies was not made after a read of only some of them (the partial-read rule) | use it for a read that was attempted and refused, in a live check or as the user or a context file reports it |

**Token order.** Apply this rule to each layer of each denial; the first clause that holds gives the
token. Every other line of this skill that gives a token follows this order. L1 and L2 judge the
caller's identity-based policy statements on every `dynamodb:` action except the stream actions,
whatever its resource: a table, index, export or import ARN, or `"*"` (for example
`dynamodb:DescribeImport` on the import ARN, section (n)). The caller's identity-based policy statements
on every other action this skill names are judged at one layer each: `sts:AssumeRole` at L6, `kms:`
actions at L8, the `s3:` actions of an export or import and the CloudWatch Logs (`logs:`) actions of an
import at L9, stream actions and `dax:` actions at L10. Every other policy type stays at its own layer
whatever the action. **The caller's layer for an action** is the layer this paragraph gives the caller's
identity-based policy statements on that action, with L2 rather than L1 for an allow whose `Condition`
did not match or a matching `Deny` on a `dynamodb:` action other than a stream action (rows 1 and 2).
With no read of the caller's identity-based policies, row 1 names L1 and row 2 names L2 for such an action.
Every line of this skill that says where the caller's identity-based policy must allow an action points
to this term. No such line applies to a call made with the account root user's own credentials (the
root user bullet in section (d)).
**In another account:** in the clauses below, a resource is in another account when an
account other than the caller's owns it, and a `"*"` resource is judged as in the caller's account
(`dynamodb:ListStreams`, for example, returns "an array of stream ARNs associated with the current
account and endpoint", section (i)). Each clause looks at the resource it names, not at the other
resources of the call: an export to a bucket in another account (section (h)) has its bucket in another
account and its table in the caller's account.

**L8 on a call with no stated key use.** One case comes before clause 1. It covers a `dynamodb:` call
that reads or writes no item data in the table or its indexes and no stream record data, and selects no
KMS key. Of the calls this skill names, these are such calls: `DescribeTable`, `UpdateTable` when it
does not change the table's key, `DescribeStream`, `GetShardIterator`, `ListStreams`, `ListTables`,
`DescribeExport`, `DescribeImport`, `ListExports`, `ListImports`, `DescribeContinuousBackups`,
`DescribeKinesisStreamingDestination`, `GetResourcePolicy` and `PutResourcePolicy`. On such a call L8 is
`CANNOT_DETERMINE`, whatever the other reads of L8 show, unless row 16 applies to the denial (then
clause 1 or clause 3 gives L8 its token, as on any call) or a read shows that the table the call names
(the table its index, stream, export or import belongs to) uses an AWS owned key (then clause 2 gives
L8 `NOT_APPLICABLE`; the DynamoDB encryption at rest usage notes page says "DynamoDB does not need
additional authorization to use the default AWS owned key to protect the DynamoDB tables in your AWS
account."). The same page ties the table's key to data access: "When you access an encrypted DynamoDB table, DynamoDB needs to decrypt the
table key so that it can decrypt the keys below it in the hierarchy. It then decrypts the data in the
table." No AWS page says whether a call of this class involves the key. The clauses still decide L8 for
every other call: the calls that read or write item or stream record data (the item, batch, transaction
and PartiQL calls, `GetRecords`, a Lambda event source mapping), `ExportTableToPointInTime` and
`ImportTable` with the `kms:` calls of an export or import, every `CreateTable` call (it sets the new
table's encryption; the same page says "By default, DynamoDB uses an AWS owned key", and for that key
clause 2 gives L8 `NOT_APPLICABLE`) and an `UpdateTable` call that changes the table's key.

1. `DENIED_BY`: section (b) names the layer, through the error's context phrase (rows 1 to 15) or a
   signal (row 16 for KMS, and the lines for `sts:AssumeRole`, for `kms:` actions, for `s3:` actions
   during an export or import, for `logs:` actions during an import, for stream actions or a Lambda
   event source mapping, and for `dax:` actions). When more than one of these applies to a denial, this
   precedence names the one layer: a context phrase names its layer, through the signal line for the
   denied action where one applies (a phrase that line says to decide as no context phrase counts as
   none here); with no context phrase, row 16 names L8 when it applies; otherwise the signal line for the
   denied action, where one applies, names the caller's layer for the denied action (above). Section
   (b) names no layer when none of these applies, or when only that signal line applies and the reads
   of the caller's layer show that it allows the call or a read shows that section (d) does not
   require an allow from that layer (by the test in clause 1 and its resource-based policy rule); the
   reads then decide by this order, as for no context phrase. The IAM
   access denied page says "If multiple policy types deny an authorization request, AWS includes only
   one of those policy types in the error message", so a context phrase names one layer and other
   layers can still deny. Of `INACCESSIBLE_ENCRYPTION_CREDENTIALS` the `TableDescription` reference says
   "The AWS KMS key used to encrypt the table in inaccessible. Table operations may fail due to failure
   to use the AWS KMS key." When a context phrase names another layer and row 16 applies too (for
   example `TableStatus` reads `INACCESSIBLE_ENCRYPTION_CREDENTIALS`), that read shows that L8 denies
   too, and clause 3 gives L8 its token. When section (b) names no layer, it is the first layer in L1 to L10
   order whose read shows that it denies the call: a missing allow on the exact action and ARN where
   section (d) requires an allow from that layer (when the denied action's resource is in the caller's
   account, by the principal the resource-based policy's allow names), or a matching `Deny`. An
   identity-based policy allow whose `Condition` did not match is a missing allow at the caller's layer
   for that action (above); a non-matching `Condition` in any other policy's allow is a missing allow at
   that policy's layer. **The resource-based policy rule:** when the denied action's resource is in the
   caller's account, the missing-allow half of this test depends on the resource-based policy that
   section (d) names for the action (the table, index or stream policy for a `dynamodb:` action, the
   role trust policy for `sts:AssumeRole`, the key policy for a `kms:` action, the bucket policy for an
   `s3:` action) and on the principal its allow names, unless clause 2 rules that policy out by the
   shape of the call (for example L5 for an operation that the DynamoDB page on operations that support
   resource-based policies gives "No" under "Resource-based policy support", section (j)). While that
   policy was not read (a read not attempted, or a described symptom with no live check), this test
   gives no token to a layer whose requirement in section (d) depends on that policy (the caller's layer
   for the action, L3 and the session policy at L6, which limit the caller's identity-based allow) when
   its read shows a missing allow on the action and no matching `Deny`, even when that layer's own
   documents were read: clause 6 gives it `NOT_EVALUATED` until the policy is read, unless clause 5
   holds for it first (for example a session policy at L6, which no call can read), and the answer names
   that policy as the read still to make. When the read of that policy was attempted and refused, clause
   5 gives such a layer `CANNOT_DETERMINE`. This holds for a layer that judges more than one document
   and was partly read: L6 with the caller's `sts:AssumeRole` statements read and the role trust policy
   not read, L8 with the caller's `kms:` statements read and the key policy or the key's grants not
   read, L9 with the caller's `s3:` statements read and the bucket policy not read. **The grant half,
   for a `kms:` action:** a grant for the caller that gives the action is an allow at L8 by itself, in
   either account, whatever the key policy names and also when the key policy was not read (clause 4;
   section (d), key policy bullet). So, in either account, while the grants on the key were not listed
   (a `kms:ListGrants` read not attempted, or a described symptom with no live check), a missing allow
   on that action at L8 (in the key policy, in the caller's `kms:` statements, or in both) gives L8 no
   token from this test: clause 6 gives L8 `NOT_EVALUATED`, unless clause 5 holds for L8 first (for
   example the key policy read was refused), and the answer names `kms:ListGrants` as
   the read still to make. When that listing was attempted and refused, clause 5 gives L8
   `CANNOT_DETERMINE`. When L8's reads already show the action allowed without a grant (the key policy
   allows it, together with the caller's IAM allow at the caller's layer for that action (above) wherever
   section (d) requires one), the listing does
   not change L8's token (clause 4). The matching-`Deny` half of the test needs neither read.
   The rule does not reach a `dax:` action, which has no resource-based policy
   (section (b)), the CloudWatch Logs actions of an import, whose resource-based policy section (d)
   treats as allowing none, or a layer that section (b) names. The part of the rule before the grant
   half does not reach a resource in another account, where the cross-account rule of section (d)
   requires the caller's identity-based allow whatever that resource's policy says (for a `kms:`
   action, that allow or a grant, so the grant half reaches a key in another account too). A layer that section (b) names is `DENIED_BY` even when its document
   cannot be read; the error text and any policy ARN it quotes are then the evidence, and the answer
   says the document could not be read. At most one layer per denial.
2. `NOT_APPLICABLE`: the shape of the call or a read shows that the layer takes no part (no item of this
   clause gives L8 its token while row 16 applies to the denial: L8 then takes its token from clause 1,
   or from clause 3 when a context phrase names another layer): no permissions boundary attached; a
   table, index or stream resource-based policy (L5) that is absent, when that table, index or stream
   is in the caller's account; a layer that section (d) does not require to allow
   this call, by the test in clause 1 and its resource-based policy rule (never while the policy that
   rule names was not read or its read was refused), and whose read shows no allow that applies to the
   principal and
   the action (no statement for them, only allows whose `Condition` did not match, or, in the
   resource-based policy of a resource in the caller's account, only allows whose principal is the
   caller's AWS account, which delegate to the account and leave the action to the caller's
   identity-based policy at the caller's layer for that action (above), section (d)) and no matching `Deny` (never the resource-based policy of the
   denied action's resource when that resource is in another account, which the cross-account rule of
   section (d) governs); L5 for a call that touches no table, index or stream, and L8 for a call that
   touches no table and uses no KMS key (an `sts:AssumeRole` call alone); L8 for the DynamoDB API
   requests that a DAX client sends to the DAX cluster: the item covers the DAX client's own KMS
   permissions (the cluster's service role, not the client, makes the DynamoDB requests, and only the cluster's IAM
   policy is in effect on them, section (i)), while the key's state affects the cluster's requests too
   (row 16, above);
   L5 for `CreateTable`, `DescribeExport`, `DescribeImport`, `ImportTable`, `ListExports`,
   `ListImports`, `ListStreams` and `ListTables`, the operations this skill names that the DynamoDB page
   on operations that support resource-based policies gives "No" under "Resource-based policy support"
   (section (j)), and for the `s3:`, CloudWatch Logs and `kms:` actions of an export or import and the
   `kms:` actions DynamoDB makes for a table encrypted with a KMS key, which no table, index or stream
   policy judges (section (j)); L5 for a call
   whose denied action's resource is in another account, when the same page gives the operation "No"
   under "Cross-account support": of the operations this skill names, those eight and
   `ExportTableToPointInTime`, `ExecuteStatement`, `BatchExecuteStatement`,
   `DescribeContinuousBackups`, `DescribeKinesisStreamingDestination`, `GetResourcePolicy` and
   `PutResourcePolicy` (section (d), the cross-account rule; in the caller's account the items above
   decide L5 for them as before);
   L6 for a call other than
   `sts:AssumeRole` made with an IAM user's own credentials or the account root user's (no session
   policy, section (d), and no role is assumed); no VPC endpoint on the path (never one of the caller's for a
   call a service makes for the caller: the `s3:` calls of an export or import, the CloudWatch Logs
   calls of an import, and the `kms:` calls that Amazon S3 makes for SSE-KMS objects or DynamoDB makes
   for a table encrypted with a KMS key, section (h); never one for the DynamoDB API requests that a
   DAX client sends to the DAX cluster, section (i)); an AWS owned key on the table (for
   `CreateTable`, the key the request selects, an AWS owned key by default) and no KMS key in an export or import (section (h));
   the call is not an export or import (an export is an `ExportTableToPointInTime` call and an
   import an `ImportTable` call, with the `s3:`, CloudWatch Logs and `kms:` calls made for them,
   section (h); a `DescribeExport`, `DescribeImport`, `ListExports` or `ListImports` call on its own
   is neither: the Service Authorization Reference gives each of these operations its one IAM action,
   `dynamodb:DescribeExport`, `dynamodb:DescribeImport`, `dynamodb:ListExports` and
   `dynamodb:ListImports`, judged at the caller's layer, above); no stream, event source mapping,
   DAX client or `dax:` action in the call; on any call, each of L1 and L2 that is not the caller's
   layer for any action of the call, as the shape of the call or a read of the caller's identity-based
   policies shows (above: those statements are judged at the caller's layer; a stream read, a DAX client
   or an `sts:AssumeRole` call alone makes neither L1 nor L2 the caller's layer; a denial whose principal
   is the DAX cluster's service role is a `dynamodb:` call with that role as the caller, section (i));
   L1 and L2 for a call made with the account root user's own credentials (no identity-based policy
   can be attached to the root user, section (d), root user bullet);
   L5 for a
   `dax:` action alone (DAX does not support resource-based policies, section (b)); L4 when SCPs cannot
   apply to the principal (its account is in no organization, or is an organization's management
   account) and RCPs cannot apply to the denied action's resource (its account is in no organization,
   or is an organization's management account; a `"*"` resource is in the caller's account, above),
   section (d).
3. `WOULD_ALSO_DENY`: a read shows that this layer denies the call too, by the test in clause 1 and its
   resource-based policy rule: a further missing allow, or a matching `Deny`; for L8 also row 16 when a
   context phrase names another layer (clause 1).
4. `ALLOWED_BUT_UNVERIFIABLE`: the reads or the user's statement show that this layer allows the call
   by the test in clause 1 and its resource-based policy rule, and it is not proven:
   a `Condition` with runtime context, a user policy that cannot be listed, a read not made or refused,
   and in every case the missing simulation. A layer allows the call by that test when at least one of
   its documents allows the principal and the action, and so does every document that section (d)
   requires to allow at this layer (for SCPs, an `Allow` at every level from the root to the account).
   A grant for the caller that gives a `kms:` action shows by itself that L8 allows that action (the
   grant half).
   An allow whose principal is the caller's AWS account, in a table, index or stream policy, a key
   policy, a bucket policy or a role trust policy, counts only together with the caller's
   identity-based allow it delegates to (section (d); not for the account root user's own calls, root
   user bullet), which is judged at the caller's layer for the action (above). Where that is this same
   layer, the layer allows the call only when both are shown. Where it is another layer (always so for a
   table, index or stream policy), that layer takes its own token; for a resource in another account
   the account allow satisfies L5 (the cross-account rule), and in the caller's account such an allow
   is no allow at L5 (clause 2).
   A report that the same call works in another setting (from
   outside the VPC, with another partition key value) tells the agent where to look and is not evidence
   that any layer allows: condition keys such as `aws:SourceVpc`, `aws:SourceVpce`, `aws:SourceIp` and
   `dynamodb:LeadingKeys` (section (f)) can appear in a policy at more than one layer.
5. `CANNOT_DETERMINE` (also L8 in the case before clause 1, which comes first): no call can read the
   layer (a session policy, in a live check or a chat answer),
   or the read of this layer was attempted and refused, in a live check or as the user or a context file
   reports it, or the read of the resource-based policy that clause 1's test depends on for this layer
   was refused, or for L8 the listing of the key's grants that it depends on was refused (clause 1, the
   resource-based policy rule), also after a read of only some of the caller's identity-based policies
   (the partial-read rule below) whose documents show no allow on the action that clause 1 counts and
   no matching `Deny`, whether the listing of those policies was not made or was refused; or the
   listing of the caller's identity-based policies was refused after a read of only some of them (the
   partial-read rule below).
6. `NOT_EVALUATED`: the layer was not read in this answer: a described symptom with no live check, or a
   read not attempted; or the resource-based policy that clause 1's test depends on for this layer was
   not read, or for L8 the key's grants that it depends on were not listed (clause 1, the resource-based
   policy rule); or the listing of the caller's identity-based policies was not made after a read of
   only some of them (the partial-read rule below).

A read is a call that returned the layer's document or settings, or the document or settings as the
user supplies them (pasted, or in a context file). **The partial-read rule:** a read of only some of
the caller's identity-based policies covers only the documents it returned. Such a read is one or more
of a role's inline or attached policies, or of an IAM user's inline, attached or group policies, read
by name or supplied by the user (pasted, or in a context file), while the listing of that role's or
user's policies was not made or was refused. An allow or a matching `Deny` in those documents counts; a
missing allow or a missing statement does not, because a policy that was not listed may hold one. So,
unless row 1 or 2 applies to the denial or the shape of the call rules the layer out (clause 2), such a
read with no matching `Deny` on the action in those documents does not show that L1 or L2 takes no part
in the call, because a policy that was not listed may hold a plain allow (L1) or a matching `Deny` (L2):
L2 takes its token from clause 5 or 6 as below, also when they hold an allow, and so does L1 when their
only allows on the action have a `Condition` that did not match. For the caller's statements at L6, L8,
L9 and L10, which have no L1 and L2 split, documents whose only allows on the action have a `Condition`
that did not match show no allow (clause 1 counts such an allow as a missing allow), so clause 4 does
not take them as an allow, and the next sentence applies to them. When those documents show neither an allow nor a matching `Deny` on the action, and
the layer's other reads give it no token by clauses 1 to 5 (for example a key policy whose only
allow for the caller is the statement that allows access to the AWS account, with the grants listed
and none for the caller), clause 6 gives the layer `NOT_EVALUATED` while the
listing was not made, and clause 5 gives it `CANNOT_DETERMINE` when the listing was refused; the answer
names the listing as the read still to make. The rule holds at the caller's layer for every action (L1
or L2, and the caller's statements at L6, L8, L9 and L10, above), because an allow in any one of those
documents is enough. It does not reach L4, where section (d) requires an SCP allow at every level, so
an SCP level read with no allow already shows a deny, and an RCP denies only through a matching `Deny`;
nor a layer that judges one document. An encoded authorization message is a message with no context phrase until the
user decodes it; each layer is decided by this order.

There is no plain allow token. A layer that allows the call by the test in clause 4 is
`ALLOWED_BUT_UNVERIFIABLE`: the agent reads documents and never runs a simulation (section (o)), so it never
proves an allow.

The one-line verdict names the operative layer, the token and the evidence, for example
`L5 table resource-based policy: DENIED_BY ("because no resource-based policy allows the dynamodb:GetItem action")`.

## (b) The access denied message and the 15 context phrases and KMS signal

Most access denied messages follow `User {user} is not authorized to perform {action} on {resource}
because {context}`. Read the principal ARN, the action, the resource ARN and the context first.

- An implicit denial (no applicable allow) says `because no {type} policy allows the {action} action`.
- An explicit denial (a `Deny` statement) says `with an explicit deny in a {type} policy`, and may add
  the policy ARN: `with an explicit deny in a {type} policy: {policy ARN}`. No ARN appears when an
  inline policy caused the denial.
- When several policy types deny one request, AWS includes only one of those policy types in the
  message. The other layers can still deny; read them.

| # | Context phrase (or signal) | Layer |
|---|---|---|
| 1 | `because no identity-based policy allows the <action> action` | the caller's layer for the action (section (a)), identity policy, implicit |
| 2 | `with an explicit deny in an identity-based policy` | the caller's layer for the action (section (a)), identity policy, explicit deny |
| 3 | `because no permissions boundary allows the <action> action` | L3 permissions boundary |
| 4 | `with an explicit deny in a permissions boundary` | L3 permissions boundary |
| 5 | `because no service control policy allows the <action> action` | L4 service control policy |
| 6 | `with an explicit deny in a service control policy` | L4 service control policy |
| 7 | `with an explicit deny in a resource control policy` | L4 resource control policy |
| 8 | `because no resource-based policy allows the <action> action` | L5 table, index or stream resource-based policy |
| 9 | `with an explicit deny in a resource-based policy` | L5 table, index or stream resource-based policy |
| 10 | `because no session policy allows the <action> action` | L6 session policy |
| 11 | `with an explicit deny in a session policy` | L6 session policy |
| 12 | `because no role trust policy allows the sts:AssumeRole action` | L6 role trust policy |
| 13 | `with an explicit deny in the role trust policy` | L6 role trust policy |
| 14 | `because no VPC endpoint policy allows the <action> action` | L7 VPC endpoint policy |
| 15 | `with an explicit deny in a VPC endpoint policy` | L7 VPC endpoint policy |
| 16 | a KMS error on the operation, or `TableStatus` `INACCESSIBLE_ENCRYPTION_CREDENTIALS` | L8 KMS key state, key policy or grant |

Signals outside the grammar:

- The denied action is `s3:PutObject`, `s3:AbortMultipartUpload`, `s3:PutObjectAcl`, `s3:GetObject` or
  `s3:ListBucket` during an export or import. No context phrase, or a phrase naming an identity-based
  policy (rows 1 and 2): the caller's layer for the action (section (a)), the caller's `s3:` statement.
  A phrase naming a resource-based policy (rows 8 and 9): L9, the bucket policy. Rows 14 and 15 do not
  apply to these actions, because no VPC endpoint of the caller is on their path (section (h)): quote
  the phrase and decide the layer as for no context phrase. A phrase naming any other policy type (rows
  3 to 7 and 10 to 13): that type's layer by its row, for example L3 for a permissions boundary or L4
  for a service control policy, and the fix is that layer's fix in section (e).
- The denied action is `dynamodb:GetRecords`, `dynamodb:GetShardIterator`, `dynamodb:DescribeStream` or
  `dynamodb:ListStreams`, or a Lambda event source mapping reports it cannot access the stream. No
  context phrase, or a phrase naming an identity-based policy (rows 1 and 2): the caller's layer for the
  action (section (a)), the consumer's stream statement. A phrase naming a resource-based policy (rows 8
  and 9): L5, the stream's resource-based policy. A phrase naming any other policy type (rows 3 to 7 and
  10 to 15): that type's layer by its row, and the fix is that layer's fix in section (e).
- The denied action starts with `dax:`. No context phrase, or a phrase naming an identity-based policy
  (rows 1 and 2): the caller's layer for the action (section (a)), DAX authorization in the DAX client's
  identity policy. Rows 8 and 9 do not apply to a `dax:` action, because DAX does not support
  resource-based policies: quote the phrase and decide the layer as for no context phrase. Rows 14 and
  15 apply to a DAX management API, the calls that the DAX PrivateLink page says interface endpoints
  carry ("DAX management APIs such as `CreateCluster`, `DescribeClusters`, and `DeleteCluster`"): L7 by
  the row. They do not apply to the DynamoDB API requests that a DAX client sends to the DAX cluster
  (for example `dax:GetItem` and `dax:Query`), because no VPC endpoint is on their path (section (i)):
  quote the phrase and decide the layer as for no context phrase. A phrase naming any other policy type
  (rows 3 to 7 and 10 to 13): that type's layer by its row, and the fix is that layer's fix in section
  (e).
- The denied action is `sts:AssumeRole`. No context phrase, or a phrase naming an identity-based policy
  (rows 1 and 2): the caller's layer for the action (section (a)), the caller's `sts:AssumeRole`
  statement. A phrase naming a resource-based policy (rows 8 and 9) or the role trust policy (rows 12
  and 13): L6, the role trust policy, the resource-based policy of a role (section (d)). A phrase naming
  any other policy type (rows 3 to 7, 10, 11, 14 and 15): that type's layer by its row, and the fix is
  that layer's fix in section (e).
- The denied action starts with `kms:`, for example `kms:Decrypt` during an import of SSE-KMS objects or
  `kms:GenerateDataKey` during an SSE-KMS export (section (h)). No context phrase, or a phrase naming an
  identity-based policy (rows 1 and 2): the caller's layer for the action (section (a)), the caller's
  `kms:` statement. A phrase naming a resource-based policy (rows 8 and 9): L8, the key policy, the
  resource policy of a KMS key (section (d)). Rows 14 and 15 do not apply to these actions: each `kms:`
  call this skill names is one that Amazon S3 makes for SSE-KMS objects or DynamoDB makes for a table
  encrypted with a KMS key, and no VPC endpoint of the caller is on its path (section (h)): quote the
  phrase and decide the layer as for no context phrase. A phrase naming any other policy type (rows 3 to
  7 and 10 to 13): that type's layer by its row, and the fix is that layer's fix in section (e). Row 16
  gives L8 too.
- The denied action starts with `logs:` during an import. No context phrase, or a phrase naming an
  identity-based policy (rows 1 and 2): the caller's layer for the action (section (a)), the caller's
  CloudWatch Logs statement. A phrase naming a resource-based policy (rows 8 and 9): L9; no read in
  section (c) returns that policy, so the quoted phrase is the evidence (section (a), clause 1). Rows 14
  and 15 do not apply to these actions, because no VPC endpoint of the caller is on their path (section
  (h)): quote the phrase and decide the layer as for no context phrase. A phrase naming any other policy
  type (rows 3 to 7 and 10 to 13): that type's layer by its row, and the fix is that layer's fix in
  section (e).
- With no context phrase, the six lines above give the caller's layer for the denied action (section
  (a)) only when row 16 does not apply, and only until a read of that layer shows that it allows the
  call, or a read shows that section (d) does not require an allow from it (by the test in clause 1
  and its resource-based policy rule); the reads then decide. Section (a), clause 1, states the precedence when more than one part of
  this section applies to a denial.
- An encoded authorization message (a long opaque string after `Encoded authorization failure
  message:`) cannot be decoded by the agent (section (o)). Report it as opaque, treat it as a message with no context
  phrase until the user decodes it with `aws sts decode-authorization-message` under their own
  credentials (section (a)), and continue with the reads.
- No context phrase at all: some messages omit it. Decide each layer by the order in section (a), and
  say the message did not name a layer.

## (c) Layers L0 to L10: what to read and the IAM action for each read

| Layer | What the skill reads | IAM action of the read |
|---|---|---|
| L0 not authorization | the error text only | none |
| L1 identity policy, implicit | the role's attached and inline policies; for a user, its inline and attached policies and its groups' policies, or, when those cannot be listed, a user policy whose name is known | `iam:GetRole`, `iam:ListAttachedRolePolicies`, `iam:ListRolePolicies`, `iam:GetRolePolicy`, `iam:GetPolicy`, `iam:GetPolicyVersion`; users: `iam:GetUser`, `iam:ListUserPolicies`, `iam:ListAttachedUserPolicies`, `iam:ListGroupsForUser`, `iam:ListGroupPolicies`, `iam:ListAttachedGroupPolicies` (optional, section (o)), `iam:GetUserPolicy`, `iam:GetGroupPolicy` |
| L2 identity policy, explicit deny or condition | the same documents, with every `Deny` and every `Condition` block on the action | same as L1 |
| L3 permissions boundary | `PermissionsBoundary` from `GetRole` for a role, or from `GetUser` for an IAM user (its response element `User` carries `PermissionsBoundary`), then that policy's default version | `iam:GetRole`, `iam:GetUser`, `iam:GetPolicy`, `iam:GetPolicyVersion` |
| L4 SCP or RCP | the policies attached to the caller's account (SCPs) and to the account that owns the denied action's resource (RCPs), each with its organizational units and the root (section (d)), of type `SERVICE_CONTROL_POLICY` and `RESOURCE_CONTROL_POLICY` | `organizations:ListParents`, `organizations:ListPoliciesForTarget`, `organizations:DescribePolicy`, `organizations:DescribeOrganization`, `organizations:ListRoots` |
| L5 resource-based policy | the policy on the table ARN, on the stream ARN, and the index form when the call targets an index | `dynamodb:GetResourcePolicy`, `dynamodb:DescribeTable` (for the full ARN and the stream ARN) |
| L6 session or trust | the trust policy (`AssumeRolePolicyDocument` from `GetRole`); a session policy is passed at `AssumeRole` time, so no call reads it and only the user can supply it; the caller's identity policy statements on `sts:AssumeRole` (read here because this is the caller's layer for that action, section (a)) | `iam:GetRole`, then the L1 reads on the caller |
| L7 VPC endpoint policy | the `PolicyDocument` of the gateway or interface endpoint for the service of the denied action: `com.amazonaws.<region>.dynamodb` for every `dynamodb:` action except the stream actions (the DynamoDB PrivateLink page: "You can use the AWS CLI or AWS SDKs to access DynamoDB tables and control API operations through DynamoDB interface endpoints", and its console section routes `dynamodb.<region>.amazonaws.com` to `com.amazonaws.<region>.dynamodb`), `com.amazonaws.<region>.dynamodb-streams` for stream actions (`streams.dynamodb.<region>.amazonaws.com`, same section); no endpoint for the calls that section (a), clause 2, names as having no VPC endpoint on the path (sections (h) and (i)); `com.amazonaws.<region>.dax` for a DAX management API (the DAX PrivateLink page: "DAX interface endpoints only support access to the DAX management APIs within the same AWS Region"); the message does not name the endpoint, so for any other action ask the user which endpoint the request went through | `ec2:DescribeVpcEndpoints` |
| L8 KMS | `SSEDescription` and `TableStatus` from `DescribeTable`, then the key state, key policy and grants; during an export or import, also the key section (h) names; the caller's identity policy statements on `kms:` actions (read here because this is the caller's layer for those actions, section (a)) | `dynamodb:DescribeTable`, `dynamodb:DescribeExport`, `dynamodb:DescribeImport`, `kms:DescribeKey`, `kms:GetKeyPolicy`, `kms:ListGrants`, then the L1 reads on the caller |
| L9 export or import | point-in-time recovery state, the export or import record, the bucket policy and its Block Public Access settings, and the caller's identity policy statements on the `s3:` actions and, for an import, on the CloudWatch Logs actions (read here because this is the caller's layer for those actions, section (a)) | `dynamodb:DescribeContinuousBackups`, `dynamodb:ListExports`, `dynamodb:DescribeExport`, `dynamodb:ListImports`, `dynamodb:DescribeImport`, `s3:GetBucketPolicy`, `s3:GetBucketPublicAccessBlock`, then the L1 reads on the caller |
| L10 streams, Kinesis, DAX, Lambda | `LatestStreamArn` from `DescribeTable`, the Kinesis streaming destination, the event source mapping, and the statements on stream and `dax:` actions in the function's execution role or the DAX client's identity policy (read here because this is the caller's layer for those actions, section (a); the stream's resource-based policy is L5) | `dynamodb:DescribeTable`, `dynamodb:DescribeKinesisStreamingDestination`, `lambda:ListEventSourceMappings`, `lambda:GetFunctionConfiguration`, then the L1 reads on the role or the DAX client |

Corroboration for every layer: `cloudtrail:LookupEvents`, `cloudtrail:DescribeTrails`,
`cloudtrail:GetTrail`, `cloudtrail:GetEventSelectors` (section (k)). External access found by IAM
Access Analyzer: `access-analyzer:ListFindings`. Finding the table when only a name is given:
`dynamodb:ListTables`.

## (d) Evaluation rules: deny wins, boundaries intersect, the cross-account rule

- An explicit `Deny` in any applicable policy wins over every allow.
- SCPs and RCPs set the maximum for member accounts. They do not grant. SCPs limit the principals of
  an account and RCPs limit its resources: the IAM page on how AWS evaluates requests to allow or deny access says "SCPs apply to principals of
  the account where the SCPs are attached." and "RCPs apply to resources of the account where the
  RCPs are attached." So L4 judges the SCPs that apply to the caller's account and the RCPs that apply
  to the account that owns the denied action's resource; on a cross-account call the resource owner's
  SCPs and the caller's RCPs take no part. SCPs do not apply to principals in an organization's
  management account ("SCPs don't affect users or roles in the management account.", AWS
  Organizations SCP page); RCPs do not apply to resources in an organization's management account
  ("RCPs don't affect resources in the management account.", AWS Organizations RCP page). No
  identity-based or resource-based policy change in the member account can override an SCP or RCP
  deny; an organization administrator changes the SCP or RCP.
- A permissions boundary sets the maximum permissions that the identity-based policies can grant to the
  role or user: the effective permissions are the intersection of both. An identity policy allow outside
  the boundary has no effect, so adding identity policy allows cannot exceed the boundary. Whether the
  boundary also limits an allow in a resource-based policy depends on the principal that allow names
  (next bullets).
- A session policy limits the permissions that the role's identity-based policies grant to the session:
  the session gets only what both allow. Session policies apply to session principals (an IAM role
  session or an AWS STS federated user session); a call made with an IAM user's own credentials, or
  the account root user's, is not a session principal. The IAM policies page says "Session policies"
  are passed "when you use the AWS CLI or AWS API to assume a role or a federated user".
- Same account: an allow for the principal in either the identity-based policy or the table, index or
  stream resource-based policy is enough, and an explicit `Deny` in any applicable policy still wins.
  Whether an implicit deny (no matching allow) in the identity-based policy, the permissions boundary or
  the session policy limits a resource-based policy allow depends on the principal the allow names (SCPs
  and RCPs are evaluated whatever it names):
  - an IAM role ARN (`arn:aws:iam::<account>:role/<name>`), in the `Principal` element or the
    `aws:PrincipalArn` condition key: limited by an implicit deny in a permissions boundary or session
    policy, so an attached boundary and a session policy passed for the session must allow the call too;
    the identity-based policy need not allow it (an allow in either is enough). The principal that makes
    the request is the role session. Permissions boundaries and session policies do not limit
    permissions granted through the `aws:PrincipalArn` condition key with a wildcard (`*`) in the
    `Principal` element, unless the identity-based policies contain an explicit deny;
  - an IAM role session ARN (`arn:aws:sts::<account>:assumed-role/<role>/<session>`): granted directly to
    the session, and not limited by an implicit deny in an identity-based policy, a permissions boundary
    or a session policy;
  - an IAM user ARN (`arn:aws:iam::<account>:user/<name>`): not limited by an implicit deny in an
    identity-based policy or a permissions boundary; when that user's federated user session
    (`GetFederationToken`) makes the request, the allow is limited by an implicit deny in a permissions
    boundary or session policy;
  - an AWS account (the account ID, or `arn:aws:iam::<account>:root`), in the `Principal` element: the
    allow satisfies the resource side and delegates to the account, so the identity-based policy of the
    caller must allow the action too (at the caller's layer for that action, section (a); not for the
    account root user's own calls, root user bullet below), and an
    attached boundary and a session policy limit that identity-based allow as the bullets
    above say. The IAM `Principal` element page says an account principal "delegates authority to the
    account" and "The account ARN and the shortened account ID behave the same way. Both delegate
    permissions to the account. Using the account ARN in the `Principal` element does not limit
    permissions to only the root user of the account." The AWS STS `AssumeRole` page gives the same
    rule for a role trust policy that trusts the account: "Attach a policy to the user that allows the
    user to call `AssumeRole` (as long as the role's trust policy trusts the account)".
  DynamoDB states the same-account rule ("a resource-based policy is sufficient") and points to the IAM
  evaluation logic for how the policies combine. Attaching a resource-based policy does not replace the
  role's IAM permissions; a same-account role is locked out only by a matching `Deny` (for example a
  `Deny` with `NotPrincipal`, or a `Deny` on `"*"` with a condition the role does not meet).
- Same account, for each action of the call that no resource-based policy on that action's resource
  allows for the principal (none allows it, or the only allow names the principal's AWS account): the
  caller's identity-based policy must allow that action, at the caller's layer for that action (section
  (a); not for the account root user's own calls, root user bullet below);
  for a `kms:` action a grant for the caller is an allow too and satisfies this (key policy
  bullet below). That resource-based policy is the table, index or stream policy for a `dynamodb:` action, the
  role trust policy for `sts:AssumeRole`, the key policy for a `kms:` action and the bucket policy for
  an `s3:` action; a `dax:` action has none (section (b)), and for the CloudWatch Logs actions of an
  import no read in section (c) returns one (section (b)), so the agent treats it as allowing none. The
  IAM access denied page says that within one account "either your identity-based policies or the
  resource-based policies can grant you permission", and the IAM page on how AWS evaluates requests to allow or deny access says that with "no statements in identity-based policies
  that allow the requested action, then the request is implicitly denied".
- **The root user bullet.** A call made with the account root user's own credentials needs no allow in
  an identity-based policy. The IAM page on how AWS evaluates requests to allow or deny access says "By default, all requests are implicitly
  denied with the exception of the AWS account root user, which has full access.", and the IAM policies
  page says "You cannot attach identity-based policies to the root user, and you cannot set the
  permissions boundary for the root user." So no line of this section that requires the caller's
  identity-based allow applies to it, and L1 and L2 take their tokens for it from section (a). The
  same IAM policies page says "If that account is a member of an organization in AWS Organizations, the
  root user is affected by SCPs and RCPs for the account.", so L4 judges it as any principal; key
  policies, role trust policies, resource-based policies and every `Deny` apply to it as this section
  says for any principal.
- These policy types must allow the call themselves, whatever the identity-based policies or the table,
  index or stream resource-based policies allow:
  - A role trust policy (L6) must allow the principal that calls `sts:AssumeRole`. The IAM page on
    how AWS evaluates requests to allow or deny access lists it under resource-based policies: "IAM role trust policies and KMS key policies are
    exceptions to this logic, because they must explicitly allow access for principals." The trust
    policy names the caller, or an AWS account; an account in the `Principal` element "delegates
    authority to the account. When you allow access to a different account, an administrator in that
    account must then grant access to an identity (IAM user or role) in that account" (IAM `Principal`
    element page). The caller's own `sts:AssumeRole` allow, at the caller's layer for that action
    (section (a)), is needed as the AWS STS `AssumeRole` reference states. Across accounts: "A user who
    wants to access a role in a different account must also have permissions that are delegated from the
    account administrator. The administrator must attach a policy that allows the user to call
    `AssumeRole` for the ARN of the role in the other account." In the same account, either "Attach a
    policy to the user that allows the user to call `AssumeRole` (as long as the role's trust policy
    trusts the account)" or "Add the user as a principal directly in the role's trust policy", because
    "When a resource-based policy grants access to a principal in the same account, no additional
    identity-based policy is required."
  - The key policy of a KMS key the call uses (L8), or a grant on that key for the caller (end of this
    bullet), other than an AWS owned key (section (g)). This
    requirement does not cover the DynamoDB API requests that a DAX client sends to the DAX cluster, and
    no key policy statement or grant that names the DAX client applies to them: the cluster's service
    role makes those requests, and the DAX access control page says that through DAX "the only access
    controls that are in effect are the permissions in the DAX cluster's IAM policy" (section (i)). The
    key's state still affects those requests (row 16, section (i)). The KMS
    key policies page says "A key policy is a resource policy for an AWS KMS key" and "Unless the key
    policy explicitly allows it, you cannot use IAM policies to allow access to a KMS key." For a key in
    the caller's account, a key policy allows the principal directly, or through the statement that
    allows access to the AWS account and enables IAM policies; in that case an IAM policy of the caller,
    at the caller's layer for that action (section (a)), must allow the `kms:` action too. For a key in
    another account (section (a)), the key policy allows the caller by naming the caller or the caller's
    AWS account, and an IAM policy of the caller, at the caller's layer for that action (section (a)),
    must allow the `kms:` action too, whichever way the key policy allows the caller. The AWS KMS page
    on allowing users in other accounts to use a KMS key says "Cross-account access requires permission
    in the key policy of the KMS key and in an IAM policy in the external user's account.", "The key
    policy for the KMS key must give the external account (or users and roles in the external account)
    permission to use the KMS key." and "In both cases, principals in the external account also need IAM
    policies that allow them to use the KMS key." A grant for the caller, read with
    `kms:ListGrants`, is an allow for the `kms:` actions it gives, whatever the key policy names, and an
    explicit `Deny` still wins: the KMS grants page says "When authorizing access to a KMS key, grants
    are considered along with key policies and IAM policies." and "The grantee principal can use the
    permissions that the grant gives them without specifying the grant, just as they would if the
    permissions came from a key policy or IAM policy.", and the key policies page says "No AWS
    principal, including the account root user or key creator, has any permissions to a KMS key unless
    they are explicitly allowed, and never denied, in a key policy, IAM policy, or grant." For a key in
    another account, a grant is the alternative to that IAM allow too: the AWS KMS page on allowing
    users in other accounts to use a KMS key says "users and roles in the external account cannot use
    the KMS key until you attach IAM policies that delegate those permissions, or use grants to manage
    access to the KMS key." So L8 allows
    a `kms:` action when the key policy allows it as above, together with the caller's IAM allow
    at the caller's layer for that action (section (a)) wherever this bullet requires one (the account statement, and every key in another account), or a
    grant gives it.
  - The policy of a VPC endpoint on the request's path (L7) must allow the principal and the action.
    This requirement does not cover the calls that section (a), clause 2, names as having no VPC
    endpoint on the path (sections (h) and (i)). The AWS PrivateLink page says "An endpoint policy is
    a resource-based policy that you attach to a
    VPC endpoint to control which AWS principals can use the endpoint to access an AWS service" and "An
    endpoint policy does not override or replace identity-based policies or resource-based policies";
    the IAM access denied page fixes row 14 by adding the missing `Allow` statement to the endpoint
    policy. The default endpoint policy "grants full access to the endpoint". For a gateway endpoint,
    such as the DynamoDB gateway endpoint, the same page says "With gateway endpoints, the `Principal`
    element must be set to `*`. To specify a principal, use the `aws:PrincipalArn` condition key." and
    "If you specify the principal in the following format, access is granted to the AWS account root
    user only, not all users and roles for the account.", followed by the format
    `"AWS": "account_id"`. So a gateway endpoint
    statement allows the caller when its `Principal` is `*` and no condition excludes the caller, or
    when its `aws:PrincipalArn` condition names the caller; a statement whose principal is the account
    ID allows only the account root user, and a statement that names the caller's role in `Principal`
    is not a valid gateway endpoint statement.
  - The bucket policy of an export's or import's Amazon S3 bucket in another account (L9) must allow the
    caller and the `s3:` actions of section (h), and the caller's `s3:` statement must allow them too,
    at the caller's layer for those actions (section (a); cross-account bullet below). The export page
    says "If you need to write to an Amazon S3 bucket that is in another account or you don't have
    permissions to write to, the Amazon S3 bucket owner must add a bucket policy to allow you to export
    from DynamoDB to that bucket.", and the import page gives "an example Amazon S3 bucket policy in the
    source account" for `s3:GetObject` and `s3:ListBucket`. A bucket policy allow whose `Principal` is
    the caller's AWS account delegates to that account, so the caller's `s3:` statement must allow the
    actions, at the caller's layer for those actions (section (a); IAM `Principal` element page, quoted
    in the cross-account bullet below).
  - For a principal in a member account, the SCPs at every level from the root to the account (L4)
    must allow the action. The AWS Organizations SCP evaluation page says "For a permission to be
    allowed for a specific account, there must be an explicit `Allow` statement at every level from the
    root through each OU in the direct path to the account (including the target account itself)."
    RCPs need no allow from the organization: "The `RCPFullAWSAccess` policy is an AWS managed policy.
    It is automatically attached to the organization root, every OU, and every account in your
    organization, when you enable resource control policies (RCPs). You cannot detach this policy." and
    it "allows all principals and actions access to pass through RCP evaluation", so an RCP denies only
    through a matching `Deny` (row 7).
- **The cross-account rule.** Cross account: both sides must allow, except on the operations without
  cross-account support named below. The resource-based policy on the table, index or stream in
  account B (L5) must name the principal from account A, and the identity-based policy of that principal
  in account A must allow the action, at the caller's layer for that action (section (a); not for the
  account root user's own calls, root user bullet above), on the full
  ARN of that resource: the table's full ARN, the index ARN for a Query or Scan on an index (in the form
  the L1 fix in section (e) shows), and the stream ARN for `dynamodb:DescribeStream`,
  `dynamodb:GetRecords` and `dynamodb:GetShardIterator` (`dynamodb:ListStreams` has no resource type,
  takes `"*"` and lists the streams of the caller's own account, section (i)). The L5 requirement does
  not cover the operations that the DynamoDB page on operations that support resource-based policies
  gives "No" under "Cross-account support": the operations that section (a), clause 2, lists for a
  denied action whose resource is in another account (some of them the page gives "No" in both
  columns, the others "Yes" under "Resource-based policy support"). No resource-based policy can grant one of them across
  accounts, so for a cross-account denial of one of them the answer says so and gives no
  resource-based policy fix; a context phrase still names its layer (section (a), clause 1). In the
  caller's account the same-account rule above still applies to those with "Yes". The IAM cross-account
  evaluation page says "The resource-based policy in the trusting account must specify the principal of
  the trusted account that will have access to the resource. You can specify the entire account or its
  IAM users, AWS STS federated user principals, IAM roles, or assumed-role sessions." An
  allow whose `Principal` is account A (the account ID, or `arn:aws:iam::<account>:root`) satisfies L5
  for the principals of account A, and the caller's identity-based policy must still allow the action
  (at the caller's layer for that action, section (a); not for the account root user's own calls, root
  user bullet above): the IAM `Principal` element page says "This
  delegates authority to the account. When you allow access to a different account, an administrator in
  that account must then grant access to an identity (IAM user or role) in that account." The DynamoDB
  resource-based policies page says "the policy attached to a table will contain permissions for access
  to the table and its indexes". For a stream, the AWS Lambda page on processing DynamoDB records says
  "To create an event source mapping for your Lambda Event Function using a DynamoDB stream in a
  different AWS account, you must configure the stream using a resource-based policy to give your Lambda
  Event Function permission to read records.", and the DynamoDB cross-account access page says "Create a
  policy that specifies the Lambda execution role in account A as the principal, and grant the required
  DynamoDB Streams actions." The stream actions a stream's resource-based policy covers are the three
  that the DynamoDB cross-account access page ("Make sure to include the actions
  `dynamodb:DescribeStream`, `dynamodb:GetRecords`, and `dynamodb:GetShardIterator`.") and the DynamoDB
  page on attaching a resource-based policy to a stream name; `dynamodb:ListStreams` is not among them
  (section (a), clause 2).
  The caller must address the table by its full ARN; a bare table name is resolved in the caller's own
  account, so the request is performed against the caller's own account and usually fails with
  `ResourceNotFoundException`. The SCPs that apply to account A and the RCPs that apply to account B take
  part, whether the two accounts are in one organization or in two (SCP and RCP bullet above). Both
  accounts log the call in CloudTrail; the table owner is billed.
- A layer whose token is `ALLOWED_BUT_UNVERIFIABLE` (section (a), clause 4) stays a caveat and is
  never reported as "allowed".
- A layer whose token is `WOULD_ALSO_DENY` (section (a), clause 3) is never a contradiction of the
  message: the message names one policy type only.

## (e) Fix catalog: exact statement shapes per layer

Every fix is a recommendation. The human applies it, then repeats the denied call or runs the IAM
policy simulator in the console as the verification; the agent never runs the simulator (section (o)).

**L1 identity policy:** Recommend: add the action on the exact ARN (never `dynamodb:*` on `*`):

```json
{
  "Sid": "AllowQueryOnOrdersAndIndex",
  "Effect": "Allow",
  "Action": "dynamodb:Query",
  "Resource": [
    "arn:aws:dynamodb:us-east-1:111122223333:table/orders",
    "arn:aws:dynamodb:us-east-1:111122223333:table/orders/index/customer-index"
  ]
}
```

A Query or Scan on a GSI or LSI is authorized on the index ARN
`arn:aws:dynamodb:<region>:<account>:table/<name>/index/<index>`; a statement on the table ARN alone
does not cover it. Use `table/<name>/index/*` only when every index of the table is intended.

**L2 explicit deny or condition:** quote the `Deny` statement or the `Condition` block, name the key and
the value that did not match, and give the edited statement. Recommend: remove or narrow the `Deny`;
correct the condition value; do not add a broader allow next to it. When the caller's identity-based policy has no
allow for the action either and section (d) requires one from it, this fix also adds that allow, on the
exact action and ARN in the shape of the L1 fix above: removing the `Deny` alone leaves the request
implicitly denied, because the IAM page on how AWS evaluates requests to allow or deny access says "If there are no identity-based policies
or no statements in identity-based policies that allow the requested action, then the request is
implicitly denied". The answer gives that allow here, in the fix at the caller's layer for the action
(section (a)).

**L3 permissions boundary:** Recommend: add the action and ARN to the boundary policy (an administrator action),
for example the same `Action` and `Resource` as the L1 statement inside the boundary document. Say that
widening the identity policy will not help while the boundary excludes the action, and that on a
same-account call an allow in the table, index or stream resource-based policy that names the role ARN
is limited by the boundary too (section (d)).

**L4 SCP or RCP:** name any policy ARN the message quotes and, when readable, the target (root,
organizational unit or account). Recommend: an organization administrator's edit of that policy:
remove or narrow the `Deny`, or add the missing allow to the SCP. The caller cannot attach anything that
overrides it.

**L5 table, index or stream resource-based policy, cross-account grant**, for an operation the
cross-account rule in section (d) covers (plus the statement in the
caller's identity-based policy at the caller's layer for the action, section (a); for a stream
consumer it is on the stream ARN for `dynamodb:DescribeStream`, `dynamodb:GetRecords` and
`dynamodb:GetShardIterator`, section (i)):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowReportingReaderGetItem",
      "Effect": "Allow",
      "Principal": { "AWS": "arn:aws:iam::444455556666:role/reporting-reader" },
      "Action": "dynamodb:GetItem",
      "Resource": "arn:aws:dynamodb:us-east-1:111122223333:table/orders"
    }
  ]
}
```

For a stream, the statement goes in the stream's own policy with the stream ARN in `Resource`: the
DynamoDB page on attaching a resource-based policy to a stream passes
`arn:aws:dynamodb:<region>:<account>:table/<name>/stream/<label>` as both `--resource-arn` and
`Resource`, with `dynamodb:GetRecords`, `dynamodb:GetShardIterator` and `dynamodb:DescribeStream`. For a
cross-account Lambda event source mapping the principal is the function's execution role; the DynamoDB
cross-account access page says "Make sure to include the actions `dynamodb:DescribeStream`,
`dynamodb:GetRecords`, and `dynamodb:GetShardIterator`."

Recommend: merge the statement into the existing policy and apply the merged document: the `Policy` parameter of
`PutResourcePolicy` is "An AWS resource-based policy document in JSON format" (PutResourcePolicy API
reference). For an
explicit deny in the resource-based policy, quote the `Deny` and recommend narrowing it so it no longer
matches the principal.

**L6 session policy or trust policy:** Recommend: a session policy is fixed by whoever calls `sts:AssumeRole` (add
the action to the `Policy` or `PolicyArns` they pass). On a same-account call, an allow in the table,
index or stream resource-based policy that names the role ARN is limited by the session policy too
(section (d)). The caller's `sts:AssumeRole` statement is fixed in the caller's identity-based policy,
at the caller's layer for that action (section (a)): allow `sts:AssumeRole` on the role ARN. That
statement is needed on a cross-account call, and on a same-account call whose trust policy trusts the
account rather than naming the caller; a same-account trust policy that names the caller needs no
caller statement (section (d)). A trust policy fix adds the calling principal:

```json
{
  "Effect": "Allow",
  "Principal": { "AWS": "arn:aws:iam::444455556666:role/caller-role" },
  "Action": "sts:AssumeRole"
}
```

**L7 VPC endpoint policy:** Recommend: add a statement allowing the principal and the denied action on the resource
of that action: the table ARN (and the index ARN for an index, section (e), L1), on the
`com.amazonaws.<region>.dynamodb-streams` endpoint the stream ARN for `dynamodb:DescribeStream`,
`dynamodb:GetRecords` and `dynamodb:GetShardIterator` and `"*"` for `dynamodb:ListStreams` (section
(i)), and otherwise the resource the message names, for example the role ARN for `sts:AssumeRole`
(section (e), L6). For a DAX management API the endpoint is `com.amazonaws.<region>.dax`, and the DAX
PrivateLink page says it gives access to "DAX management APIs such as `CreateCluster`, `DescribeClusters`, and `DeleteCluster`" and
that "DAX interface endpoints only support access to the DAX management APIs within the same AWS
Region." The resource is the one the Service Authorization Reference for DAX gives the action: the
`application` resource type, `arn:${Partition}:dax:${Region}:${Account}:cache/${ClusterName}`, which
`dax:CreateCluster` requires ("Grants permission to create a DAX cluster", resource type
`application*`) and `dax:DescribeClusters` lists without the required mark ("Grants permission to
return information about all provisioned DAX clusters", resource type `application`). The DynamoDB API
requests that a DAX client sends to the DAX cluster have no L7 fix (section (b)). The DynamoDB Streams
PrivateLink page's endpoint policy
example "Access-to-specific-stream-only" sets `"Principal": "*"` and puts the stream ARN
`arn:aws:dynamodb:<region>:<account>:table/<table-name>/stream/<label>` in `Resource`, and the page says
"Gateway endpoints aren't supported in DynamoDB Streams." On a gateway endpoint the `Principal` element
must be `*` and the principal is named with the `aws:PrincipalArn` condition key (section (d)), as the
DynamoDB gateway endpoint page's example "Allow access from a specific IAM role" does:

```json
{
  "Effect": "Allow",
  "Principal": "*",
  "Action": ["dynamodb:PutItem", "dynamodb:GetItem"],
  "Resource": "arn:aws:dynamodb:us-east-1:111122223333:table/orders",
  "Condition": {
    "ArnEquals": { "aws:PrincipalArn": "arn:aws:iam::111122223333:role/order-api" }
  }
}
```

Use the same form on an interface endpoint: the DynamoDB interface endpoint page's example policy and
the DynamoDB Streams example also set `"Principal": "*"`, and `aws:PrincipalArn` "is included in the
request context for all signed requests" (IAM global condition keys page). The PrivateLink page states
its `Principal` rule for gateway endpoints only, and no AWS page this skill cites shows a DynamoDB
interface endpoint policy that names a role in `Principal`, so do not recommend that form. On a gateway
endpoint, never put the account ID alone in `Principal`: it allows the account root user only (section
(d)).

**L8 KMS:** Recommend: enable the key or cancel its scheduled deletion; restore the key policy statement that lets
the principal use the key through DynamoDB (section (g)), or the grant DynamoDB created; for
cross-account access move the table off an AWS managed key to a customer managed key. Act before the
seven-day archival clock (section (g)). The caller's `kms:` statement is fixed in the caller's
identity-based policy, at the caller's layer for that action (section (a)): allow the denied `kms:`
action on the key ARN (`kms:Decrypt` for an import of SSE-KMS objects; `kms:GenerateDataKey`, and
`kms:Decrypt` for a multipart upload, for an SSE-KMS export, section (h)). For a key in the caller's
account, that statement has effect only when the key policy allows access to the account and enables
IAM policies; otherwise the key policy itself must name the principal, or a grant must give the caller
the action (section (d)). For a key in another account (section (a)), both are needed, unless a grant gives the action (below): a key policy
statement that names the caller or the caller's AWS account, and the caller's `kms:` statement above
(section (d), key policy bullet). A grant for
the caller that `kms:ListGrants` shows giving the denied action is an allow at L8 by itself, in either
account, so no statement is added for it.
When row 16 applies to the DynamoDB API requests that a DAX client sends to the DAX
cluster, the fix is the key state, the key policy statement or the grant above, not a `kms:` statement
of the DAX client (section (i)).

**L9 export:** Recommend: caller identity policy statements. Each statement below is the fix at the caller's layer for its
action (section (a)), needed when that layer lacks it. When section (b) names another layer for the
context phrase, the fix is that layer's fix in this section:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "dynamodb:ExportTableToPointInTime",
      "Resource": "arn:aws:dynamodb:us-east-1:111122223333:table/orders"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:AbortMultipartUpload", "s3:PutObject", "s3:PutObjectAcl"],
      "Resource": "arn:aws:s3:::amzn-s3-demo-bucket/*"
    }
  ]
}
```

plus, for a bucket in another account, the bucket owner's bucket policy granting the same three S3
actions to the caller; enable point-in-time recovery; request the export from the table's own account.
For an explicit deny in the bucket policy (a bucket in either account), quote the `Deny` and
recommend narrowing it so it no longer matches the principal, in the bucket owner's bucket policy.

**L9 import:** Recommend: caller identity policy: the `s3:GetObject` and `s3:ListBucket` statement on the source
bucket, the CloudWatch Logs statement, the `dynamodb:ImportTable` and `dynamodb:DescribeImport`
statement, and a `kms:Decrypt` statement for SSE-KMS source objects. Each is the fix at the caller's
layer for its action (section (a)), needed when that layer lacks it. The CloudWatch Logs statement
carries the import page's actions. The import page's example writes its resource as
`log-group/aws-dynamodb/*`; the fix uses the form that the log-group ARN format in the Service
Authorization Reference (`arn:${Partition}:logs:${Region}:${Account}:log-group:${LogGroupName}`) and the
`CloudWatchLogGroupArn` that `DescribeImport` returns (`log-group:/aws-dynamodb/imports:*`) show:

```json
{
  "Effect": "Allow",
  "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:DescribeLogStreams",
             "logs:PutLogEvents", "logs:PutRetentionPolicy"],
  "Resource": "arn:aws:logs:us-east-1:111122223333:log-group:/aws-dynamodb/*"
}
```

plus a `logs:DescribeLogGroups` statement on `"*"`, also at the caller's layer for that action (section
(a)), and, for a bucket in another account, the bucket owner's bucket policy granting `s3:GetObject` and
`s3:ListBucket` to the caller. For an explicit deny in the bucket policy (a bucket in either
account), quote the `Deny` and recommend narrowing it so it no longer matches the principal, in the bucket owner's
bucket policy.

**L10 streams and DAX:** Recommend: consumer role statement, in the role's identity policy: the fix at the caller's
layer for stream and `dax:` actions (section (a)). When section (b) names another layer for the
context phrase (for example L5, the stream's resource-based policy, for rows 8 and 9 on a stream
action), the fix is that layer's fix in this section:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["dynamodb:DescribeStream", "dynamodb:GetRecords", "dynamodb:GetShardIterator"],
      "Resource": "arn:aws:dynamodb:us-east-1:111122223333:table/orders/stream/*"
    },
    {
      "Effect": "Allow",
      "Action": "dynamodb:ListStreams",
      "Resource": "*"
    }
  ]
}
```

`dynamodb:ListStreams` has no resource type, so it takes `"*"`. A DAX client needs `dax:` actions (for
example `dax:GetItem`, `dax:Query`) on the DAX cluster ARN, at the caller's layer for those actions
(section (a)).

## (f) Fine-grained condition keys

| Key | Restricts | Typical mismatch |
|---|---|---|
| `dynamodb:LeadingKeys` | the partition key values the principal may touch | a Query on partition key `user-2` when the condition allows only `user-1` (often `${aws:PrincipalTag/...}` or a web identity variable) |
| `dynamodb:Attributes` | the attribute names a request may read or write | a projection or update naming an attribute outside the list |
| `dynamodb:Select` | the `Select` parameter of Query and Scan | `ALL_ATTRIBUTES` when the condition requires `SPECIFIC_ATTRIBUTES` |
| `dynamodb:ReturnValues` | the `ReturnValues` parameter of writes | `ALL_OLD` when the condition allows only `NONE` |
| `dynamodb:ReturnConsumedCapacity` | the `ReturnConsumedCapacity` parameter | `TOTAL` or `INDEXES` when only `NONE` is allowed |
| `dynamodb:EnclosingOperation` | the enclosing operation for item actions inside a transaction | `GetItem` succeeds while `TransactGetItems` on the same item is denied |
| `dynamodb:FullTableScan` | whether a PartiQL SELECT performs a full table scan | a Scan denied while a Query on the same table succeeds |

An identity-based policy allow whose condition does not match produces the implicit phrase `because no
identity-based policy allows`, not an explicit deny; section (a), clause 1, gives the layer at which a
non-matching condition in any policy's allow is a missing allow. Show the condition block and the mismatching
value as the evidence. Condition key names are not case sensitive.

## (g) KMS and encrypted tables

- `SSEDescription` absent: the table uses an AWS owned key; L8 takes its token from section (a).
  `SSEType` `KMS` with `KMSMasterKeyArn`: an AWS managed key (`alias/aws/dynamodb`) or a customer
  managed key; in a live check, read `kms:DescribeKey` for `KeyManager`, `KeyState` and `DeletionDate`.
- When the key is disabled, scheduled for deletion, or its key policy or grants no longer allow
  DynamoDB to use it, table operations fail and `TableStatus` becomes
  `INACCESSIBLE_ENCRYPTION_CREDENTIALS`. `SSEDescription.InaccessibleEncryptionDateTime` records when
  the key became inaccessible. If the key stays inaccessible for more than seven days from that date,
  DynamoDB starts archiving the table: `TableStatus` moves to `ARCHIVING`, then `ARCHIVED`, and an
  on-demand backup is created at archival time, named in `ArchivalSummary.ArchivalBackupArn` (restoring
  it to the same table name requires deleting the original table). Restoring key access inside the seven
  days clears `InaccessibleEncryptionDateTime`. A global table replica can show
  `REPLICATION_NOT_AUTHORIZED`.
- The key policy statement that lets a principal use the key through DynamoDB allows
  `kms:Encrypt`, `kms:Decrypt`, `kms:ReEncrypt*`, `kms:GenerateDataKey*`, `kms:DescribeKey` and
  `kms:CreateGrant` for the principal. For a customer managed key, use the condition `kms:ViaService`
  equal to `dynamodb.*.amazonaws.com` (with an asterisk in the Region position, so the permission
  supports global table replicas) and `kms:CallerAccount` equal to the principal's AWS account. The AWS managed key
  policy uses the Region-specific form `dynamodb.<region>.amazonaws.com`. `kms:ListGrants` shows the
  grant DynamoDB created for the table. For a key in another account than the principal's (section
  (a)), such as the key of a table in another account, an IAM policy of the principal, at the caller's
  layer for those actions (section (a)), must allow those actions too, unless a grant gives them
  (section (d), key policy bullet).
- Cross-account access through a resource-based policy is not supported for tables encrypted with an
  AWS managed key, because the AWS managed key policy cannot grant another account.

## (h) Export to and import from Amazon S3

Export (`ExportTableToPointInTime`):

- The caller needs `dynamodb:ExportTableToPointInTime` on the table (its statement on that action is
  judged at the caller's layer for that action, section (a)) and `s3:AbortMultipartUpload`,
  `s3:PutObject` and `s3:PutObjectAcl` on the bucket objects (`arn:aws:s3:::<bucket>/*`).
- A bucket in another account needs a bucket policy granting those actions to the caller; when Step 8
  of `SKILL.md` gives a fix for the bucket policy (L9), give it for the bucket owner. In a live check,
  read the bucket policy with `s3:GetBucketPolicy` when the agent can reach that account (the bucket
  owner can also send it for the user to supply; the
  read definition in section (a)).
  The bucket policy is part of L9, and the caller's identity policy statement on those `s3:`
  actions is judged at the caller's layer for those actions; each takes its token from section (a).
  When the section (b) S3 signal applies, that signal line gives the layer it names for the context
  phrase, with that layer's fix in section (e); section (b) and section (a), clause 1, give the
  conditions under which it names one with no context phrase, and the precedence. The answer says
  whether the bucket policy was read.
- Point-in-time recovery must be enabled on the table (`dynamodb:DescribeContinuousBackups`,
  `PointInTimeRecoveryStatus` `ENABLED`).
- The export must be requested by a principal in the table's own account; the bucket may be in another
  account. To export a table owned by another account, assume an IAM role in the table's account and
  make the request with that role's credentials. A cross-account request fails with
  `ValidationException` "This action is only supported by accounts that match the resource owner's
  account". If PITR is not enabled, the error is `PointInTimeRecoveryUnavailableException`. For a
  cross-account export (bucket in another account), pass `--s3-bucket-owner` with the bucket owner
  account ID. Requester-pays S3 buckets are not supported. Revoking the S3 permissions mid-export
  results in partial files.
- An export written with SSE-KMS (`S3SseAlgorithm` `KMS`, with the key ID in `S3SseKmsKeyId`, which
  `DescribeExport` also returns) uses that key, and the key must be in the same Region as the
  destination bucket. For a customer managed key on the table or on the bucket the export page says
  "that KMS key's policies must give DynamoDB permission to use it. This permission is given through the
  IAM User/Role that triggers the export job." How the key policy, an IAM policy of that identity (at the
  caller's layer for those actions, section (a)) or a grant gives it the actions, for a key in its account and for a key in another account (such as the
  bucket owner's key on an export to a bucket in another account), is in the key policy bullet of
  section (d). In Amazon S3, a `PutObject` that encrypts with a KMS key needs
  `kms:GenerateDataKey` on the key, and a multipart upload needs `kms:GenerateDataKey` and
  `kms:Decrypt`. L8 reads that key (section (c)), and the caller's statements on those `kms:` actions
  are read at the caller's layer for them (section (a)); the agent's own calls can read a key in
  another account only when it can reach that account, and the key owner can also send the key policy
  for the user to supply (the read definition in section (a)).

Import (`ImportTable`): the caller needs `dynamodb:ImportTable` and `dynamodb:DescribeImport` (its
statements on them are judged at the caller's layer for those actions, section (a); a `DescribeImport`
call is a call of its own and not an import, section (a), clause 2), `s3:GetObject` and
`s3:ListBucket` on the source bucket, and the CloudWatch Logs actions for the import's log group,
`/aws-dynamodb/imports` (import validation page; `DescribeImport` returns it in
`CloudWatchLogGroupArn`); a bucket owned by another account needs a bucket policy for those S3 actions
and the bucket owner account ID in the request. The caller's statements on those `s3:` and CloudWatch
Logs actions are judged at the caller's layer for those actions (section (a)). Source objects encrypted
with SSE-KMS need the caller to be able to decrypt with that key (`kms:Decrypt`: the caller's statement
is judged at the caller's layer for that action, section (a), and the key policy at L8; for a key in
another account, such as the source bucket owner's, both must allow unless a grant gives the action,
section (d), key policy bullet); no read in
section (c) returns that key, so ask the user for it. A new table encrypted with a key that DynamoDB
does not own needs the KMS permissions of section (g) on the key in
`TableCreationParameters.SSESpecification.KMSMasterKeyId`, which `DescribeImport` returns. L8 reads both
keys (section (c)) once their IDs are known.

No VPC endpoint of the caller is on the path of a call a service makes for the caller. Each of these
calls is one:

- The `s3:` calls of an export or import. DynamoDB makes them itself: the export page calls the files
  "the objects it creates in your S3 bucket during an export", and the import page says "The Import
  Table feature interacts with multiple different AWS Services such as Amazon S3 and CloudWatch."
- The CloudWatch Logs calls of an import, by the same import page sentence, with "The role or user that
  is initiating the import will need create and manage permissions for the log group and log streams
  associated with the import."
- The `kms:` calls for SSE-KMS objects of an export or import. Amazon S3 makes them: the IAM page on
  forward access sessions says "FAS is used by Amazon S3 to make calls to AWS Key Management Service to
  decrypt an object when SSE-KMS was used to encrypt it.", and for a write the Amazon S3 SSE-KMS page
  says "Amazon S3 requests a plaintext data key and a copy of the key encrypted under the specified KMS
  key."
- The `kms:` calls for a table encrypted with a KMS key, including the new table of an import. DynamoDB
  makes them: the DynamoDB encryption at rest usage notes page says "the policies on that KMS key must give DynamoDB
  permission to use it on your behalf" and, for the AWS managed key, "permission is granted only when
  DynamoDB makes the request on the user's behalf"; the forward access sessions page says "When
  CloudFormation and DynamoDB make downstream FAS requests on the behalf of the role, the values for
  these condition keys are populated."

For those requests the forward access sessions page says the condition key values for `aws:SourceVpce`,
`aws:SourceVpc` and `aws:VpcSourceIp` "from the initial request are not used in FAS requests". For
those `s3:`, CloudWatch Logs and `kms:` actions, L7 therefore takes its token from section (a), clause 2
(no VPC endpoint on the path), and section (b) says how to decide a phrase from rows 14 and 15 on them.

## (i) Streams, Lambda event source mappings, Kinesis destinations and DAX

- Stream actions are `dynamodb:DescribeStream`, `dynamodb:GetRecords`, `dynamodb:GetShardIterator` and
  `dynamodb:ListStreams`. The first three are authorized on the stream ARN
  (`arn:aws:dynamodb:<region>:<account>:table/<name>/stream/<label>`, from `LatestStreamArn` in
  `DescribeTable`); a statement on the table ARN does not cover the stream. `ListStreams` takes `"*"`:
  the Service Authorization Reference for DynamoDB lists no resource type for it ("Grants permission to
  return an array of stream ARNs associated with the current account and endpoint"). A
  statement on a stream action or a `dax:` action in the caller's identity policy is judged at the
  caller's layer for that action (section (a)); section (b) gives the layer a context phrase names for
  such an action.
- A Lambda event source mapping uses the function's execution role. In a live check, read the mapping
  with `lambda:ListEventSourceMappings`, the role with `lambda:GetFunctionConfiguration`, then the
  role's policies. A missing stream permission shows as a mapping that cannot access the stream.
- A stream can carry its own resource-based policy (layer L5); in a live check, read it with
  `dynamodb:GetResourcePolicy` on the stream ARN. A cross-account consumer needs it.
- Kinesis Data Streams for DynamoDB: `dynamodb:DescribeKinesisStreamingDestination` shows the
  destination status; a denial on the Kinesis side is a Kinesis IAM question on the destination stream.
- DAX authorizes requests with `dax:` actions on the DAX cluster ARN. A DynamoDB table allow (identity
  or resource-based) does not authorize a DAX client, and a DAX client denial is fixed in IAM with
  `dax:` actions, whose statements in the DAX client's identity-based policy are judged at the caller's
  layer for those actions (section (a)). The DAX client reaches the cluster through the cluster
  endpoint, not through a VPC endpoint: the DAX "How it works" page says "At runtime, the DAX client
  directs all of your application's DynamoDB API requests to the DAX cluster." and "Your application can
  access DAX by specifying the endpoint for the DAX cluster. The DAX client software works with the
  cluster endpoint to perform intelligent load balancing and routing.", and the DAX PrivateLink page
  says "DAX interface endpoints only support access to the DAX management APIs within the same AWS
  Region." So no VPC endpoint is on the path of those requests (section (a), clause 2), and section (b)
  says how to decide a phrase from rows 14 and 15 on them. The DAX cluster's own service role needs the
  `dynamodb:` actions on the table, at the caller's layer for those actions when a denial names that
  role as its principal (section (a); next bullet). The DAX access control page says "DAX does not enforce user-level
  separation on data in DynamoDB. Instead, users inherit the permissions of the DAX cluster's IAM
  policy when they access that cluster. Thus, when accessing DynamoDB tables through DAX, the only
  access controls that are in effect are the permissions in the DAX cluster's IAM policy. No other
  permissions are recognized." So the DAX client's own KMS permissions (its `kms:` statements, and key
  policy statements or grants that name it) take no part in the DynamoDB API requests it sends to the
  cluster; L8 takes its token for them from section (a). The key's state still affects those requests: the cluster's service role makes them as table
  operations, and the `TableDescription` reference says of `INACCESSIBLE_ENCRYPTION_CREDENTIALS` "Table
  operations may fail due to failure to use the AWS KMS key." When row 16 applies, section (a), clause
  2, says which clause gives L8 its token, and the fix is the key state, key policy statement or grant
  (section (e), L8).
- The DAX access control page says the service role's policy "would define the DynamoDB actions that
  DAXCluster01 could perform, on behalf of the users who interact with DAXCluster01." A denial whose
  principal is the DAX cluster's service role is a call with that role as the caller: its statements on
  the `dynamodb:` action are judged at the caller's layer for that action (section (a)), and each layer
  takes its token from section (a) as for any `dynamodb:` call.

## (j) Resource-based policy considerations

- A table, index or stream resource-based policy judges actions on the resource it is attached to. The
  DynamoDB resource-based policies page says "DynamoDB supports resource-based policies for tables,
  indexes, and streams." and "Resource-based policies let you define access permissions by specifying
  who has access to each resource, and the actions they are allowed to perform on each resource." So L5
  judges no `s3:`, CloudWatch Logs or `kms:` action (section (d) gives the bucket policy for an `s3:`
  action and the key policy for a `kms:` action), and section (a), clause 2, gives L5 `NOT_APPLICABLE`
  for those this skill names.
- A table, index or stream resource-based policy has a maximum size of 20 KB, whitespace counted.
- After a successful update, further updates to the same resource's policy are blocked for 15 seconds.
- A policy can be attached only to an existing stream, not while creating it.
- Not supported for global table version 2017.11.29 (legacy) replicas.
- Denying the DynamoDB service-linked role's replication action inside a resource-based policy causes
  adding or deleting a global table replica to fail.
- Block Public Access for DynamoDB rejects a resource-based policy that grants public access (for
  example `"Principal": "*"` without a restricting condition).
- IAM Access Analyzer reports external access granted by these policies
  (`access-analyzer:ListFindings`).
- Cross-account access is not supported for tables encrypted with AWS managed keys.
- Operations differ in resource-based policy and cross-account support. `CreateTable` cannot be
  authorized by a resource-based policy (the table does not exist yet); section (a), clause 2, lists
  every operation this skill names that the operation list gives "No" for resource-based policy
  support, and L5 takes its token for them from the token order in section (a); item operations such as
  `GetItem`, `Query`, `BatchGetItem` support cross-account access; `ExportTableToPointInTime` can be
  governed by the table's resource-based policy but cannot be called cross-account. Check the
  operation list in Reference Links before promising a cross-account grant.

## (k) CloudTrail corroboration

- Management events (for example `CreateTable`, `UpdateTable`, `DescribeTable`,
  `ExportTableToPointInTime`, `PutResourcePolicy`) are in Event history; `cloudtrail:LookupEvents` finds
  them, including `errorCode` `AccessDenied`.
- Data plane calls (`GetItem`, `PutItem`, `UpdateItem`, `DeleteItem`, `Query`, `Scan`, `BatchGetItem`,
  `BatchWriteItem`, `TransactGetItems`, `TransactWriteItems`, and stream `GetRecords`) are data events.
  They are logged only when a trail has data event logging for `AWS::DynamoDB::Table` or
  `AWS::DynamoDB::Stream`; `LookupEvents` does not return data events. Check with
  `cloudtrail:DescribeTrails`, `cloudtrail:GetTrail` and `cloudtrail:GetEventSelectors`.
- With data events off, the error text the user supplied (pasted or in a context file) is the
  evidence: say the event was not corroborated in CloudTrail, and that a propagation delay after a
  recent policy change cannot be ruled out without the event (IAM changes are eventually consistent).
- A VPC endpoint policy denial may not be logged in CloudTrail when the endpoint owner account differs
  from the calling account or the target account.
- TTL deletes are not logged as data events.

## (l) Escalation packet fields

Fill every field or mark it "not available":

- principal ARN (and the role ARN behind an assumed-role session), action, resource ARN (table, index
  or stream), Region, and both account IDs for a cross-account call;
- UTC time window with the timezone stated, and the exact error text the user supplied (pasted or in
  a context file; Read routes in `SKILL.md`), including any encoded message, unmodified;
- the CloudTrail event ID when found, and whether data event logging was enabled for the table or
  stream;
- the per-layer verdict table (L1 to L10, one token each) with the policy documents read for each
  layer (name, ARN, version) and the reads that were denied or not performed;
- what changed before onset (deployments, role or policy edits, new resource-based policy, key
  changes, organization policy changes), as reported by the user or found in management events;
- the verification already tried (the same call again, the console policy simulator run by a human).

## (m) Severity examples

- **Critical:** production writes or reads denied now and the fix is outside the caller's account (an
  SCP or RCP, a table owner's resource policy); a table in `INACCESSIBLE_ENCRYPTION_CREDENTIALS` with
  the seven-day archival clock running.
- **High:** a production path denied with a fix the team can apply (an identity policy statement, a
  stream permission for an event source mapping that stopped processing).
- **Medium:** a non-production or batch path denied (a failed export), or a denial with a working
  fallback.
- **Low:** a deny that is intended and documented (a `dynamodb:LeadingKeys` condition doing its job),
  or a configuration that will deny a planned call.
- **Info:** hand-offs (`NOT_APPLICABLE` layers, throttling, timeouts) and caveats such as an IAM user
  whose policies cannot be listed.

## (n) DynamoDB API to IAM action mapping

| API call | IAM action to allow in the fix | Resource |
|---|---|---|
| `GetItem`, `PutItem`, `UpdateItem`, `DeleteItem` | the same name | table ARN |
| `Query`, `Scan` | `dynamodb:Query`, `dynamodb:Scan` | table ARN, or index ARN for an index |
| `BatchGetItem` | `dynamodb:BatchGetItem` | each table ARN |
| `BatchWriteItem` | `dynamodb:BatchWriteItem` | each table ARN |
| `TransactGetItems` | `dynamodb:GetItem` per item | each table ARN |
| `TransactWriteItems` | `dynamodb:PutItem`, `dynamodb:UpdateItem`, `dynamodb:DeleteItem`, `dynamodb:ConditionCheckItem` per item | each table ARN |
| `ExecuteStatement`, `BatchExecuteStatement` (PartiQL) | `dynamodb:PartiQLSelect`, `dynamodb:PartiQLInsert`, `dynamodb:PartiQLUpdate`, `dynamodb:PartiQLDelete` | table or index ARN |
| `DescribeStream`, `GetRecords`, `GetShardIterator` | the same name | stream ARN |
| `ListStreams` | `dynamodb:ListStreams` | `"*"` |
| `ExportTableToPointInTime` | `dynamodb:ExportTableToPointInTime` plus the S3 actions in (h) | table ARN, bucket objects |
| `ImportTable` | `dynamodb:ImportTable` plus the S3 and logs actions in (h) | table ARN, bucket |
| `DescribeImport` | `dynamodb:DescribeImport` | import ARN `table/<name>/import/<import>` (the import page's example uses `table/my-table*`) |
| DAX `GetItem`, `Query` and the other DAX calls | `dax:<Operation>` | DAX cluster ARN |

## (o) Permission tier of the agent's reads

Every read in (c) is granted to the default agent role through the AWS managed policy
`AIDevOpsAgentAccessPolicy` (checked against version 18 of the policy), except these:

- **Not granted, optional:** `iam:ListUserPolicies`, `iam:ListAttachedUserPolicies`,
  `iam:ListGroupsForUser`, `iam:ListAttachedGroupPolicies`, `iam:ListGroupPolicies`. Without them the
  inline and attached policies and the group memberships of an IAM user cannot be listed; only a policy
  whose name the user gives can be read with `iam:GetUserPolicy` or `iam:GetGroupPolicy`. A deployment
  can add them from the optional statement of `automation/iam-policy.json`, so call them in a live
  check for an IAM user; when the role cannot run them, the listing is reported as refused, and the
  identity layers
  take their tokens from section (a).
- **Never called:** `iam:SimulatePrincipalPolicy`, `iam:SimulateCustomPolicy`,
  `iam:GetContextKeysForPrincipalPolicy` and `sts:DecodeAuthorizationMessage`. No
  `AIDevOpsAgentAccessPolicy` statement grants them, so they are not available to the default agent
  role, and the skill never calls them under any role: it uses the policy documents instead, from its
  own calls in a live check or as the user supplies them (the read definition in section (a)), and
  each layer takes its token from the token order in section (a). The human runs the IAM policy
  simulator in the console and decodes an encoded message with their own credentials.
  The agent cannot call `sts:DecodeAuthorizationMessage` under any role. AWS Ops Agent (formerly
  AWS DevOps Agent) applies a permission guardrail to every session it creates, and
  Limiting Agent Access in an AWS Account puts three sets in it: the `AIDevOpsAgentAccessPolicy`
  permissions ("These permissions are included in the
  guardrail"), and "The guardrail also permits every action in the ReadOnlyAccess AWS managed policy,
  plus a few additional permissions." The action is in none of the three (checked against version 18
  of `AIDevOpsAgentAccessPolicy`, version 193 of `ReadOnlyAccess` and the page's table of the
  additional permissions), and the page says: "If you add a permission to your role that is not in
  the guardrail, the agent cannot use it."
- **Readable by the agent's own calls only from the right account:** the agent's own calls can read
  Organizations policies from the management account or a delegated administrator. From any other
  member account these calls are refused, and the user can supply the policies instead (the read
  definition in section (a)); L4 takes its token from section (a), and when section (b) names L4 for
  the context phrase, section (a), clause 1, gives the evidence (the message and any policy ARN it
  quotes). The agent's own calls can read a bucket policy or a key policy in another account only when
  it has access to that account; its owner can also send the document for the user to supply (the read
  definition in section (a)).

## Reference Links

- Troubleshoot access denied error messages (message grammar, context phrases, VPC endpoint CloudTrail
  note): https://docs.aws.amazon.com/IAM/latest/UserGuide/troubleshoot_access-denied.html
- Control access to VPC endpoints using endpoint policies (AWS PrivateLink):
  https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-access.html
- Key policies in AWS KMS (key policy must allow before IAM policies take effect):
  https://docs.aws.amazon.com/kms/latest/developerguide/key-policies.html
- Allowing users in other accounts to use a KMS key (a key in another account needs the key policy and
  the caller's IAM policy, or grants that manage access to the key):
  https://docs.aws.amazon.com/kms/latest/developerguide/key-policy-modifying-external-accounts.html
- IAM JSON policy elements: Principal (AWS account principals in a resource-based policy):
  https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_elements_principal.html
- Cross-account policy evaluation logic (the resource-based policy may name the entire account):
  https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic-cross-account.html
- AWS STS AssumeRole (caller permission in the same account and across accounts):
  https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html
- Import format quotas and validation (import log group `/aws-dynamodb/imports`):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/S3DataImport.Validation.html
- Actions, resources and condition keys for Amazon CloudWatch Logs (log-group ARN format):
  https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazoncloudwatchlogs.html
- Policy evaluation logic:
  https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html
- How AWS evaluates requests to allow or deny access (resource-based policies by the principal they
  name, session principals, the root user's full access):
  https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic_policy-eval-denyallow.html
- Permissions boundaries for IAM entities (effective permissions with boundaries, resource-based
  policies by principal): https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html
- Policies and permissions in IAM (session policies; policies and the root user):
  https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies.html
- Authorization with IAM identity-based policies and DynamoDB resource-based policies (same-account
  rule): https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/rbac-auth-iam-id-based-policies-DDB.html
- Using resource-based policies for DynamoDB (tables, indexes, streams, Access Analyzer, Block Public
  Access): https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/access-control-resource-based.html
- Cross-account access with resource-based policies (the cross-account rule of section (d), full ARN,
  logging, billing):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/rbac-cross-account-access.html
- Operations that support resource-based policies and cross-account access:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/rbac-iam-actions.html
- Resource-based policy considerations (20 KB, 15 seconds, AWS managed keys, legacy global tables):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/rbac-considerations.html
- Block Public Access for resource-based policies:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/rbac-bpa-rbp.html
- Condition keys for fine-grained access control:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/specifying-conditions.html
- Encryption at rest, key policies and grants:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/encryption.usagenotes.html
- TableDescription (`INACCESSIBLE_ENCRYPTION_CREDENTIALS`, `ARCHIVING`, `ARCHIVED`,
  `REPLICATION_NOT_AUTHORIZED`): https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_TableDescription.html
- Logging DynamoDB operations with CloudTrail (data events, resource types):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/logging-using-cloudtrail.html
- Requesting a table export to Amazon S3:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/S3DataExport_Requesting.html
- Requesting a table import from Amazon S3:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/S3DataImport.Requesting.html
- Forward access sessions (requests a service makes on the caller's behalf, VPC endpoint condition
  keys): https://docs.aws.amazon.com/IAM/latest/UserGuide/access_forward_access_sessions.html
- Gateway endpoints for DynamoDB (example endpoint policies, `aws:PrincipalArn` condition):
  https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-ddb.html
- Interface endpoints for DynamoDB (example endpoint policy):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/privatelink-interface-endpoints.html
- IAM global condition context keys (`aws:PrincipalArn`):
  https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_condition-keys.html
- Using server-side encryption with AWS KMS keys (SSE-KMS) in Amazon S3 (S3 requests the data key):
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingKMSEncryption.html
- SCP evaluation (an allow at every level):
  https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps_evaluation.html
- RCP evaluation (`RCPFullAWSAccess` cannot be detached):
  https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_rcps_evaluation.html
- SCPs (they do not affect users or roles in the management account):
  https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html
- RCPs (they do not affect resources in the management account):
  https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_rcps.html
- DAX access control:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.access-control.html
- AWS PrivateLink for DAX (interface endpoints for the DAX management APIs):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/dax-private-link.html
- DAX: how it works (the DAX client sends requests to the cluster endpoint):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DAX.concepts.html
- Actions, resources and condition keys for Amazon DynamoDB Accelerator (DAX) (`application` resource
  type): https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazondynamodbacceleratordax.html
- IAM `GetUser` and the `User` data type (`PermissionsBoundary`):
  https://docs.aws.amazon.com/IAM/latest/APIReference/API_GetUser.html,
  https://docs.aws.amazon.com/IAM/latest/APIReference/API_User.html
- Actions, resources and condition keys for Amazon DynamoDB (Service Authorization Reference):
  https://docs.aws.amazon.com/service-authorization/latest/reference/list_dynamodb.html
- Grants in AWS KMS (grants are considered along with key policies and IAM policies):
  https://docs.aws.amazon.com/kms/latest/developerguide/grants.html
- Process DynamoDB records with Lambda (a stream in another account needs a resource-based policy): https://docs.aws.amazon.com/lambda/latest/dg/services-dynamodb-eventsourcemapping.html
- Attaching a resource-based policy to a DynamoDB stream (stream ARN, stream actions):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/rbac-attach-resource-policy-streams.html
- AWS PrivateLink for DynamoDB Streams (no gateway endpoints, example endpoint policy):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/privatelink-streams.html
- DescribeImport API reference (`CloudWatchLogGroupArn`, `TableCreationParameters`):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_DescribeImport.html
- PutResourcePolicy API reference (the `Policy` parameter):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_PutResourcePolicy.html
- Limiting Agent Access in an AWS Account (the permission guardrail, the permissions it supports
  beyond `ReadOnlyAccess`): https://docs.aws.amazon.com/devopsagent/latest/userguide/aws-devops-agent-security-limiting-agent-access-in-an-aws-account.html
