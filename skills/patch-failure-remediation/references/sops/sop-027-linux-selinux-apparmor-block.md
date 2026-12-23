# SOP-027: Resolve SELinux/AppArmor Blocking Package Installation

| Field | Value |
|-------|-------|
| ID | SOP-027 |
| Category | selinux_apparmor_block |
| Severity | Medium |
| Risk Level | Medium |
| Platforms | Linux |
| Distributions | RHEL 8, RHEL 9, Oracle Linux 8, Oracle Linux 9, Ubuntu 20.04, Ubuntu 22.04, Ubuntu 24.04 |
| Requires Reboot | No |
| Estimated Duration | 120 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- Patch fails with "SELinux is preventing" or "avc: denied" messages in audit log
- Package scriptlet fails due to SELinux context mismatch
- "setfiles: /etc/selinux/targeted/contexts/files/file_contexts: No such file or directory"
- AppArmor denials blocking package post-install scripts on Ubuntu
- "error: %post scriptlet failed, exit status 1" with SELinux denial in audit.log
- "restorecon: unable to set security context" during package install

## Root Cause

Security policy frameworks blocking patching when:

- SELinux in enforcing mode denies file operations during package scriptlets
- SELinux policy package is outdated relative to the packages being installed
- File contexts database is corrupt or incomplete after prior interrupted labeling
- AppArmor profiles deny operations that package post-install scripts require
- Custom SELinux policies conflict with new package file paths
- selinux-policy-targeted package itself needs updating first but cannot due to circular dependency

## Related Failure Patterns

- SOP-001 (Dependency Conflicts) — SELinux policy package conflicts with application packages
- SOP-004 (Corrupt RPM DB) — corrupt RPM DB may prevent selinux-policy from updating

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Root access available

## Diagnosis

Check current SELinux/AppArmor state and recent denials:

```bash
getenforce 2>/dev/null || aa-status 2>/dev/null | head -5; echo "---"; ausearch -m AVC -ts recent 2>/dev/null | tail -10; journalctl -u apparmor --no-pager -n 10 2>/dev/null
```

## Remediation Steps

### Step 1: Determine security framework and current state

```bash
if command -v getenforce &>/dev/null; then echo "SELinux: $(getenforce)"; sestatus 2>/dev/null | head -5; elif command -v aa-status &>/dev/null; then echo "AppArmor active"; aa-status 2>/dev/null | head -5; else echo "No MAC framework detected"; fi
```

Expected output: Security framework status
On failure: continue

### Step 2: Fix SELinux file contexts if corrupted (RPM-based systems)

```bash
if command -v restorecon &>/dev/null; then restorecon -Rv /var/lib/rpm /var/lib/dpkg /usr/lib /usr/bin 2>&1 | tail -5; echo "Contexts restored"; else echo "restorecon not available"; fi
```

Expected output: "Contexts restored"
On failure: continue

### Step 3: Update SELinux policy packages (RPM-based systems)

