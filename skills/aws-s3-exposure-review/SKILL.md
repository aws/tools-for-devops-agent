---
name: aws-s3-exposure-review
description: Use this skill when a user asks whether Amazon S3 buckets are publicly exposed
  or securely configured. Activate on prompts such as "are any of my S3 buckets
  public", "review S3 bucket security", "is Block Public Access on", "which
  buckets are not encrypted", "does this bucket policy allow anonymous access",
  "S3 bucket ACL AllUsers", "enforce HTTPS on S3", or "Policy:S3
  BucketPublicAccessGranted finding". Reviews account and bucket Block Public
  Access, bucket policies, ACLs, ownership controls, encryption, versioning, and
  logging, and returns prioritized findings. Reads configuration only and never
  lists or reads object contents.
metadata:
  author: rahulisationn
  version: "1.0.0"
  summary: Review S3 account and bucket public access settings, policies, ACLs, encryption, and logging and return prioritized exposure findings.
  aws-devops-agent-skills.agent-types: "CHAT, PREVENTION"
  aws-devops-agent-skills.aws-services: "Amazon S3, AWS IAM"
  aws-devops-agent-skills.technical-domains: "Security, Storage, Governance"
---

# AWS S3 exposure review

Find publicly exposed or weakly configured S3 buckets and return prioritized findings.

This skill uses **read-only S3 and S3 Control configuration APIs and IAM Access Analyzer**. It never changes bucket settings, never lists objects, and never reads object contents or metadata. Every fix is a recommendation for a human to approve.

## When to use

- A user asks whether any buckets are public or could become public
- A user asks about Block Public Access, bucket policies, ACLs, or encryption
- A user asks to confirm that data is encrypted and that transport is protected
- A GuardDuty or Config finding points at an S3 bucket and the configuration needs to be checked

## Hard AWS constraints

1. Bucket listing is global, but each bucket lives in a region. Find a bucket's region before calling bucket-level APIs, and treat an empty location as `us-east-1`.
2. Public access is the result of several layers: account-level Block Public Access, bucket-level Block Public Access, the bucket policy, the bucket ACL, and access point policies. Report each layer, not only one.
3. Account-level Block Public Access is read with the S3 Control API and needs the account ID. If it is not configured the API returns a no-configuration error, which means it is not set, not that the call failed.
4. Several configuration calls return a specific error when nothing is configured, for example no bucket policy, no encryption configuration, or no ownership controls. Treat these as findings of "not configured", not as failures.
5. `GetBucketPolicyStatus` reports whether the bucket policy makes the bucket public. It does not cover ACLs, so check ACL grants separately.
6. A public ACL grant is one to the `AllUsers` or `AuthenticatedUsers` group. `AuthenticatedUsers` means any AWS account holder, not only your organization.
7. Newer buckets have Block Public Access on, ACLs disabled by bucket owner enforced ownership, and default server-side encryption on. Older buckets may not, so do not assume the defaults.
8. Static website hosting and CloudFront origin buckets can be intentionally public or intentionally private behind a distribution. Ask or check before calling them a defect.

## Prerequisites

- Host identity already available in the Ops Agent space (do **not** ask for access keys)
- IAM permissions listed in `references/iam-readonly.json`
- Optional: IAM Access Analyzer enabled for external access findings on S3

Load `references/exposure-rules.md` for what counts as public and how to read each setting, and `references/hardening-checklist.md` for the non-exposure checks.

## Procedure

### 1. Scope

- If the user named buckets, use them
- Otherwise list all buckets and report the count. In a large account, review buckets flagged by earlier steps first
- Record the account ID for account-level calls

### 2. Account level

Read the account-level Block Public Access settings. If none are set, report that as a finding and continue.

### 3. Per bucket exposure checks

For each bucket in scope:

1. Find its region
2. Read bucket Block Public Access settings
3. Read policy status. If a policy exists, read it and look for `Principal` of `*` without a restrictive condition
4. Read ACL grants and look for `AllUsers` or `AuthenticatedUsers`
5. Read ownership controls to see whether ACLs are disabled
6. Check whether static website hosting is enabled

### 4. Decide exposure

- Block Public Access fully on at account level and bucket level and no policy status public → not publicly exposed. Still list other findings
- Policy status public, or a public ACL grant, with Block Public Access not covering it → **publicly exposed**
- Public policy or ACL, but Block Public Access blocks it → latent exposure. It becomes public if Block Public Access is removed. Report as medium
- Website hosting enabled or a CloudFront origin pattern → ask whether public access is intended before rating it

### 5. Hardening checks

For each bucket also check, following `references/hardening-checklist.md`:

- Default encryption and the key type
- Transport security enforced by policy
- Versioning, access logging, and lifecycle expectations
- Cross-account or external principals in the policy

### 6. External access findings

If an analyzer exists in the bucket's region, list active S3 findings and match them to buckets. If none exists, say so and recommend enabling one.

### 7. Prioritize and recommend

Rate each bucket using `references/exposure-rules.md`. For each finding give the bucket, the layer that exposes it, the evidence, and the recommended fix. Mark every fix as needing human approval.

## Output

1. Summary: buckets reviewed, count publicly exposed, latent, and not exposed
2. Findings table: severity, bucket, layer, evidence, recommendation
3. Hardening gaps per bucket
4. Intended-public candidates awaiting confirmation
5. Gaps: buckets or settings that could not be read and why

## Constraints

- Read-only
- Do not ask the user for AWS access keys
- Never list objects or read object contents, names, or metadata
- Do not invent bucket names or settings
- Treat not-configured responses as a finding, not an error
- Do not claim a change was made
