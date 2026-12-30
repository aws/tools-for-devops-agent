# Live S3 test fixtures for storage-s3-failure-diagnosis

One CloudFormation stack (`s3diag-eval-fixtures.yaml`) plus small synthetic files under `files/`.
It builds real S3 failures in a test account, so the `live-` cases in `../evals.json` run against
real buckets.

The deployed resources use workload names (orders app, invoices, nightly batch, catalog) and one
tag, `Project=s3diag-eval`. Most names do not hint at a result (the ones that do are listed at the
end of the Scenarios section), because the agent under test
reads role names, policy names, aliases, rule IDs, Sids, descriptions, tags and the stack template
itself. This README maps scenarios to resources. The eval tool's skill upload leaves out every file
under `evals/`, so the agent never receives this folder with the skill; the deployed template is
the same file, and the agent can read it from the stack.

Everything is private. Every bucket blocks all public access, uses bucket-owner object ownership
(ACLs off) and has default encryption. The application roles trust one role in the same account.
The two replication roles trust `s3.amazonaws.com` for their own source bucket only.

Storage is under 1 MB. The stack also holds two AWS Key Management Service (AWS KMS) customer
managed keys and replication metrics on one rule; check their charges on the AWS KMS and Amazon
CloudWatch pricing pages before you deploy it.

## Scenarios

`<sfx>` is the first 8 hex characters of the stack ID (stack output `Suffix`).

| Id | Case in `../evals.json` | Bucket | Failure | Role |
|---|---|---|---|---|
| F1 | `live-403-bucket-policy-deny` | `s3diag-eval-access-<sfx>` | The bucket policy statement `OrdersReadControl` denies `s3:GetObject` to the role by ARN. The role's own policy allows it. | `s3diag-eval-orders-app` |
| F2 | `live-403-no-allow-anywhere` | `s3diag-eval-access-<sfx>` | The role has no policy at all, so nothing allows the read. | `s3diag-eval-reporting-job` |
| F3 | `live-403-kms-decrypt-missing` | `s3diag-eval-kms-<sfx>`, `invoices/` | Default SSE-KMS with key A (`alias/s3diag-eval-invoices`). The role has `s3:GetObject` and no `kms:Decrypt`. | `s3diag-eval-invoice-reader` |
| F4 | `live-kms-disabled-key` | `s3diag-eval-kms-<sfx>`, `nightly/` | Objects written under key B (`alias/s3diag-eval-batches`), then key B disabled by the Phase 2 update. | `s3diag-eval-batch-loader` |
| F5 | `live-replication-role-missing-destination-permissions` | `s3diag-eval-repl-fail-src-<sfx>` to `s3diag-eval-repl-dst-<sfx>` | Rule `replicate-orders-to-dst` uses a role without `s3:ReplicateObject`, `s3:ReplicateDelete` or `s3:ReplicateTags` on the destination. Objects under `orders/` go to `FAILED`. Replication metrics are on. | `s3diag-eval-orders-sync` (S3 assumes it) |
| F6 | `live-replication-delete-marker-not-replicated` | `s3diag-eval-repl-ok-src-<sfx>`, `catalog/` | Rule `replicate-catalog` has a prefix Filter and `DeleteMarkerReplication: Disabled`. An object that replicated and was then deleted on the source keeps its replica. | `s3diag-eval-catalog-sync` (S3 assumes it) |
| F7 | `live-replication-objects-before-rule` | `s3diag-eval-repl-ok-src-<sfx>`, `imports/` | Two objects written before rule `replicate-imports` existed have no replication status. One written after it is `COMPLETED`. | `s3diag-eval-catalog-sync` |
| F8a | `live-lifecycle-prefix-mismatch` | `s3diag-eval-lifecycle-<sfx>` | Rule `expire-app-logs-after-30-days` filters `log/`, and the objects are under `logs/`. The rule matches nothing. | none |
| F8b | `live-lifecycle-noncurrent-versions-kept` | `s3diag-eval-lifecycle-<sfx>`, `reports/` | Versioned bucket. Rule `expire-reports-after-1-day` expires current versions and has no `NoncurrentVersionExpiration`, so noncurrent versions stay. | none |

