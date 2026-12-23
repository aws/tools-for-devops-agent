# SOP-007: Resolve AWS CLI Credential Issues Blocking Patching

| Field | Value |
|-------|-------|
| ID | SOP-007 |
| Category | aws_cli_credentials |
| Severity | Medium |
| Risk Level | Low |
| Platforms | Linux |
| Distributions | Amazon Linux 2, Amazon Linux 2023, Ubuntu 20.04, Ubuntu 22.04, RHEL 8, RHEL 9 |
| Requires Reboot | No |
| Estimated Duration | 90 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- Patch pre-checks fail with "Unable to locate credentials" or "ExpiredTokenException"
- SSM agent unable to assume instance profile role
- Patch download from S3 fails with "Access Denied" or credential errors
- "InvalidClientTokenId" or "SignatureDoesNotMatch" errors in patch logs
- "The security token included in the request is expired" during patching
- "NoCredentialProviders: no valid providers in chain" from AWS SDK

## Root Cause

AWS CLI credential issues during patching caused by:

- Instance metadata service (IMDS) unreachable or throttled — hop limit of 1 blocks metadata from containers, or iptables rules block 169.254.169.254
- Stale credentials cached in ~/.aws/credentials file override the instance profile (leftover from development or manual testing)
- IMDSv2 token expired and not refreshed — applications holding long-lived tokens that HTTP PUT renewal fails
- Instance profile not attached or IAM role trust policy does not trust ec2.amazonaws.com
- AWS CLI config file pointing to wrong credential source (e.g., credential_process pointing to expired SSO session)
- Clock skew on the instance causes signature validation failures (more than 5 minutes drift)

## Related Failure Patterns

- SOP-003 (Network Unreachable) — network issues can block IMDS access and appear as credential failures
- SOP-016 (WPAD Proxy) — proxy misconfiguration blocking IMDS on Windows

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Instance has an IAM instance profile attached (check in EC2 console)

## Diagnosis

Determine credential provider chain:

```bash
aws configure list 2>&1; echo "---"; curl -s --noproxy '*' --connect-timeout 2 --max-time 5 -o /dev/null -w "%{http_code}" http://169.254.169.254/latest/meta-data/ 2>/dev/null; echo " (IMDS HTTP status)"
```

Check for clock skew:

```bash
date -u; curl -sI --connect-timeout 5 --max-time 10 https://s3.amazonaws.com 2>/dev/null | grep -i "^date:"
```

## Remediation Steps

Steps 5 and 6 and the Validation run `aws sts get-caller-identity` and `aws s3 ls` on the instance on purpose. They are read-only checks that the instance profile's credentials work from the instance itself, which is what the SSM Agent needs to download patches. They aren't `aws-cli` operator commands: run them on the instance, not in CloudShell.

### Step 1: Verify IMDS accessibility

```bash
TOKEN=$(curl -s --noproxy '*' --connect-timeout 2 --max-time 5 -X PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 21600" 2>/dev/null) && curl -s --noproxy '*' --connect-timeout 2 --max-time 5 -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/iam/security-credentials/ && echo "" && echo "IMDS OK" || echo "IMDS FAILED"
```

Expected output: Role name followed by "IMDS OK"
On failure: go to Step 2

### Step 2: Fix IMDS connectivity (iptables rules may block)

