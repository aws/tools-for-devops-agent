# SOP-037: Resolve Oracle Linux UEK/RHCK Kernel Conflict During Patching

| Field | Value |
|-------|-------|
| ID | SOP-037 |
| Category | oracle_linux_kernel_conflict |
| Severity | High |
| Risk Level | Medium |
| Platforms | Linux |
| Distributions | Oracle Linux 8, Oracle Linux 9 |
| Requires Reboot | Yes |
| Estimated Duration | 180 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- "Error: Package kernel-uek conflicts with kernel" during patching
- Both UEK and RHCK kernel updates attempted causing transaction failure
- "Protected multilib versions" errors involving kernel packages
- ksplice-related errors blocking kernel updates
- "Problem: cannot install both kernel-uek-X and kernel-X"
- Oracle Linux yum server metadata references packages not available in configured repos
- "No package kernel-uek-devel available" when DKMS modules need rebuild

## Root Cause

Oracle Linux kernel conflicts occur when:

- Both UEK (Unbreakable Enterprise Kernel) and RHCK (Red Hat Compatible Kernel) repos are enabled simultaneously
- Patch baseline selects both kernel streams for update creating an unresolvable transaction
- ksplice-aware patching tries to apply userspace patches while kernel-level patches are also queued
- UEK repo version mismatches the installed UEK kernel branch (UEK6 vs UEK7)
- oraclelinux-release package update changes default kernel channel
- kernel-uek-devel package missing from UEK repo causing DKMS failures post-patch

## Related Failure Patterns

- SOP-026 (Kernel Headers Mismatch) — UEK needs specific kernel-uek-devel
- SOP-001 (Dependency Conflicts) — kernel multi-stream is a dependency resolution problem
- SOP-008 (GRUB2 Update) — kernel conflicts affect boot configuration

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Instance is running Oracle Linux 8 or 9
- Knowledge of whether instance should use UEK or RHCK

## Diagnosis

Determine running kernel type and available repos:

```bash
uname -r | grep -q "uek" && echo "Running: UEK" || echo "Running: RHCK"; echo "Kernel: $(uname -r)"; echo "---"; yum repolist 2>/dev/null | grep -iE "uek|rhck|ksplice|oracle"; echo "---"; rpm -qa | grep -i "kernel" | sort
```

## Remediation Steps

### Step 1: Identify running kernel channel

```bash
KERN=$(uname -r); if echo "$KERN" | grep -q "uek"; then CHANNEL="UEK"; UEK_VER=$(echo "$KERN" | grep -oP 'uek\K[0-9]+' || echo "unknown"); echo "Running UEK version: $UEK_VER (kernel: $KERN)"; else CHANNEL="RHCK"; echo "Running RHCK (kernel: $KERN)"; fi; echo "Channel: $CHANNEL"
```

Expected output: Kernel channel identification
On failure: continue

### Step 2: Disable conflicting kernel repo

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
T=/var/lib/patch-remediation/sop037-repos.txt; touch "$T"; PM=dnf; command -v dnf >/dev/null 2>&1 || PM=yum; ENABLED=$($PM repolist --enabled 2>/dev/null | awk '$1!="repo" && $1!="Last" {print $1}' | sed 's/^[!*]//; s#/.*##'); KERN=$(uname -r); if echo "$KERN" | grep -q "uek"; then for id in $ENABLED; do case "$id" in ol*_RHCK) if dnf config-manager --set-disabled "$id" >/dev/null 2>&1 || yum-config-manager --disable "$id" >/dev/null 2>&1; then grep -qxF "$id" "$T" || echo "$id" >> "$T"; echo "Disabled: $id"; fi;; esac; done; echo "Disabled RHCK repos (keeping UEK)"; else for id in $ENABLED; do case "$id" in ol*_UEK*) if dnf config-manager --set-disabled "$id" >/dev/null 2>&1 || yum-config-manager --disable "$id" >/dev/null 2>&1; then grep -qxF "$id" "$T" || echo "$id" >> "$T"; echo "Disabled: $id"; fi;; esac; done; echo "Disabled UEK repos (keeping RHCK)"; fi
```

Expected output: "Disabled RHCK repos" or "Disabled UEK repos"
On failure: continue

Only repos that are currently enabled and match the same patterns as before (`ol*_RHCK` or `ol*_UEK*`) are disabled, one by one, and each one disabled is recorded in `/var/lib/patch-remediation/sop037-repos.txt`. The file is in `/var/lib/patch-remediation`, which only root can write and which survives the reboot this SOP may need. The repos stay disabled through the patch Scan and Install.

### Step 3: Disable ksplice if causing conflicts

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
if rpm -q ksplice-tools &>/dev/null; then T=/var/lib/patch-remediation/sop037-repos.txt; S=/var/lib/patch-remediation/sop037-services.txt; touch "$T" "$S"; if systemctl is-active --quiet uptrack 2>/dev/null; then grep -qxF uptrack "$S" || echo uptrack >> "$S"; systemctl stop uptrack 2>/dev/null && echo "Stopped: uptrack"; fi; PM=dnf; command -v dnf >/dev/null 2>&1 || PM=yum; for id in $($PM repolist --enabled 2>/dev/null | awk '$1!="repo" && $1!="Last" {print $1}' | sed 's/^[!*]//; s#/.*##'); do case "$id" in ol*_ksplice) if dnf config-manager --set-disabled "$id" >/dev/null 2>&1 || yum-config-manager --disable "$id" >/dev/null 2>&1; then grep -qxF "$id" "$T" || echo "$id" >> "$T"; echo "Disabled: $id"; fi;; esac; done; echo "Ksplice disabled for patching"; else echo "Ksplice not installed"; fi
```

