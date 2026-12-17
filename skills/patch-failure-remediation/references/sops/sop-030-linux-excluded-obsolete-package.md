# SOP-030: Resolve Obsolete/Excluded Package Blocking Patching

| Field | Value |
|-------|-------|
| ID | SOP-030 |
| Category | excluded_obsolete_package |
| Severity | Medium |
| Risk Level | Low |
| Platforms | Linux |
| Distributions | RHEL 8, RHEL 9, Oracle Linux 8, Oracle Linux 9, Amazon Linux 2, Amazon Linux 2023, SLES 15 |
| Requires Reboot | No |
| Estimated Duration | 90 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- Patch reports packages as "excluded" or "obsoleted" preventing updates
- "Package <name> is obsoleted by <name>, but obsoleting package does not provide for requirements"
- "Packages skipped: N excluded" in patch output with needed security fixes in the excluded set
- yum.conf or dnf.conf exclude= directives blocking critical patches
- "package <name> is filtered out by modular filtering" on RHEL 8/9
- "No match for argument: <package>" when package has been superseded
- versionlock plugin preventing security patches from applying

## Root Cause

Package exclusion/obsolescence blocking patches when:

- Administrator-configured exclude= lines in yum.conf/dnf.conf blocking kernel or critical packages
- versionlock plugin (/etc/yum/pluginconf.d/versionlock.list or /etc/dnf/plugins/versionlock.list) pinning vulnerable versions
- RHEL/Oracle Linux module streams causing modular filtering conflicts
- Package renamed/obsoleted between minor releases but dependency solver cannot resolve the transition
- SLES package locks (zypper locks) preventing updates
- Third-party repos providing older versions that conflict with the obsoleted package transition

## Related Failure Patterns

- SOP-001 (Dependency Conflicts) — exclusions often create dependency chains that cannot resolve
- SOP-015 (urllib3 Conflict) — versionlock is sometimes used as a workaround that later blocks patches

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Knowledge of why packages were excluded (business justification for the lock/exclude)

## Diagnosis

Check for exclusions and version locks:

```bash
grep -r "^exclude" /etc/yum.conf /etc/dnf/dnf.conf /etc/yum.repos.d/ 2>/dev/null; echo "---"; cat /etc/dnf/plugins/versionlock.list 2>/dev/null || cat /etc/yum/pluginconf.d/versionlock.list 2>/dev/null; echo "---"; dnf module list --enabled 2>/dev/null | head -10; zypper locks 2>/dev/null
```

## Remediation Steps

### Step 1: Identify excluded packages

```bash
if command -v dnf &>/dev/null; then grep -rh "^exclude" /etc/dnf/dnf.conf /etc/yum.repos.d/*.repo 2>/dev/null; dnf config-manager --dump 2>/dev/null | grep exclude; elif command -v yum &>/dev/null; then grep -rh "^exclude" /etc/yum.conf /etc/yum.repos.d/*.repo 2>/dev/null; elif command -v zypper &>/dev/null; then zypper locks 2>/dev/null; fi; echo "Exclusions identified"
```

Expected output: List of exclusions
On failure: continue

### Step 2: Check for versionlock entries

```bash
if command -v dnf &>/dev/null; then dnf versionlock list 2>&1; elif command -v yum &>/dev/null; then yum versionlock list 2>&1; fi; echo "Versionlock check done"
```

Expected output: List of locked packages or empty
On failure: continue