> Note: an iptables rule that drops traffic to IMDS can be a deliberate control (for example, to keep containers or other local processes from reaching the instance's credentials). This step removes it only for the patch window: it records the rule's position first, and Restore After Patching puts the rule back after the patch Install (whether it succeeded or failed) and straight away if remediation aborts. Removing it for good is the customer's decision.

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
T=/var/lib/patch-remediation/sop007-imds-rule.txt
if iptables -C OUTPUT -d 169.254.169.254 -j DROP 2>/dev/null; then POS=$(iptables -S OUTPUT | grep -v '^-P' | grep -n -x -- '-A OUTPUT -d 169.254.169.254/32 -j DROP' | head -1 | cut -d: -f1); [ -n "$POS" ] || POS=1; [ -e "$T" ] || echo "$POS" > "$T"; iptables -D OUTPUT -d 169.254.169.254 -j DROP && echo "IMDS unblocked for the patch window (rule position $POS recorded in $T)" || echo "ERROR: failed to delete blocking rule"; else echo "No blocking rule found"; fi
```

Expected output: "IMDS unblocked for the patch window (...)" or "No blocking rule found"
On failure: continue

### Step 3: Remove a stale root credential file that overrides the instance profile

> Note: the SSM Agent and Patch Manager run as root, so only `/root/.aws/credentials` can override the instance profile for patching; other users' credential files are left alone. Moving the file is the fix itself, so it isn't undone after patching. The move is recorded, and Rollback puts the file back.

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
T=/var/lib/patch-remediation/sop007-credentials.txt; F=/root/.aws/credentials
if [ -f "$F" ] && [ ! -L "$F" ]; then BAK="$F.bak.$(date +%s)"; echo "$F $BAK" >> "$T"; mv "$F" "$BAK" && echo "Moved $F to $BAK (recorded in $T)"; else echo "No $F to move"; fi; echo "Stale creds cleared"
```

Expected output: "Stale creds cleared"
On failure: continue

### Step 4: Fix clock skew if present

```bash
if command -v chronyc &>/dev/null; then chronyc makestep 2>/dev/null; echo "Clock synced via chrony"; elif command -v ntpdate &>/dev/null; then ntpdate -u 169.254.169.123 2>/dev/null; echo "Clock synced via ntp"; else echo "No NTP client found"; fi
```

Expected output: "Clock synced via chrony" or equivalent
On failure: continue

### Step 5: Verify AWS CLI can obtain credentials from instance profile

```bash
aws sts get-caller-identity --output json 2>&1; echo "STS_EXIT:$?"
```

Expected output: JSON with Account, Arn, UserId and "STS_EXIT:0"
On failure: abort

### Step 6: Verify S3 access for patch downloads

```bash
REGION=$(curl -s --noproxy '*' --connect-timeout 2 --max-time 5 -H "X-aws-ec2-metadata-token: $(curl -s --noproxy '*' --connect-timeout 2 --max-time 5 -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')" http://169.254.169.254/latest/meta-data/placement/region); aws s3 ls s3://aws-ssm-${REGION}/ --region $REGION 2>&1 | head -3; echo "S3 access check done"
```

Expected output: S3 listing followed by "S3 access check done"
On failure: continue (may indicate IAM policy issue rather than credential issue)

## Validation

```bash
aws sts get-caller-identity --output text && echo "CREDENTIALS OK"
```

Expected: Account ID, ARN, UserId followed by "CREDENTIALS OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Put back the IMDS iptables rule removed in Step 2

```bash
T=/var/lib/patch-remediation/sop007-imds-rule.txt
if [ ! -e "$T" ] && [ ! -L "$T" ]; then echo "Nothing to restore: no change recorded ($T not found)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
POS=$(head -1 "$T"); case "$POS" in ''|*[!0-9]*) POS=1;; esac
if iptables -C OUTPUT -d 169.254.169.254 -j DROP 2>/dev/null; then rm -f "$T"; echo "IMDS block already present - nothing to restore"; exit 0; fi
N=$(iptables -S OUTPUT | grep -vc '^-P'); [ "$POS" -gt $((N+1)) ] && POS=$((N+1))
if iptables -I OUTPUT "$POS" -d 169.254.169.254 -j DROP; then rm -f "$T"; echo "SOP-007 IMDS BLOCK RESTORED (OUTPUT rule $POS)"; else echo "NOT RESTORED: could not re-add the IMDS DROP rule - $T kept for retry"; exit 1; fi
```

Expected output: "SOP-007 IMDS BLOCK RESTORED (...)" or "Nothing to restore"
On failure: continue

## Rollback

Run the steps in Restore After Patching, then put back the credential file Step 3 moved:

```bash
T=/var/lib/patch-remediation/sop007-credentials.txt
if [ ! -e "$T" ] && [ ! -L "$T" ]; then echo "Nothing to roll back: no credential file was moved ($T not found)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0; while read -r ORIG BAK; do if [ -e "$ORIG" ]; then echo "WARNING: $ORIG exists again - not overwriting it with $BAK"; FAIL=1; elif [ -f "$BAK" ] && mv "$BAK" "$ORIG"; then echo "Restored $ORIG"; else echo "WARNING: could not restore $ORIG from $BAK"; FAIL=1; fi; done < "$T"
if [ "$FAIL" -eq 0 ]; then rm -f "$T"; echo "Credentials restored"; else echo "NOT RESTORED: $T kept for retry"; exit 1; fi
```

## Escalation

If credentials cannot be obtained after IMDS is accessible:
- Verify the instance profile is attached: check EC2 console or `aws ec2 describe-instances`
- Verify the IAM role's trust policy includes `ec2.amazonaws.com` as a trusted principal
- Check if the role has been deleted or its permissions boundary blocks `sts:AssumeRole`
- For IMDSv2 issues, check the instance metadata options hop limit (`aws ec2 describe-instances --instance-id ... --query 'Reservations[].Instances[].MetadataOptions'`)

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-007 diagnosis 1 sha256:7b02a8da55a840ca`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | linux | `7b02a8da55a840ca` |
| diagnosis 2 | linux | `f0cec3305b5afc8a` |
| step 1 | linux | `b3b17e48974db4ad` |
| step 2 | linux | `181d79d17a5edfe4` |
| step 3 | linux | `4620de2c0d6eef6d` |
| step 4 | linux | `9097e341b59ed3ed` |
| step 5 | linux | `652e0bcdb315c8af` |
| step 6 | linux | `8809826bbe2fa371` |
| validation 1 | linux | `2485fff4d3e477a2` |
| restore 1 | linux | `a7855b3a7451c974` |
| rollback 1 | linux | `1fd855e6bd137729` |
