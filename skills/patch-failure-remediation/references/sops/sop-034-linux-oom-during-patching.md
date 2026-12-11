# SOP-034: Resolve Insufficient Memory (OOM) During Patching

| Field | Value |
|-------|-------|
| ID | SOP-034 |
| Category | oom_during_patching |
| Severity | High |
| Risk Level | Medium |
| Platforms | Linux |
| Distributions | RHEL 8, RHEL 9, Oracle Linux 8, Oracle Linux 9, Ubuntu 20.04, Ubuntu 22.04, Ubuntu 24.04, SLES 15, Amazon Linux 2, Amazon Linux 2023 |
| Requires Reboot | No |
| Estimated Duration | 120 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- Package manager process killed mid-transaction (yum/dnf/apt/zypper disappears)
- "Cannot allocate memory" errors in patch output
- dmesg shows "Out of memory: Kill process" targeting yum/dnf/dpkg/apt
- Patch exits with signal 9 (SIGKILL) with no error message
- Transaction starts but instance becomes unresponsive during download/install phase
- SSM agent reports command timed out while package manager was OOM-killed
- "mmap() failed" errors during RPM database operations

## Root Cause

OOM conditions during patching when:

- Instance type has insufficient RAM for the number of packages being updated simultaneously
- Large transaction set (50+ packages) requires more memory than available for dependency resolution
- DNF/YUM metadata loading consumes excessive memory on systems with many repos
- Applications consuming most of available RAM leave insufficient for package manager
- No swap configured on the instance
- Memory leak in long-running applications combined with patch operation memory needs
- t2/t3 instances with CPU credits exhausted causing swap thrashing

## Related Failure Patterns

- SOP-032 (Incomplete Transaction) — OOM kills cause interrupted transactions
- SOP-004 (Corrupt RPM DB) — OOM during DB write corrupts the database

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Root access available

## Diagnosis

Check memory state and OOM history:

```bash
free -h; echo "---"; dmesg -T 2>/dev/null | grep -i "out of memory\|oom\|killed process" | tail -10; echo "---"; cat /proc/meminfo | grep -E "MemTotal|MemAvailable|SwapTotal|SwapFree"
```

## Remediation Steps

### Step 1: Check current memory availability

```bash
free -m | awk '/Mem:/{printf "Total: %dMB, Available: %dMB, Used%%: %d%%\n", $2, $7, ($3/$2)*100}'; echo "---"; swapon -s 2>/dev/null || echo "No swap"
```

Expected output: Memory statistics
On failure: continue

### Step 2: Free memory by clearing caches

```bash
sync; echo 3 > /proc/sys/vm/drop_caches; free -m | awk '/Mem:/{printf "After cache drop - Available: %dMB\n", $7}'
```

Expected output: Available memory after cache drop
On failure: continue

### Step 3: Create temporary swap if none exists and memory is low

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
T=/var/lib/patch-remediation/sop034-swapfile.txt; AVAIL=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); SWAP=$(awk '/SwapTotal/{print int($2/1024)}' /proc/meminfo); if [ "$AVAIL" -lt 512 ] && [ "$SWAP" -lt 100 ]; then if [ -e /var/swapfile ] && ! grep -qxF /var/swapfile "$T" 2>/dev/null; then echo "Swap creation skipped: /var/swapfile already exists and was not created by this SOP - not overwriting it"; else grep -qxF /var/swapfile "$T" 2>/dev/null || echo /var/swapfile >> "$T"; dd if=/dev/zero of=/var/swapfile bs=1M count=1024 2>/dev/null && chmod 600 /var/swapfile && mkswap /var/swapfile >/dev/null 2>&1 && swapon /var/swapfile 2>&1 && echo "Swap created: 1GB (recorded in $T)" || echo "Swap creation failed"; fi; else echo "Sufficient memory ($AVAIL MB) or swap already exists ($SWAP MB)"; fi
```

Expected output: "Swap created: 1GB" or "Sufficient memory"
On failure: continue

The swapfile path is recorded in `/var/lib/patch-remediation/sop034-swapfile.txt` only when this step creates it, so Restore After Patching never removes a swapfile the instance already had. An existing `/var/swapfile` that this SOP did not create is left untouched.

### Step 4: Stop non-essential services temporarily

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
T=/var/lib/patch-remediation/sop034-services.txt; touch "$T"; FREED=0; for svc in prometheus grafana-server elasticsearch splunkd; do if systemctl is-active --quiet $svc 2>/dev/null; then grep -qxF "$svc" "$T" || echo "$svc" >> "$T"; systemctl stop $svc 2>/dev/null && FREED=$((FREED+1)); fi; done; echo "Stopped $FREED non-essential services (recorded in $T)"; free -m | awk '/Mem:/{printf "Available now: %dMB\n", $7}'
```