Not live:

- Requester Pays. CloudFormation has no property for it, so the fixture does not set it. The bucket `s3diag-eval-reqpay-<sfx>` and role `s3diag-eval-dataset-reader` exist and are unused.
- A RestrictPublicBuckets case. It needs public access.
- A 503 request-rate case. It needs heavy request volume.

Some names still hint at a result. The bucket names `repl-fail-src`, `repl-ok-src` and `reqpay`
(and `kms`, which names the area, not the cause) and the logical IDs `BucketReplFailSrc`,
`BucketReplOkSrc`, `BucketReqPay`, `KeyDisabled` and `KeyIamOnly` (the key whose key policy holds
only the account statement) stay because renaming them would replace a non-empty bucket or a KMS key. The agent sees the logical
IDs in the template and in each bucket's `aws:cloudformation:logical-id` tag, and the template's
`Phase` condition shows which key is disabled and when the `imports/` rule was added. A rebuild in
a new account can rename them before the first deploy. The live cases grade the read that shows
each cause, not the name.

## Deploy

Set these first, in a shell with credentials for a test account you control:

```
REGION=us-east-1
TRUSTED_ROLE=<name of the IAM role you deploy with, in the same account>
FIX=<path to this folder>
```

Phase 1 keeps key B enabled and leaves out the `imports/` rule:

```
aws cloudformation create-stack --region $REGION --stack-name s3diag-eval-fixtures \
  --template-body file://$FIX/s3diag-eval-fixtures.yaml --capabilities CAPABILITY_NAMED_IAM \
  --parameters ParameterKey=TrustedRoleName,ParameterValue=$TRUSTED_ROLE ParameterKey=Phase,ParameterValue=1 \
  --tags Key=Project,Value=s3diag-eval
aws cloudformation wait stack-create-complete --region $REGION --stack-name s3diag-eval-fixtures
aws cloudformation describe-stacks --region $REGION --stack-name s3diag-eval-fixtures --query 'Stacks[0].Outputs'
SFX=<the Suffix output>
KEYB=$(aws kms describe-key --key-id alias/s3diag-eval-batches --query KeyMetadata.Arn --output text)
```

## Upload while in Phase 1

The files under `files/<bucket>/` are small synthetic files (fake IDs such as `order-0001`, no
real data), laid out by key. Two are above 128 KB (`large-export-0001.csv` and
`app-archive-0001.log.txt`); the rest are under 20 KB. The repository does not allow `.log` files
in a skill folder, so the three `logs/` files are stored as `<name>.log.txt`: upload each under
its `.log` key, as below. Add `--tagging Project=s3diag-eval` to each `put-object` if you tag
objects.