Expected output: "Ksplice disabled for patching" or "Ksplice not installed"
On failure: continue

`uptrack` is stopped only if it was active (recorded in `/var/lib/patch-remediation/sop037-services.txt` before stopping), and only enabled `ol*_ksplice` repos are disabled (recorded in `/var/lib/patch-remediation/sop037-repos.txt`).

### Step 4: Clean metadata and verify resolution

```bash
dnf clean all 2>/dev/null || yum clean all 2>/dev/null; dnf makecache 2>/dev/null || yum makecache 2>/dev/null; echo "Cache rebuilt"
```

Expected output: "Cache rebuilt"
On failure: continue

### Step 5: Verify kernel update is possible

```bash
if command -v dnf &>/dev/null; then dnf check-update kernel* 2>&1 | tail -10; echo "Kernel update check exit: $?"; elif command -v yum &>/dev/null; then yum check-update kernel* 2>&1 | tail -10; echo "Kernel update check exit: $?"; fi
```

Expected output: Available kernel updates without conflicts
On failure: abort

## Validation

```bash
if command -v dnf &>/dev/null; then dnf check 2>&1 && echo "ORACLE LINUX KERNEL CONFIG OK"; elif command -v yum &>/dev/null; then yum check 2>&1 && echo "ORACLE LINUX KERNEL CONFIG OK"; fi
```

Expected: "ORACLE LINUX KERNEL CONFIG OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

If the patch rebooted the instance, run them once it is back online; the tracking files are in `/var/lib/patch-remediation` and survive the reboot.

### Restore Step 1: Re-enable the kernel and ksplice repos disabled in Steps 2-3

```bash
T=/var/lib/patch-remediation/sop037-repos.txt
if [ ! -e "$T" ] && [ ! -L "$T" ]; then echo "Nothing to restore: no change recorded ($T not found)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0
for id in $(sort -u "$T"); do
  if dnf config-manager --set-enabled "$id" >/dev/null 2>&1 || yum-config-manager --enable "$id" >/dev/null 2>&1; then echo "Re-enabled: $id"; else echo "WARNING: could not re-enable repo $id"; FAIL=1; fi
done
if [ "$FAIL" -eq 0 ]; then rm -f "$T"; echo "Repos restored"; else echo "NOT RESTORED: some repos not restored - $T kept for retry"; exit 1; fi
```

Expected output: "Repos restored" or "Nothing to restore"
On failure: continue

### Restore Step 2: Restart uptrack if Step 3 stopped it

```bash
S=/var/lib/patch-remediation/sop037-services.txt
if [ ! -e "$S" ] && [ ! -L "$S" ]; then echo "Nothing to restore: no change recorded ($S not found)"; exit 0; fi
if [ -L "$S" ] || [ ! -f "$S" ] || [ "$(stat -c %u "$S")" != 0 ]; then echo "NOT RESTORED: $S is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0
for u in $(sort -u "$S"); do
  if systemctl is-active --quiet "$u" 2>/dev/null; then echo "Already active: $u"
  elif systemctl start "$u" 2>/dev/null; then echo "Started: $u"
  else echo "WARNING: could not start $u"; FAIL=1; fi
done
if [ "$FAIL" -eq 0 ]; then rm -f "$S"; echo "Services restored"; else echo "NOT RESTORED: some services not restored - $S kept for retry"; exit 1; fi
```

Expected output: "Services restored" or "Nothing to restore"
On failure: continue

## Rollback

Run the steps in Restore After Patching.

## Escalation

If kernel conflicts persist:
- Determine definitively which kernel stream (UEK vs RHCK) is required for the workload
- For UEK: ensure the correct UEK version repo is enabled (ol8_UEK6 vs ol8_UEK7)
- Consider removing the unused kernel stream entirely: `dnf remove kernel-uek` or `dnf remove kernel`
- Check /etc/yum.repos.d/oracle-linux-ol*.repo for duplicate or conflicting repo definitions
- For ksplice issues: `uptrack-remove --all` to clear applied patches before standard kernel update

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-037 diagnosis 1 sha256:832cfc212d24042f`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | linux | `832cfc212d24042f` |
| step 1 | linux | `b37083571d8aacbf` |
| step 2 | linux | `00800f3777e20b69` |
| step 3 | linux | `6b1a877633a9cefa` |
| step 4 | linux | `91833d15d74b0948` |
| step 5 | linux | `bcbeb07d2e8639d3` |
| validation 1 | linux | `8ccc3638b0ad3fec` |
| restore 1 | linux | `3216a590f729ce14` |
| restore 2 | linux | `f1f5cbae42d215ec` |
