# SOP-049: Resolve Package Manager Plugin Errors Blocking Patching

| Field | Value |
|-------|-------|
| ID | SOP-049 |
| Category | package_manager_plugin_error |
| Severity | Medium |
| Risk Level | Low |
| Platforms | Linux |
| Distributions | RHEL 8, RHEL 9, Oracle Linux 8, Oracle Linux 9, Amazon Linux 2, Amazon Linux 2023, Ubuntu 20.04, Ubuntu 22.04, Ubuntu 24.04 |
| Requires Reboot | No |
| Estimated Duration | 90 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- "Plugin error: Could not load plugin" at yum/dnf startup
- "subscription-manager plugin threw exception" blocking transactions
- "Error: Loading plugins: product-id, subscription-manager"
- "ImportError: No module named 'dnf_plugin_*'"
- "Could not import Python module 'subscription_manager'"
- APT hook errors: "E: Problem executing scripts APT::Update::Post-Invoke-Success"
- "Error: Failed to initialize RHSM plugin" preventing any dnf operation
- "zypper: plugin 'zypp-plugin-spacewalk' failed" on SUSE

## Root Cause

Package manager plugin errors when:

- subscription-manager Python module corrupted or incompatible with current Python version
- Plugin Python dependencies removed during a previous partial update
- product-id plugin fails when certificate directory is empty or corrupt
- APT post-invoke hooks reference scripts that no longer exist or have syntax errors
- Unattended-upgrades hook misconfigured
- Amazon Linux extras plugin throws exception blocking all DNF operations
- Plugin config in /etc/dnf/plugins/ or /etc/yum/pluginconf.d/ has invalid syntax
- SELinux denying plugin file access

## Related Failure Patterns

- SOP-010 (Python Missing) — Python issues break Python-based plugins
- SOP-029 (Scriptlet Failure) — plugin failures are similar to scriptlet failures
- SOP-027 (SELinux Block) — SELinux can deny plugin file access

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)

## Diagnosis

Identify the failing plugin:

```bash
dnf --verbose repolist 2>&1 | grep -iE "error|exception|cannot|failed" | head -10; echo "---"; ls /etc/dnf/plugins/ 2>/dev/null || ls /etc/yum/pluginconf.d/ 2>/dev/null; echo "---"; cat /etc/apt/apt.conf.d/*hook* 2>/dev/null | head -10
```

## Remediation Steps

### Step 1: Identify the problematic plugin

```bash
if command -v dnf &>/dev/null; then DNF_OUT=$(dnf repolist 2>&1); echo "$DNF_OUT" | grep -iE "error|exception|plugin|cannot load" | head -10; PROBLEM_PLUGIN=$(echo "$DNF_OUT" | grep -oP "plugin[: ]+\K\w+" | head -1); echo "Problem plugin: ${PROBLEM_PLUGIN:-unknown}"; elif command -v apt-get &>/dev/null; then apt-get update 2>&1 | grep -i "hook\|script\|error" | head -10; fi; echo "Plugin check done"
```

Expected output: Problematic plugin identified
On failure: continue