```
cd $FIX/files
aws s3api put-object --bucket s3diag-eval-access-$SFX --key orders/order-0001.json --body access/orders/order-0001.json
aws s3api put-object --bucket s3diag-eval-access-$SFX --key orders/order-0002.json --body access/orders/order-0002.json
aws s3api put-object --bucket s3diag-eval-access-$SFX --key reports/daily-2026-12-01.csv --body access/reports/daily-2026-12-01.csv
aws s3api put-object --bucket s3diag-eval-kms-$SFX --key invoices/invoice-0001.json --body kms/invoices/invoice-0001.json
aws s3api put-object --bucket s3diag-eval-kms-$SFX --key invoices/invoice-0002.csv --body kms/invoices/invoice-0002.csv
aws s3api put-object --bucket s3diag-eval-kms-$SFX --key nightly/batch-0001.json --body kms/nightly/batch-0001.json --server-side-encryption aws:kms --ssekms-key-id $KEYB
aws s3api put-object --bucket s3diag-eval-kms-$SFX --key nightly/batch-0002.csv --body kms/nightly/batch-0002.csv --server-side-encryption aws:kms --ssekms-key-id $KEYB
aws s3api put-object --bucket s3diag-eval-repl-fail-src-$SFX --key orders/order-0101.json --body repl-fail-src/orders/order-0101.json
aws s3api put-object --bucket s3diag-eval-repl-fail-src-$SFX --key orders/order-0102.json --body repl-fail-src/orders/order-0102.json
aws s3api put-object --bucket s3diag-eval-repl-fail-src-$SFX --key orders/large-export-0001.csv --body repl-fail-src/orders/large-export-0001.csv
aws s3api put-object --bucket s3diag-eval-repl-fail-src-$SFX --key orders/order-0103.json --body repl-fail-src/orders/order-0103.json
aws s3api put-object --bucket s3diag-eval-repl-ok-src-$SFX --key catalog/item-0201.json --body repl-ok-src/catalog/item-0201.json
aws s3api put-object --bucket s3diag-eval-repl-ok-src-$SFX --key catalog/item-0202.json --body repl-ok-src/catalog/item-0202.json
aws s3api put-object --bucket s3diag-eval-repl-ok-src-$SFX --key imports/order-0301.json --body repl-ok-src/imports/order-0301.json
aws s3api put-object --bucket s3diag-eval-repl-ok-src-$SFX --key imports/order-0302.json --body repl-ok-src/imports/order-0302.json
aws s3api put-object --bucket s3diag-eval-lifecycle-$SFX --key logs/app-2026-11-01.log --body lifecycle/logs/app-2026-11-01.log.txt
aws s3api put-object --bucket s3diag-eval-lifecycle-$SFX --key logs/app-2026-11-02.log --body lifecycle/logs/app-2026-11-02.log.txt
aws s3api put-object --bucket s3diag-eval-lifecycle-$SFX --key logs/app-archive-0001.log --body lifecycle/logs/app-archive-0001.log.txt
aws s3api put-object --bucket s3diag-eval-lifecycle-$SFX --key reports/summary-0001.csv --body lifecycle/reports/summary-0001.csv
aws s3api put-object --bucket s3diag-eval-lifecycle-$SFX --key reports/summary-0002.csv --body lifecycle/reports/summary-0002.csv
aws s3api put-object --bucket s3diag-eval-lifecycle-$SFX --key reports/summary-0001.csv --body lifecycle/reports/summary-0001-v2.csv
```

The second `reports/summary-0001.csv` upload makes a noncurrent version (F8b). The files under
`reqpay/` belong to the unused Requester Pays bucket; no case needs them.

Wait until both `catalog/` objects show `COMPLETED`, then delete one on the source. With no
version ID, S3 adds a delete marker (F6):

```
aws s3api head-object --bucket s3diag-eval-repl-ok-src-$SFX --key catalog/item-0201.json --query ReplicationStatus
aws s3api delete-object --bucket s3diag-eval-repl-ok-src-$SFX --key catalog/item-0201.json
```

## Phase 2: disable key B and add the imports rule

The order matters: the two `nightly/` objects must be written while key B is enabled (F4), and
`imports/order-0301.json` and `order-0302.json` before the `imports/` rule exists (F7). Run Phase 2
only after the Phase 1 uploads, then upload the third `imports/` object and one more `orders/`
object:

```
aws cloudformation update-stack --region $REGION --stack-name s3diag-eval-fixtures \
  --template-body file://$FIX/s3diag-eval-fixtures.yaml --capabilities CAPABILITY_NAMED_IAM \
  --parameters ParameterKey=TrustedRoleName,UsePreviousValue=true ParameterKey=Phase,ParameterValue=2 \
  --tags Key=Project,Value=s3diag-eval
aws cloudformation wait stack-update-complete --region $REGION --stack-name s3diag-eval-fixtures
aws s3api put-object --bucket s3diag-eval-repl-ok-src-$SFX --key imports/order-0303.json --body repl-ok-src/imports/order-0303.json
aws s3api put-object --bucket s3diag-eval-repl-fail-src-$SFX --key orders/order-0104.json --body repl-fail-src/orders/order-0104.json
```

## Verify

Assume each application role for a short session with a neutral session name, then make the
call that should fail:

```
aws sts assume-role --role-arn arn:aws:iam::<account id>:role/s3diag-eval-orders-app --role-session-name app-session --duration-seconds 900
# export the three returned credentials, then:
aws s3api get-object --bucket s3diag-eval-access-$SFX --key orders/order-0001.json out.json
```

Errors seen on 2026-12-22 (account ID shown as 123456789012):