### Step 3: Temporarily clear versionlock for patching

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
T=/var/lib/patch-remediation/sop030-versionlock.txt; if command -v dnf >/dev/null 2>&1; then L=/etc/dnf/plugins/versionlock.list; TOOL=dnf; elif command -v yum >/dev/null 2>&1; then L=/etc/yum/pluginconf.d/versionlock.list; TOOL=yum; else L=""; TOOL=""; fi; if [ -n "$TOOL" ]; then if [ -f "$L" ] && ! grep -qxF "$L" "$T" 2>/dev/null; then cp -p "$L" "$L.bak" && echo "$L" >> "$T" || { echo "ERROR: could not back up $L - NOT clearing versionlock"; exit 1; }; fi; $TOOL versionlock clear 2>&1; echo "Versionlock cleared"; elif command -v zypper >/dev/null 2>&1; then Z=/var/lib/patch-remediation/sop030-zypp-locks.txt; if [ -f /etc/zypp/locks ] && [ ! -f "$Z" ]; then cp -p /etc/zypp/locks "$Z" || { echo "ERROR: could not back up /etc/zypp/locks - NOT clearing zypper locks"; exit 1; }; fi; zypper rl '*' 2>/dev/null; echo "Zypper locks cleared"; fi
```

Expected output: "Versionlock cleared" or "Zypper locks cleared"
On failure: continue

The original versionlock list is copied to `versionlock.list.bak` (and its path recorded in `/var/lib/patch-remediation/sop030-versionlock.txt`) only on the first run, so a retry of this step cannot overwrite the backup with the already-cleared list. On SLES the original `/etc/zypp/locks` file is copied to `/var/lib/patch-remediation/sop030-zypp-locks.txt`. Nothing is cleared if the backup cannot be written.

### Step 4: Resolve modular filtering issues (RHEL 8/9)

```bash
if command -v dnf &>/dev/null; then PROBLEM=$(dnf check-update 2>&1 | grep "modular filtering"); if [ -n "$PROBLEM" ]; then dnf module reset $(echo "$PROBLEM" | awk '{print $1}' | head -3 | tr '\n' ' ') 2>&1; echo "Module reset done"; else echo "No modular filtering issues"; fi; fi
```

Expected output: "No modular filtering issues" or "Module reset done"
On failure: continue

### Step 5: Verify updates are now available

```bash
if command -v dnf &>/dev/null; then dnf check-update --security 2>&1 | tail -10; echo "Check exit: $?"; elif command -v zypper &>/dev/null; then zypper list-patches --category security 2>&1 | tail -10; echo "Check exit: $?"; fi
```

Expected output: List of available updates
On failure: abort

## Validation

```bash
if command -v dnf &>/dev/null; then dnf check-update 2>&1; RC=$?; [ $RC -eq 100 ] && echo "UPDATES AVAILABLE - EXCLUSIONS CLEARED" || echo "UP TO DATE OR ERROR: $RC"; elif command -v zypper &>/dev/null; then zypper list-updates 2>&1 && echo "ZYPPER UPDATES OK"; fi
```

Expected: "UPDATES AVAILABLE - EXCLUSIONS CLEARED" (exit code 100 means updates available)

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Restore versionlock / zypper locks cleared in Step 3

```bash
T=/var/lib/patch-remediation/sop030-versionlock.txt; Z=/var/lib/patch-remediation/sop030-zypp-locks.txt
if [ ! -f "$T" ] && [ ! -f "$Z" ]; then echo "Nothing to restore: no SOP-030 tracking files found"; exit 0; fi
for V in "$T" "$Z"; do if [ -e "$V" ] || [ -L "$V" ]; then if [ -L "$V" ] || [ ! -f "$V" ] || [ "$(stat -c %u "$V")" != 0 ]; then echo "NOT RESTORED: $V is not a root-owned file - not trusting it; check by hand"; exit 1; fi; fi; done
FAIL=0
if [ -f "$T" ]; then
  for L in $(sort -u "$T"); do
    if [ -f "$L.bak" ]; then
      if cp -p "$L.bak" "$L"; then rm -f "$L.bak"; echo "Versionlock restored: $L"; else echo "WARNING: could not restore $L (backup kept at $L.bak)"; FAIL=1; fi
    else
      echo "WARNING: $L.bak not found - nothing to copy back for $L"
    fi
  done
  if [ "$FAIL" -eq 0 ]; then rm -f "$T"; fi
fi
if [ -f "$Z" ]; then
  if cp -p "$Z" /etc/zypp/locks; then rm -f "$Z"; echo "Zypper locks restored"; else echo "WARNING: could not restore /etc/zypp/locks (backup kept at $Z)"; FAIL=1; fi
fi
if [ "$FAIL" -eq 0 ]; then echo "Locks restored"; else echo "NOT RESTORED: locks only partially restored - tracking files kept for retry"; exit 1; fi
```

Expected output: "Locks restored" or "Nothing to restore"
On failure: continue

## Rollback

Run the steps in Restore After Patching.

## Escalation

If packages remain excluded after clearing locks:
- Check if exclude is set at the repo level in individual .repo files
- For modular filtering: `dnf module list --all` to understand available streams
- For Oracle Linux: check if ksplice or UEK repos conflict with base RHCK packages
- SLES: verify SUSEConnect module subscriptions include the necessary repos
- Consider if the exclusion was set intentionally for application compatibility — consult change history

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-030 diagnosis 1 sha256:8f73f5b93a3c87ef`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | linux | `8f73f5b93a3c87ef` |
| step 1 | linux | `e8933c2dd634bd40` |
| step 2 | linux | `0faf49403b73de03` |
| step 3 | linux | `d32ccca4bef0af27` |
| step 4 | linux | `e8d5c43f3699a43d` |
| step 5 | linux | `f474262d0f7f45e1` |
| validation 1 | linux | `b75d55368f35d2a3` |
| restore 1 | linux | `c411269393d2f4d4` |