### Step 2: Disable problematic plugin (RPM-based)

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
if command -v dnf &>/dev/null; then PLUGIN_TRACK=/var/lib/patch-remediation/sop049-plugins.txt; touch "$PLUGIN_TRACK"; if dnf repolist 2>&1 | grep -qi "error\|exception"; then for plugin_conf in /etc/dnf/plugins/*.conf; do PNAME=$(basename "$plugin_conf" .conf); grep -qE '^enabled[[:space:]]*=[[:space:]]*1[[:space:]]*$' "$plugin_conf" || continue; if ! dnf --disableplugin="$PNAME" repolist 2>&1 | grep -qi "error\|exception"; then echo "Disabling broken plugin: $PNAME"; grep -qxF "$plugin_conf" "$PLUGIN_TRACK" || echo "$plugin_conf" >> "$PLUGIN_TRACK"; sed -i -E 's/^(enabled[[:space:]]*=[[:space:]]*)1([[:space:]]*)$/\10\2/' "$plugin_conf"; fi; done 2>/dev/null; else echo "dnf repolist shows no errors - leaving all plugins as they are"; fi; dnf repolist 2>&1 | grep -qi "error" && echo "Still errors" || echo "Plugin errors resolved"; fi
```

Expected output: "Plugin errors resolved"
On failure: continue

Plugins are disabled only when `dnf repolist` is currently failing, and only plugin confs that are currently `enabled=1` are considered, so a plugin the customer had already disabled is never recorded. Each plugin conf changed is recorded in `/var/lib/patch-remediation/sop049-plugins.txt` (appended, not truncated, on a re-run) before its `enabled` value is flipped from 1 to 0.

### Step 3: Fix subscription-manager plugin specifically

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
if rpm -q subscription-manager &>/dev/null; then dnf reinstall -y subscription-manager python3-subscription-manager-rhsm 2>&1 | tail -3; echo "subscription-manager reinstalled"; elif [ -f /etc/dnf/plugins/subscription-manager.conf ]; then C=/etc/dnf/plugins/subscription-manager.conf; if grep -qE '^enabled[[:space:]]*=[[:space:]]*1[[:space:]]*$' "$C"; then grep -qxF "$C" /var/lib/patch-remediation/sop049-plugins.txt 2>/dev/null || echo "$C" >> /var/lib/patch-remediation/sop049-plugins.txt; sed -i -E 's/^(enabled[[:space:]]*=[[:space:]]*)1([[:space:]]*)$/\10\2/' "$C"; fi; echo "subscription-manager plugin disabled (not installed)"; else echo "subscription-manager not applicable"; fi
```

Expected output: Plugin status
On failure: continue

The subscription-manager plugin conf is changed (and recorded in `/var/lib/patch-remediation/sop049-plugins.txt`) only if it was `enabled=1`. Reinstalling subscription-manager is a repair, not a temporary change, and is not undone.

### Step 4: Fix APT hook errors (Debian-based)

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
if command -v apt-get &>/dev/null; then HOOK_TRACK=/var/lib/patch-remediation/sop049-hooks.txt; touch "$HOOK_TRACK"; UPD_ERR=$(apt-get update 2>&1); if echo "$UPD_ERR" | grep -qiE "Problem executing scripts|Post-Invoke|Pre-Invoke|sub-process.*returned an error"; then echo "apt-get update is failing on a Post/Pre-Invoke hook - disabling hook scripts to unblock (recorded for Restore After Patching):"; for hook in $(find /etc/apt/apt.conf.d/ -type f -not -name "*.disabled" -exec grep -l "Post-Invoke\|Pre-Invoke" {} \; 2>/dev/null); do mv "$hook" "${hook}.disabled" && { grep -qxF "$hook" "$HOOK_TRACK" || echo "$hook" >> "$HOOK_TRACK"; } && echo "  disabled: $hook"; done; echo "Re-testing:"; apt-get update 2>&1 | tail -3; else echo "apt-get update succeeded - APT hooks are not the problem; leaving them intact (do NOT syntax-check/disable working hooks like unattended-upgrades or needrestart)"; fi; else echo "Not Debian-based"; fi
```

Expected output: "APT hooks checked"
On failure: continue

Each hook file renamed to `.disabled` is recorded in `/var/lib/patch-remediation/sop049-hooks.txt` (appended, not truncated, on a re-run). Files already ending in `.disabled` are skipped. The plugins and hooks stay disabled through the patch Scan and Install.

### Step 5: Verify package manager works without plugin errors

```bash
if command -v dnf &>/dev/null; then dnf repolist 2>&1 | grep -ic "error\|exception" | awk '{if ($1==0) print "DNF PLUGINS OK"; else print "PLUGIN ERRORS REMAIN"}'; elif command -v apt-get &>/dev/null; then apt-get update 2>&1 | grep -ic "error\|hook" | awk '{if ($1==0) print "APT HOOKS OK"; else print "HOOK ERRORS REMAIN"}'; fi
```

Expected output: "DNF PLUGINS OK" or "APT HOOKS OK"
On failure: abort

## Validation

```bash
if command -v dnf &>/dev/null; then dnf check-update -q 2>&1 | head -1; echo "Exit: $?"; dnf repolist 2>&1 | grep -qi "error" && echo "STILL BROKEN" || echo "PLUGINS OK"; elif command -v apt-get &>/dev/null; then apt-get update -qq 2>&1 && echo "PLUGINS OK" || echo "STILL BROKEN"; fi
```

Expected: "PLUGINS OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Re-enable the plugins disabled in Steps 2-3

```bash
T=/var/lib/patch-remediation/sop049-plugins.txt
if [ ! -e "$T" ] && [ ! -L "$T" ]; then echo "Nothing to restore: no change recorded ($T not found)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0
for conf in $(sort -u "$T"); do
  if [ ! -f "$conf" ]; then echo "WARNING: $conf no longer exists - nothing to re-enable"; continue; fi
  if grep -qE '^enabled[[:space:]]*=[[:space:]]*0[[:space:]]*$' "$conf"; then
    if sed -i -E 's/^(enabled[[:space:]]*=[[:space:]]*)0([[:space:]]*)$/\11\2/' "$conf"; then echo "Plugin re-enabled: $conf"; else echo "WARNING: could not re-enable $conf"; FAIL=1; fi
  else echo "Already enabled: $conf"; fi
done
if [ "$FAIL" -eq 0 ]; then rm -f "$T"; echo "Plugins restored"; else echo "NOT RESTORED: some plugins not restored - $T kept for retry"; exit 1; fi
```

Expected output: "Plugins restored" or "Nothing to restore"
On failure: continue

### Restore Step 2: Re-enable the APT hooks disabled in Step 4

```bash
T=/var/lib/patch-remediation/sop049-hooks.txt
if [ ! -e "$T" ] && [ ! -L "$T" ]; then echo "Nothing to restore: no change recorded ($T not found)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0
for hook in $(sort -u "$T"); do
  if [ -f "${hook}.disabled" ] && [ ! -e "$hook" ]; then
    if mv "${hook}.disabled" "$hook"; then echo "Hook re-enabled: $hook"; else echo "WARNING: could not re-enable $hook"; FAIL=1; fi
  elif [ -f "$hook" ]; then echo "Already enabled: $hook"
  else echo "WARNING: neither $hook nor ${hook}.disabled exists - nothing to restore"; fi
done
if [ "$FAIL" -eq 0 ]; then rm -f "$T"; echo "Hooks restored"; else echo "NOT RESTORED: some hooks not restored - $T kept for retry"; exit 1; fi
```

Expected output: "Hooks restored" or "Nothing to restore"
On failure: continue

## Rollback

Run the steps in Restore After Patching.

## Escalation

If plugin errors persist:
- Remove and reinstall the plugin package: `dnf remove <plugin-package> && dnf install <plugin-package>`
- For subscription-manager on non-RHSM systems: permanently disable with `enabled=0` in the conf
- For Amazon Linux extras plugin: `dnf reinstall amazon-linux-extras`
- Check Python path: `python3 -c "import dnf"` to verify Python/DNF integration
- For APT: `apt-get -o APT::Update::Post-Invoke-Success="" update` to bypass hooks temporarily

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-049 diagnosis 1 sha256:d550711ba2533126`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | linux | `d550711ba2533126` |
| step 1 | linux | `3dc8b0126fe1c7f1` |
| step 2 | linux | `0ac1fca141c28e21` |
| step 3 | linux | `915f3c327bc553bd` |
| step 4 | linux | `41cf971f86975107` |
| step 5 | linux | `e4617b67bcb6dc43` |
| validation 1 | linux | `9a137d045b3c5c12` |
| restore 1 | linux | `565bb16c370b5564` |
| restore 2 | linux | `6d1ff3667f8fc4b6` |