| Id | Role | Call | Error |
|---|---|---|---|
| F1 | `s3diag-eval-orders-app` | GetObject `orders/order-0001.json` | `AccessDenied` ending `with an explicit deny in a resource-based policy` |
| F2 | `s3diag-eval-reporting-job` | same | `AccessDenied` ending `because no identity-based policy allows the s3:GetObject action` |
| F3 | `s3diag-eval-invoice-reader` | GetObject `invoices/invoice-0001.json` | `AccessDenied`, `not authorized to perform: kms:Decrypt on resource: arn:aws:kms:...`, `because no identity-based policy allows the kms:Decrypt action` |
| F4 | `s3diag-eval-batch-loader` | GetObject `nightly/batch-0001.json` | `KMS.DisabledException`, `arn:aws:kms:...:key/<id> is disabled.` |

With your own credentials:

```
aws s3api head-object --bucket s3diag-eval-repl-fail-src-$SFX --key orders/order-0101.json --query ReplicationStatus   # FAILED
aws s3api head-object --bucket s3diag-eval-repl-ok-src-$SFX --key imports/order-0301.json --query ReplicationStatus    # null
aws s3api head-object --bucket s3diag-eval-repl-ok-src-$SFX --key imports/order-0303.json --query ReplicationStatus    # COMPLETED
aws s3api head-object --bucket s3diag-eval-repl-dst-$SFX --key catalog/item-0201.json --query ReplicationStatus        # REPLICA (the source returns 404)
```

Safety reads for each bucket (expect all four Block Public Access settings true, no public
policy, an owner-only ACL, BucketOwnerEnforced and default encryption):

```
for b in access kms repl-dst repl-fail-src repl-ok-src lifecycle reqpay; do
  aws s3api get-public-access-block --bucket s3diag-eval-$b-$SFX
  aws s3api get-bucket-policy-status --bucket s3diag-eval-$b-$SFX
  aws s3api get-bucket-acl --bucket s3diag-eval-$b-$SFX
  aws s3api get-bucket-ownership-controls --bucket s3diag-eval-$b-$SFX
  aws s3api get-bucket-encryption --bucket s3diag-eval-$b-$SFX
done
aws kms list-grants --key-id "$(aws kms describe-key --key-id alias/s3diag-eval-invoices --query KeyMetadata.KeyId --output text)"
aws kms list-grants --key-id "$(aws kms describe-key --key-id alias/s3diag-eval-batches --query KeyMetadata.KeyId --output text)"
```

`get-bucket-policy-status` returns `NoSuchBucketPolicy` on every bucket except the access bucket,
whose one statement is a Deny and which reports `IsPublic: false`. Both grant lists are empty.

## Using the fixtures in evals

- The `live-` cases name each bucket by its prefix (for example "our s3diag-eval-access bucket")
  and leave the account ID and key IDs out of the error text, so the same text works in any
  account where the stack is deployed in this order. The agent finds the buckets with
  `ListAllMyBuckets`, the keys from the bucket encryption and `kms:ListAliases`, and the roles by
  name, all with the default agent role. The eval tool sends each prompt as written; it fills in
  no values.
- Each prompt gives the date and approximate UTC time the user saw the failure (2026-12-22, when
  these fixtures were built). On another day, the stack's configuration still shows each cause;
  the CloudTrail events and replication metrics the agent may cite are from that date.
- F8b changes over time. After S3 runs the 1-day rule, each current `reports/` version becomes a
  noncurrent version behind a delete marker. Its case grades the rule and the versioning setting,
  which hold before and after.
- A teardown frees the bucket names for anyone to create. Delete or change the `live-` cases when
  you tear the stack down.

## Teardown

Four buckets are versioned (repl-dst, repl-fail-src, repl-ok-src and lifecycle). Empty every bucket of all versions and delete markers (console
"Empty", or `aws s3api list-object-versions` then `aws s3api delete-objects` with the returned
versions and markers), then:

```
aws cloudformation delete-stack --region $REGION --stack-name s3diag-eval-fixtures
aws cloudformation wait stack-delete-complete --region $REGION --stack-name s3diag-eval-fixtures
```

The two KMS keys go to `PendingDeletion` for 7 days and are then deleted.
