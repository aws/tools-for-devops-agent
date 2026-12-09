# SOP-014: Resolve Ubuntu/Debian Package Lock Issues During Patching

| Field | Value |
|-------|-------|
| ID | SOP-014 |
| Category | ubuntu_lock |
| Severity | Medium |
| Risk Level | Low |
| Platforms | Linux |
| Distributions | Ubuntu 20.04, Ubuntu 22.04, Ubuntu 24.04, Debian 11, Debian 12 |
| Requires Reboot | No |
| Estimated Duration | 90 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- Patch fails with "Could not get lock /var/lib/dpkg/lock-frontend"
- "E: Unable to acquire the dpkg frontend lock"
- "dpkg was interrupted, you must manually run 'dpkg --configure -a'"
- Unattended-upgrades holding lock during patch window
- "another process has locked the administration directory"
- "Waiting for cache lock: Could not get lock /var/lib/apt/lists/lock"
- SSM Patch Manager times out waiting for apt lock release
- "E: dpkg was interrupted, you must manually run 'dpkg --configure -a' to correct the problem"

## Root Cause

Ubuntu/Debian package lock issues caused by:

- unattended-upgrades service running concurrently with SSM patch operation — this is the most common cause; unattended-upgrades has its own schedule that often overlaps with maintenance windows
- apt-daily.timer triggered during patching window (runs twice daily by default)
- Previous dpkg operation interrupted leaving lock files and dpkg in an inconsistent state
- Zombie apt/dpkg processes holding locks after parent process crashed
- Snap auto-refresh (snapd.refresh.timer) running during patch operation and blocking dpkg
- Cloud-init running apt operations on instance start that overlap with immediate patch requests
- Ubuntu Pro/ESM services refreshing in the background

## Related Failure Patterns

- SOP-012 (RPB Race Condition) — RPM-based equivalent of this problem
- SOP-001 (Dependency Conflicts) — interrupted dpkg state can lead to broken dependencies

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Root access available via SSM

## Diagnosis

Determine what holds the lock and for how long:

```bash
lsof /var/lib/dpkg/lock-frontend 2>/dev/null; ps aux | grep -E 'apt|dpkg|unattended' | grep -v grep; stat /var/lib/dpkg/lock-frontend 2>/dev/null | grep Modify
```

Check unattended-upgrades state:

```bash
cat /var/log/unattended-upgrades/unattended-upgrades.log 2>/dev/null | tail -10
```

## Remediation Steps

### Step 1: Identify processes holding package locks

```bash
fuser /var/lib/dpkg/lock-frontend /var/lib/apt/lists/lock /var/cache/apt/archives/lock 2>/dev/null; lsof /var/lib/dpkg/lock-frontend 2>/dev/null; echo "Lock holders identified"
```

Expected output: PIDs of lock holders or empty
On failure: continue

### Step 2: Wait for and terminate lock-holding processes

```bash
PIDS=$(fuser /var/lib/dpkg/lock-frontend 2>/dev/null); if [ -n "$PIDS" ]; then echo "Waiting 30s for processes: $PIDS"; sleep 30; PIDS=$(fuser /var/lib/dpkg/lock-frontend 2>/dev/null); if [ -n "$PIDS" ]; then kill -15 $PIDS 2>/dev/null; sleep 5; kill -9 $PIDS 2>/dev/null; echo "Processes killed"; fi; else echo "No lock holders"; fi
```

Expected output: "No lock holders" or "Processes killed"
On failure: continue

We wait 30 seconds first because unattended-upgrades may be in the middle of a transaction that should complete rather than be killed mid-write.

### Step 3: Remove stale lock files

```bash
rm -f /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock /var/cache/apt/archives/lock /var/lib/apt/lists/lock 2>/dev/null; echo "Lock files removed"
```

Expected output: "Lock files removed"
On failure: continue

### Step 4: Fix interrupted dpkg state

```bash
dpkg --configure -a 2>&1; echo "DPKG configure exit: $?"
```

