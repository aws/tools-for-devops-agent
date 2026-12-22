# Exposure rules for S3

## Layers

| Layer | What it controls | How to read it |
|---|---|---|
| Account Block Public Access | Overrides public settings on every bucket in the account | S3 Control public access block for the account |
| Bucket Block Public Access | Overrides public settings on one bucket | Bucket public access block |
| Bucket policy | Who can do what, including anonymous access | Bucket policy and policy status |
| Bucket ACL | Legacy grants to groups and accounts | Bucket ACL |
| Ownership controls | Whether ACLs are ignored | Bucket ownership controls |
| Access points | Separate policies for named access points | Access point policy, if access points are used |

Block Public Access has four settings: block public ACLs, ignore public ACLs, block public policy, and restrict public buckets. A bucket is protected against public policy and ACL exposure only when all four are on at the account or the bucket.

## What makes a bucket public

- Policy status says the bucket is public
- A statement with `Effect: Allow`, `Principal` of `*` (or `AWS: *`), and no condition that restricts the caller, such as source account, organization, VPC, or CloudFront origin access identity or control
- An ACL grant to `AllUsers`, or to `AuthenticatedUsers`

Write permissions for anonymous principals are more severe than read permissions.

## Severity

| Situation | Severity |
|---|---|
| Public write or public ACL write, and not blocked | Critical |
| Public read of a bucket not marked as intended-public, and not blocked | High |
| Public read on an intended-public website or distribution | Informational, but confirm |
| Public policy or ACL present but blocked by Block Public Access | Medium |
| Block Public Access not fully on at account level | Medium |
| External account in policy without conditions | Medium |
| `AuthenticatedUsers` ACL grant | High, since any AWS account holder qualifies |

## Not-configured responses

A bucket with no policy, no encryption configuration, no ownership controls, or no public access block returns a specific no-configuration error. Report each as "not configured". A missing public access block on a bucket without account-level protection is a finding.

## Region handling

Bucket-level calls must go to the bucket's region. The location call returns an empty value for `us-east-1` and the legacy value `EU` for `eu-west-1`.