Expected output: Services stopped and available memory
On failure: continue

Only services that were active are stopped. Each one is recorded in `/var/lib/patch-remediation/sop034-services.txt` before it is stopped, so Restore After Patching restarts exactly those. The services stay stopped through the patch Scan and Install.

### Step 5: Verify sufficient memory for patching (need at least 256MB free)

```bash
AVAIL=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); if [ "$AVAIL" -ge 256 ]; then echo "MEMORY OK: ${AVAIL}MB available"; else echo "MEMORY INSUFFICIENT: ${AVAIL}MB available (need 256MB)"; exit 1; fi
```

Expected output: "MEMORY OK"
On failure: abort

## Validation

```bash
AVAIL=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); echo "Available: ${AVAIL}MB"; [ "$AVAIL" -ge 256 ] && echo "MEMORY SUFFICIENT FOR PATCHING" || echo "STILL LOW"
```

Expected: "MEMORY SUFFICIENT FOR PATCHING"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Remove the temporary swapfile created in Step 3

```bash
T=/var/lib/patch-remediation/sop034-swapfile.txt
if [ ! -e "$T" ] && [ ! -L "$T" ]; then echo "Nothing to restore: no change recorded ($T not found; this SOP created no swapfile)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0
for F in $(sort -u "$T"); do
  if awk -v f="$F" '$1==f{found=1} END{exit !found}' /proc/swaps; then
    if swapoff "$F"; then echo "Swap deactivated: $F"; else echo "WARNING: swapoff $F failed (likely not enough free memory) - leaving it in place"; FAIL=1; continue; fi
  fi
  rm -f "$F" && echo "Temporary swap removed: $F"
done
if [ "$FAIL" -eq 0 ]; then rm -f "$T"; echo "Swap restored"; else echo "NOT RESTORED: swap not fully removed - $T kept for retry"; exit 1; fi
```

Expected output: "Swap restored" or "Nothing to restore"
On failure: continue

### Restore Step 2: Restart the services stopped in Step 4

```bash
T=/var/lib/patch-remediation/sop034-services.txt
if [ ! -e "$T" ] && [ ! -L "$T" ]; then echo "Nothing to restore: no change recorded ($T not found)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0
for u in $(sort -u "$T"); do
  if systemctl is-active --quiet "$u" 2>/dev/null; then echo "Already active: $u"
  elif systemctl start "$u" 2>/dev/null; then echo "Started: $u"
  else echo "WARNING: could not start $u"; FAIL=1; fi
done
if [ "$FAIL" -eq 0 ]; then rm -f "$T"; echo "Services restored"; else echo "NOT RESTORED: some services not restored - $T kept for retry"; exit 1; fi
```

Expected output: "Services restored" or "Nothing to restore"
On failure: continue

The swapfile is removed before the services are restarted so that `swapoff` runs while the most memory is free.

## Rollback

Run the steps in Restore After Patching.

## Escalation

If memory cannot be freed sufficiently:
- Consider upgrading to a larger instance type before the next maintenance window
- Split the patch operation into smaller batches (fewer packages per transaction)
- For DNF: set `max_parallel_downloads=1` in /etc/dnf/dnf.conf to reduce memory usage
- Add persistent swap: create and enable a swap file in /etc/fstab
- Investigate which application is consuming excessive memory and whether it can be scheduled around the maintenance window

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-034 diagnosis 1 sha256:dc4566cea85c1832`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | linux | `dc4566cea85c1832` |
| step 1 | linux | `ca1818d3df838f64` |
| step 2 | linux | `401c3e8fa4104b40` |
| step 3 | linux | `363f12dfc2aabc50` |
| step 4 | linux | `bae4d15a6e13217c` |
| step 5 | linux | `618d90b451b5f3c3` |
| validation 1 | linux | `0e4d336d46244b23` |
| restore 1 | linux | `5e94d5a30ef505c9` |
| restore 2 | linux | `a9cbcd90f657235c` |