> Note: if SELinux is Enforcing, this step switches it to Permissive only while the policy packages update, and switches it back as soon as the update ends. The original mode is also recorded first, so Restore After Patching can put it back if the step was cut off before it could (for example by a command timeout).

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
S=/var/lib/patch-remediation/sop027-selinux.txt
if command -v setenforce &>/dev/null; then ORIG=$(getenforce); ( trap 'setenforce "$ORIG" 2>/dev/null; [ "$(getenforce)" = "$ORIG" ] && rm -f "$S"; echo "SELinux restored to: $(getenforce) (original: $ORIG)"' EXIT; if [ "$ORIG" = "Enforcing" ]; then [ -e "$S" ] || echo "$ORIG" > "$S"; setenforce 0 && echo "Temporarily permissive for policy update (was $ORIG)"; else echo "SELinux mode is $ORIG - not changing"; fi; yum update -y selinux-policy selinux-policy-targeted 2>&1 | tail -5 ); echo "SELinux mode: $(getenforce)"; else echo "SELinux not available"; fi
```

Expected output: "SELinux restored to: Enforcing"
On failure: continue

### Step 4: Fix AppArmor denial for specific profile (Debian-based systems)

> Note: this step puts only the one profile named in the denial into complain mode, and only if it is in enforce mode now. It records that profile first; the profile stays in complain mode through the patch Scan and Install, and Restore After Patching puts it back into enforce mode after the Install (whether it succeeded or failed) and straight away if remediation aborts. Profiles that were already in complain mode are never touched.

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
T=/var/lib/patch-remediation/sop027-apparmor.txt
if command -v aa-status &>/dev/null; then PROFILE=$(journalctl -k --no-pager -n 200 2>/dev/null | grep -oP 'apparmor="DENIED".*profile="\K[^"]+' | sort -u | head -1); if [ -z "$PROFILE" ]; then echo "No specific denied profile found"; elif aa-status 2>/dev/null | awk '/profiles are in enforce mode/{f=1;next} /profiles are in /{f=0} f{sub(/^[ \t]+/,"");print}' | grep -qxF -- "$PROFILE"; then touch "$T"; grep -qxF -- "$PROFILE" "$T" || echo "$PROFILE" >> "$T"; aa-complain "$PROFILE" 2>/dev/null && echo "Set complain: $PROFILE (recorded in $T)" || echo "ERROR: could not set $PROFILE to complain"; else echo "Profile $PROFILE is not in enforce mode - not changing it"; fi; else echo "AppArmor not available"; fi
```

Expected output: "Set complain: ... (recorded in ...)", "No specific denied profile found", "Profile ... is not in enforce mode - not changing it" or "AppArmor not available"
On failure: continue

### Step 5: Validate denial is resolved and system is ready for next patch cycle

```bash
if command -v setenforce &>/dev/null; then echo "SELinux: $(getenforce)"; DENIALS=$(ausearch -m AVC -ts recent 2>/dev/null | grep -c denied); echo "Recent SELinux denials: $DENIALS"; [ "$DENIALS" -eq 0 ] && echo "No active denials"; fi; if command -v aa-status &>/dev/null; then AA_DENIALS=$(journalctl -k --no-pager -n 200 2>/dev/null | grep -c 'apparmor="DENIED"'); echo "Recent AppArmor denials: $AA_DENIALS"; fi; if command -v apt-get &>/dev/null; then apt-get -s upgrade 2>&1 | tail -5; fi; if command -v dnf &>/dev/null; then dnf check-update -q 2>&1 | head -5; elif command -v yum &>/dev/null; then yum check-update -q 2>&1 | head -5; fi; if [ "${DENIALS:-0}" -eq 0 ] && [ "${AA_DENIALS:-0}" -eq 0 ]; then echo "SELINUX/APPARMOR BLOCK RESOLVED - ready for next patch cycle"; else echo "DENIALS REMAIN: SELinux=${DENIALS:-0} AppArmor=${AA_DENIALS:-0}"; fi
```

Expected output: "No active denials" and "SELINUX/APPARMOR BLOCK RESOLVED - ready for next patch cycle"
On failure: abort

## Validation

```bash
if command -v getenforce &>/dev/null; then echo "SELinux: $(getenforce)"; DENIALS=$(ausearch -m AVC -ts recent 2>/dev/null | grep -c denied); echo "Recent SELinux denials: $DENIALS"; fi; if command -v aa-status &>/dev/null; then aa-status 2>/dev/null | grep -c "enforce mode" | awk '{print "Profiles in enforce: "$1}'; AA_DENIALS=$(journalctl -k --no-pager -n 200 2>/dev/null | grep -c 'apparmor="DENIED"'); echo "Recent AppArmor denials: $AA_DENIALS"; fi; if [ "${DENIALS:-0}" -eq 0 ] && [ "${AA_DENIALS:-0}" -eq 0 ]; then echo "Security policy OK"; else echo "DENIALS REMAIN: SELinux=${DENIALS:-0} AppArmor=${AA_DENIALS:-0}"; fi
```

