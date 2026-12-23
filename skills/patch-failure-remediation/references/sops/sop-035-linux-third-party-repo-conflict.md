# SOP-035: Resolve Third-Party Repository Conflicts During Patching

| Field | Value |
|-------|-------|
| ID | SOP-035 |
| Category | third_party_repo_conflict |
| Severity | Medium |
| Risk Level | Medium |
| Platforms | Linux |
| Distributions | RHEL 8, RHEL 9, Oracle Linux 8, Oracle Linux 9, Ubuntu 20.04, Ubuntu 22.04, Ubuntu 24.04, SLES 15, Amazon Linux 2, Amazon Linux 2023 |
| Requires Reboot | No |
| Estimated Duration | 120 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- "Error: Package X from repo Y requires Z, but none of the providers can be installed"
- Conflicting package versions between OS base repos and third-party repos (EPEL, Remi, IUS, PGDG, Docker, etc.)
- "Problem: package X-version.3rdparty conflicts with X provided by X-version.base"
- "The following packages have unmet dependencies" referencing PPA or third-party sources
- "cannot install both X-1.0 and X-2.0" where versions come from different repos
- Priority/cost settings causing wrong repo to be preferred
- "Packages excluded due to repository priority protections"

## Root Cause

Third-party repository conflicts occur when:

- EPEL, Remi, or other third-party repos provide packages that overlap with base OS packages at different versions
- Repository priority (priority= in .repo files) not configured, causing higher-version third-party packages to override base packages
- Docker/Kubernetes repos provide conflicting containerd, runc, or other system packages
- PostgreSQL PGDG repo provides system libraries that conflict with base
- Node.js/PHP third-party repos conflict with OS-provided versions
- Ubuntu PPAs provide packages that break apt dependency resolution
- SLES PackageHub providing conflicting packages with base modules

## Related Failure Patterns

- SOP-001 (Dependency Conflicts) — third-party repos are the most common cause
- SOP-030 (Excluded Packages) — exclusions are often applied to work around third-party conflicts

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Understanding of which third-party repos are intentionally configured

## Diagnosis

Identify all configured repositories and their priorities:

```bash
if command -v dnf &>/dev/null; then dnf repolist -v 2>&1 | grep -E "Repo-id|Repo-name|Repo-priority" | paste - - -; elif command -v apt &>/dev/null; then apt-cache policy 2>&1 | head -30; elif command -v zypper &>/dev/null; then zypper repos -p 2>&1; fi; echo "---"; dnf provides /usr/bin/containerd 2>/dev/null | head -10
```

## Remediation Steps

### Step 1: Identify conflicting repos

```bash
if command -v dnf &>/dev/null; then dnf repolist --all 2>&1 | grep -v "^$"; echo "---"; dnf check-update 2>&1 | grep -i "error\|conflict\|problem" | head -10; elif command -v apt-get &>/dev/null; then apt-get update 2>&1; apt-get -s upgrade 2>&1 | grep -i "conflict\|break\|held" | head -10; elif command -v zypper &>/dev/null; then zypper repos -d 2>&1; fi; echo "Repos identified"
```

Expected output: List of repositories and conflicts
On failure: continue