Expected output: "DPKG configure exit: 0"
On failure: abort

### Step 5: Disable unattended-upgrades temporarily and stop apt timers

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
T=/var/lib/patch-remediation/sop014-services.txt; touch "$T"; for u in unattended-upgrades apt-daily.timer apt-daily-upgrade.timer snapd.refresh.timer; do if systemctl is-active --quiet "$u" 2>/dev/null; then grep -qxF "$u" "$T" || echo "$u" >> "$T"; systemctl stop "$u" 2>/dev/null && echo "Stopped: $u (recorded in $T)"; fi; done; echo "Auto-update services stopped"
```

Expected output: "Auto-update services stopped"
On failure: continue

Only units that were active are stopped. Each one is recorded in `/var/lib/patch-remediation/sop014-services.txt` before it is stopped. They stay stopped through the patch Scan and Install, and Restore After Patching restarts exactly those units afterwards (or straight away if remediation aborts).

### Step 6: Verify package manager is usable

```bash
apt-get update -qq 2>&1; echo "APT_EXIT:$?"
```

Expected output: "APT_EXIT:0"
On failure: abort

## Validation

```bash
apt-get check 2>&1 && apt-get -s upgrade 2>&1 | tail -3 && echo "APT OK"
```

Expected: "APT OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Restart the auto-update services and timers stopped in Step 5

```bash
T=/var/lib/patch-remediation/sop014-services.txt
if [ ! -e "$T" ] && [ ! -L "$T" ]; then echo "Nothing to restore: no change recorded ($T not found)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0
for u in $(sort -u "$T"); do
  if systemctl is-active --quiet "$u" 2>/dev/null; then echo "Already active: $u"
  elif systemctl start "$u" 2>/dev/null; then echo "Started: $u"
  else echo "WARNING: could not start $u"; FAIL=1; fi
done
if [ "$FAIL" -eq 0 ]; then rm -f "$T"; echo "Auto-update services restored"; else echo "NOT RESTORED: some services not restored - $T kept for retry"; exit 1; fi
```

Expected output: "Auto-update services restored" or "Nothing to restore"
On failure: continue

These services are deliberately left stopped until the patch has finished, so that unattended-upgrades and the apt timers cannot take the dpkg lock again during the patch Install.

## Rollback

Run the steps in Restore After Patching.

## Prevention

To prevent lock contention from recurring:
- Configure unattended-upgrades to not run during SSM maintenance windows by adding `Unattended-Upgrade::Allowed-Days` or scheduling maintenance windows outside the apt-daily timer schedule
- Set `APT::Periodic::Unattended-Upgrade "0"` in /etc/apt/apt.conf.d/20auto-upgrades if SSM fully manages patching
- Adjust apt-daily.timer to run at non-conflicting times: `systemctl edit apt-daily.timer`

## Escalation

If dpkg remains in a broken state after `dpkg --configure -a`:
- Try `apt-get install -f` to fix broken dependencies
- Check /var/log/dpkg.log for what was being installed when the interruption occurred
- For severely broken dpkg state: `mv /var/lib/dpkg/info /var/lib/dpkg/info.bak && mkdir /var/lib/dpkg/info && apt-get -f install && mv /var/lib/dpkg/info.bak/* /var/lib/dpkg/info/`

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-014 diagnosis 1 sha256:27135cfd0aecfb3b`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | linux | `27135cfd0aecfb3b` |
| diagnosis 2 | linux | `0e1c2900295f4fcb` |
| step 1 | linux | `da4def1ee0454c31` |
| step 2 | linux | `8a4cc5ae8299d9fb` |
| step 3 | linux | `e46864ec958d07d4` |
| step 4 | linux | `aed0ab15ae480d25` |
| step 5 | linux | `0e69909b459fb11a` |
| step 6 | linux | `c8ad2e5dfaec3d99` |
| validation 1 | linux | `baf8c4f54e31fb51` |
| restore 1 | linux | `6e484290b5ad56d7` |