Expected: "Security policy OK" with no new denials

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Put the AppArmor profile changed in Step 4 back into enforce mode

```bash
T=/var/lib/patch-remediation/sop027-apparmor.txt
if [ ! -e "$T" ] && [ ! -L "$T" ]; then echo "Nothing to restore: no AppArmor profile was changed ($T not found)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0
while IFS= read -r PROFILE; do [ -n "$PROFILE" ] || continue; if aa-enforce "$PROFILE" >/dev/null 2>&1 && aa-status 2>/dev/null | awk '/profiles are in enforce mode/{f=1;next} /profiles are in /{f=0} f{sub(/^[ \t]+/,"");print}' | grep -qxF -- "$PROFILE"; then echo "Restored enforce: $PROFILE"; else echo "WARNING: could not put $PROFILE back into enforce mode"; FAIL=1; fi; done < "$T"
if [ "$FAIL" -eq 0 ]; then rm -f "$T"; echo "SOP-027 APPARMOR PROFILES RESTORED"; else echo "NOT RESTORED: some profiles not restored - $T kept for retry"; exit 1; fi
```

Expected output: "SOP-027 APPARMOR PROFILES RESTORED" or "Nothing to restore"
On failure: continue

### Restore Step 2: Make sure SELinux is back in the mode Step 3 found it in

```bash
S=/var/lib/patch-remediation/sop027-selinux.txt
if [ ! -e "$S" ] && [ ! -L "$S" ]; then echo "Nothing to restore: SELinux mode was restored by Step 3 or never changed ($S not found)"; exit 0; fi
if [ -L "$S" ] || [ ! -f "$S" ] || [ "$(stat -c %u "$S")" != 0 ]; then echo "NOT RESTORED: $S is not a root-owned file - not trusting it; check by hand"; exit 1; fi
ORIG=$(head -1 "$S"); case "$ORIG" in Enforcing|Permissive) ;; *) echo "NOT RESTORED: unexpected mode '$ORIG' in $S; check by hand"; exit 1;; esac
setenforce "$ORIG" 2>/dev/null; if [ "$(getenforce)" = "$ORIG" ]; then rm -f "$S"; echo "SOP-027 SELINUX RESTORED: $ORIG"; else echo "NOT RESTORED: SELinux is $(getenforce), was $ORIG - $S kept for retry"; exit 1; fi
```

Expected output: "SOP-027 SELINUX RESTORED: Enforcing" or "Nothing to restore"
On failure: continue

## Rollback

Run the steps in Restore After Patching. They put back only the AppArmor profile and SELinux mode this SOP changed; never run `setenforce 1` or `aa-enforce /etc/apparmor.d/*`, which would also change profiles and modes the customer chose.

## Escalation

If SELinux/AppArmor continues blocking patches:
- Generate a custom policy module: `ausearch -m AVC -ts today | audit2allow -M patch_fix && semodule -i patch_fix.pp`
- Update the SELinux policy package first: `yum update -y selinux-policy selinux-policy-targeted`
- For persistent AppArmor issues: create a local override in /etc/apparmor.d/local/
- Consider whether the security policy needs permanent adjustment for the software being patched

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-027 diagnosis 1 sha256:6ace6cf069c3a572`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | linux | `6ace6cf069c3a572` |
| step 1 | linux | `9883e0e019fd68c6` |
| step 2 | linux | `19ffd3c4920188e2` |
| step 3 | linux | `40d4153d2edf9dbf` |
| step 4 | linux | `794fa8b72b77a5ce` |
| step 5 | linux | `c27859d70e5170af` |
| validation 1 | linux | `b557619a751830a1` |
| restore 1 | linux | `f0df02b935620511` |
| restore 2 | linux | `44d523693acd8c96` |