### Step 2: Disable problematic third-party repos temporarily

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
DISABLED_FILE="/var/lib/patch-remediation/sop035-repos.txt"; touch "$DISABLED_FILE"; if command -v dnf &>/dev/null; then THIRD_PARTY=$(dnf repolist --enabled 2>/dev/null | grep -iv "baseos\|appstream\|base\|updates\|extras\|oracle\|rhui\|amzn" | awk '{print $1}' | grep -v "^repo"); for repo in $THIRD_PARTY; do dnf config-manager --set-disabled "$repo" 2>/dev/null && { grep -qxF "$repo" "$DISABLED_FILE" || echo "$repo" >> "$DISABLED_FILE"; } && echo "Disabled: $repo"; done; elif command -v apt-get &>/dev/null; then find /etc/apt/sources.list.d/ -name "*.list" -not -name "*.disabled" | while read f; do if ! grep -qi "ubuntu\|debian\|canonical" "$f"; then mv "$f" "${f}.disabled" && { grep -qxF "$f" "$DISABLED_FILE" || echo "$f" >> "$DISABLED_FILE"; } && echo "Disabled: $f"; fi; done; fi; echo "Third-party repos disabled ($(wc -l < "$DISABLED_FILE") tracked)"
```

Expected output: List of disabled repos
On failure: continue

Only repos that were enabled are disabled, and each one disabled is recorded in `/var/lib/patch-remediation/sop035-repos.txt` (a dnf repo id, or the full path of an apt `.list` file). The file is in `/var/lib/patch-remediation`, which only root can write and which survives a reboot, and a re-run of this step appends to it rather than truncating it. The repos stay disabled through the patch Scan and Install.

### Step 3: Attempt update with only base repos

```bash
if command -v dnf &>/dev/null; then dnf check-update 2>&1 | tail -5; echo "Check exit: ${PIPESTATUS[0]}"; elif command -v apt-get &>/dev/null; then apt-get update 2>&1 && apt-get -s upgrade 2>&1 | tail -5; echo "Check exit: ${PIPESTATUS[0]}"; elif command -v zypper &>/dev/null; then zypper refresh 2>&1 && zypper list-updates 2>&1 | tail -5; echo "Check exit: ${PIPESTATUS[0]}"; fi
```

Expected output: Clean update check
On failure: continue

### Step 4: Verify dependency resolution is clean

```bash
if command -v dnf &>/dev/null; then dnf check 2>&1; echo "DNF check exit: $?"; elif command -v apt-get &>/dev/null; then apt-get check 2>&1; echo "APT check exit: $?"; elif command -v zypper &>/dev/null; then zypper verify 2>&1; echo "Zypper verify exit: $?"; fi
```

Expected output: Exit code 0
On failure: abort

## Validation

```bash
if command -v dnf &>/dev/null; then dnf check-update 2>&1 >/dev/null; RC=$?; [ $RC -eq 0 ] || [ $RC -eq 100 ] && echo "REPO CONFLICTS RESOLVED" || echo "STILL CONFLICTING: $RC"; elif command -v apt-get &>/dev/null; then if apt-get -s upgrade 2>&1 | grep -qiE "conflict|broken|held"; then echo "STILL CONFLICTING"; else echo "REPO CONFLICTS RESOLVED"; fi; fi
```

Expected: "REPO CONFLICTS RESOLVED"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Re-enable the third-party repos disabled in Step 2

```bash
T=/var/lib/patch-remediation/sop035-repos.txt
if [ ! -e "$T" ] && [ ! -L "$T" ]; then echo "Nothing to restore: no change recorded ($T not found)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0; APT_CHANGED=0
while read -r r; do
  [ -z "$r" ] && continue
  case "$r" in
    /*)
      if [ -f "${r}.disabled" ] && [ ! -e "$r" ]; then
        if mv "${r}.disabled" "$r"; then echo "Re-enabled: $r"; APT_CHANGED=1; else echo "WARNING: could not re-enable $r"; FAIL=1; fi
      elif [ -f "$r" ]; then echo "Already enabled: $r"
      else echo "WARNING: neither $r nor ${r}.disabled exists - nothing to restore"; fi
      ;;
    *)
      if command -v dnf >/dev/null 2>&1 && dnf config-manager --set-enabled "$r" >/dev/null 2>&1; then echo "Re-enabled: $r"; else echo "WARNING: could not re-enable repo $r"; FAIL=1; fi
      ;;
  esac
done < "$T"
if [ "$APT_CHANGED" -eq 1 ]; then apt-get update >/dev/null 2>&1 || echo "WARNING: apt-get update reported errors after re-enabling sources"; fi
if [ "$FAIL" -eq 0 ]; then rm -f "$T"; echo "Repos restored"; else echo "NOT RESTORED: some repos not restored - $T kept for retry"; exit 1; fi
```

Expected output: "Repos restored" or "Nothing to restore"
On failure: continue

## Rollback

Run the steps in Restore After Patching.

## Escalation

If conflicts cannot be resolved by priority alone:
- Use `dnf module` commands to switch conflicting module streams on RHEL 8/9
- Pin specific package versions from third-party repos: `dnf versionlock add <package>`
- Create exclude= directives in the third-party .repo file for conflicting base packages
- For Docker/containerd conflicts: use Docker's official repo and exclude containerd from base repos
- Consider using `dnf swap` to replace conflicting packages atomically

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-035 diagnosis 1 sha256:6d11c40f87d6a947`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | linux | `6d11c40f87d6a947` |
| step 1 | linux | `4373b5aa18c177d2` |
| step 2 | linux | `77501c39e1359496` |
| step 3 | linux | `4b068b85a6a0d925` |
| step 4 | linux | `26903f08d094b78f` |
| validation 1 | linux | `773d8b2d14d36845` |
| restore 1 | linux | `ec95f6334a6cde02` |
