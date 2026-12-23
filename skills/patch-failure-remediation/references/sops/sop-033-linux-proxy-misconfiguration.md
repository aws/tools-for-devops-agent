# SOP-033: Resolve Proxy Misconfiguration Blocking Package Manager

| Field | Value |
|-------|-------|
| ID | SOP-033 |
| Category | proxy_misconfiguration |
| Severity | Medium |
| Risk Level | Low |
| Platforms | Linux |
| Distributions | RHEL 8, RHEL 9, Oracle Linux 8, Oracle Linux 9, Ubuntu 20.04, Ubuntu 22.04, Ubuntu 24.04, SLES 15, Amazon Linux 2, Amazon Linux 2023 |
| Requires Reboot | No |
| Estimated Duration | 90 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- "Cannot retrieve repository metadata" with proxy-related error
- "407 Proxy Authentication Required" in yum/dnf/apt output
- "Connection refused" to port 3128/8080 (typical proxy ports)
- Package manager works when proxy env variables are unset but not when set
- "Could not connect to proxy" or "Proxy CONNECT aborted"
- apt fails with "407 Proxy Authentication Required" while curl works
- "The proxy server received an invalid response from an upstream server"
- Packages download partially then fail (proxy buffering/timeout issues)

## Root Cause

Proxy misconfiguration blocking package operations when:

- Proxy server address changed or decommissioned but package manager config still references old proxy
- Proxy credentials expired or rotated
- http_proxy/https_proxy environment variables set globally but proxy only supports HTTP (not HTTPS)
- Package manager has its own proxy config separate from environment variables
- no_proxy not set for AWS metadata endpoints (169.254.169.254) or internal repos
- Squid/corporate proxy denies access to specific repository domains
- Proxy certificate not trusted by the system CA bundle
- Instance moved from private subnet (needs proxy) to public subnet (should not use proxy) or vice versa

## Related Failure Patterns

- SOP-003 (Network Unreachable) — proxy issues are a common subset of connectivity failures
- SOP-031 (Expired Certificates) — proxy SSL interception can cause certificate issues

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Knowledge of network topology (does instance require a proxy to reach internet?)

## Diagnosis

Check proxy configuration across all locations:

```bash
echo "=== Environment ==="; env | grep -i proxy; echo "=== /etc/environment ==="; cat /etc/environment 2>/dev/null | grep -i proxy; echo "=== YUM/DNF ==="; grep -i proxy /etc/yum.conf /etc/dnf/dnf.conf 2>/dev/null; echo "=== APT ==="; cat /etc/apt/apt.conf.d/*proxy* 2>/dev/null; grep -ri proxy /etc/apt/apt.conf 2>/dev/null; echo "=== Zypper ==="; grep -i proxy /etc/sysconfig/proxy 2>/dev/null
```

## Remediation Steps

### Step 1: Identify current proxy configuration

```bash
echo "ENV:"; env | grep -i proxy || echo "  (none)"; echo "YUM/DNF:"; grep -ih "^proxy" /etc/yum.conf /etc/dnf/dnf.conf 2>/dev/null || echo "  (none)"; echo "APT:"; grep -rih "proxy" /etc/apt/apt.conf /etc/apt/apt.conf.d/ 2>/dev/null || echo "  (none)"; echo "SUSE:"; grep -i "PROXY_ENABLED" /etc/sysconfig/proxy 2>/dev/null || echo "  (none)"; echo "Config identified"
```

Expected output: Proxy configuration from all sources
On failure: continue

### Step 2: Test connectivity with and without proxy

```bash
TOKEN=$(curl -s --noproxy '*' --connect-timeout 2 --max-time 5 -X PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 60" 2>/dev/null); REGION=$(curl -s --noproxy '*' --connect-timeout 2 --max-time 5 -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/placement/region 2>/dev/null); if [ -n "$REGION" ]; then PROBE_HOST="amazonlinux.${REGION}.amazonaws.com"; else PROBE_HOST="cdn.amazonlinux.com"; echo "NOTE: region unavailable from IMDS (plausible when a proxy is intercepting or blocking traffic to the metadata endpoint) - falling back to region-agnostic probe $PROBE_HOST; continuing (do NOT abort - this is the proxy SOP)"; fi; echo "=== Direct ==="; curl -sf --noproxy '*' --connect-timeout 5 https://${PROBE_HOST}/ >/dev/null && echo "Direct: OK" || echo "Direct: FAILED"; echo "=== Via proxy ==="; curl -sf --connect-timeout 5 https://${PROBE_HOST}/ >/dev/null && echo "Proxy: OK" || echo "Proxy: FAILED"
```

Expected output: Connectivity status
On failure: continue

### Step 3: Fix proxy configuration for package manager (RPM-based)

> Note: a package manager proxy can be a required egress control (for example, to inspect or log outbound traffic). This step bypasses it only for the patch window, and only if direct access works. It records the lines it comments out, and Restore After Patching re-enables exactly those after the patch Install (whether it succeeded or failed) and straight away if remediation aborts. Lines that were already commented out are never touched.

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
T=/var/lib/patch-remediation/sop033-pkgproxy.txt; touch "$T"
TOKEN=$(curl -s --noproxy '*' --connect-timeout 2 --max-time 5 -X PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 60" 2>/dev/null); REGION=$(curl -s --noproxy '*' --connect-timeout 2 --max-time 5 -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/placement/region 2>/dev/null); if [ -n "$REGION" ]; then PROBE_HOST="amazonlinux.${REGION}.amazonaws.com"; else PROBE_HOST="cdn.amazonlinux.com"; echo "NOTE: region unavailable from IMDS (plausible when a proxy is intercepting or blocking traffic to the metadata endpoint) - falling back to region-agnostic probe $PROBE_HOST; continuing (do NOT abort - this is the proxy SOP)"; fi; if grep -q "^proxy=" /etc/dnf/dnf.conf 2>/dev/null || grep -q "^proxy=" /etc/yum.conf 2>/dev/null; then CONF=$(test -f /etc/dnf/dnf.conf && echo /etc/dnf/dnf.conf || echo /etc/yum.conf); PROXY_LINE=$(grep "^proxy=" "$CONF"); echo "Current proxy: $PROXY_LINE"; if curl -sf --noproxy '*' --connect-timeout 5 https://${PROBE_HOST}/ >/dev/null 2>&1; then for N in $(grep -n "^proxy=" "$CONF" | cut -d: -f1); do grep -qxF "$CONF $N" "$T" || echo "$CONF $N" >> "$T"; done; sed -i 's/^proxy=/#proxy=/' "$CONF"; echo "Proxy disabled for the patch window (direct works; recorded in $T)"; else echo "Direct access failed - proxy may still be needed"; fi; else echo "No package manager proxy configured"; fi
```

Expected output: "Proxy disabled for the patch window (...)", "Direct access failed - proxy may still be needed" or "No package manager proxy configured"
On failure: continue

### Step 4: Fix proxy configuration for APT (Debian-based)

> Note: as in Step 3, the APT proxy files are moved aside only for the patch window. Each move is recorded, and Restore After Patching moves exactly those files back.

```bash
install -d -m 0700 -o root -g root /var/lib/patch-remediation || exit 1
T=/var/lib/patch-remediation/sop033-apt.txt
if [ -d /etc/apt/apt.conf.d ]; then if curl -sf --noproxy '*' --connect-timeout 5 https://archive.ubuntu.com/ >/dev/null 2>&1; then TS=$(date +%Y%m%d%H%M%S); for f in /etc/apt/apt.conf.d/90proxy /etc/apt/apt.conf.d/95proxy; do [ -f "$f" ] && echo "$f ${f}.${TS}.bak" >> "$T" && mv "$f" "${f}.${TS}.bak" && echo "Moved aside: ${f}.${TS}.bak (recorded in $T)"; done; echo "APT proxy removed for the patch window (direct works)"; else echo "Direct access failed - checking proxy validity"; fi; else echo "Not Debian-based"; fi
```

Expected output: "APT proxy removed for the patch window (direct works)", "Direct access failed - checking proxy validity" or "Not Debian-based"
On failure: continue

### Step 5: Ensure no_proxy includes AWS metadata endpoints

```bash
if env | grep -qi proxy; then CURRENT_NO=$(echo $no_proxy); if ! echo "$CURRENT_NO" | grep -q "169.254.169.254"; then export no_proxy="${CURRENT_NO:+$CURRENT_NO,}169.254.169.254,169.254.170.2"; echo "no_proxy updated: $no_proxy"; else echo "no_proxy already includes metadata"; fi; else echo "No proxy env set"; fi
```

Expected output: no_proxy status
On failure: continue

### Step 6: Verify package manager can reach repositories

```bash
if command -v dnf &>/dev/null; then dnf makecache 2>&1 | tail -3; echo "Exit: ${PIPESTATUS[0]}"; elif command -v yum &>/dev/null; then yum makecache 2>&1 | tail -3; echo "Exit: ${PIPESTATUS[0]}"; elif command -v apt-get &>/dev/null; then apt-get update 2>&1 | tail -5; echo "Exit: ${PIPESTATUS[0]}"; elif command -v zypper &>/dev/null; then zypper refresh 2>&1 | tail -3; echo "Exit: ${PIPESTATUS[0]}"; fi
```

Expected output: "Exit: 0"
On failure: abort

## Validation

```bash
if command -v dnf &>/dev/null; then dnf repolist 2>&1 && echo "PROXY CONFIG OK"; elif command -v apt-get &>/dev/null; then apt-get update -qq 2>&1 && echo "PROXY CONFIG OK"; elif command -v zypper &>/dev/null; then zypper refresh 2>&1 && echo "PROXY CONFIG OK"; fi
```

Expected: "PROXY CONFIG OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Re-enable the package manager proxy lines commented out in Step 3

```bash
T=/var/lib/patch-remediation/sop033-pkgproxy.txt
if [ ! -s "$T" ] && [ ! -L "$T" ]; then rm -f "$T"; echo "Nothing to restore: no proxy line was changed ($T empty or not found)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0
while read -r CONF N; do case "$N" in ''|*[!0-9]*) echo "WARNING: bad entry in $T: $CONF $N"; FAIL=1; continue;; esac; L=$(sed -n "${N}p" "$CONF" 2>/dev/null); case "$L" in '#proxy='*) sed -i "${N}s/^#proxy=/proxy=/" "$CONF" && echo "Re-enabled proxy: $CONF line $N" || { echo "WARNING: could not edit $CONF"; FAIL=1; };; 'proxy='*) echo "Already enabled: $CONF line $N";; *) echo "WARNING: $CONF line $N is no longer the proxy line this SOP commented out - check by hand"; FAIL=1;; esac; done < "$T"
if [ "$FAIL" -eq 0 ]; then rm -f "$T"; echo "SOP-033 PACKAGE MANAGER PROXY RESTORED"; else echo "NOT RESTORED: $T kept for retry"; exit 1; fi
```

Expected output: "SOP-033 PACKAGE MANAGER PROXY RESTORED" or "Nothing to restore"
On failure: continue

### Restore Step 2: Move back the APT proxy files moved aside in Step 4

```bash
T=/var/lib/patch-remediation/sop033-apt.txt
if [ ! -e "$T" ] && [ ! -L "$T" ]; then echo "Nothing to restore: no APT proxy file was moved ($T not found)"; exit 0; fi
if [ -L "$T" ] || [ ! -f "$T" ] || [ "$(stat -c %u "$T")" != 0 ]; then echo "NOT RESTORED: $T is not a root-owned file - not trusting it; check by hand"; exit 1; fi
FAIL=0
while read -r ORIG BAK; do if [ -e "$ORIG" ]; then echo "WARNING: $ORIG exists again - not overwriting it with $BAK"; FAIL=1; elif [ -f "$BAK" ] && mv "$BAK" "$ORIG"; then echo "APT proxy restored: $ORIG"; else echo "WARNING: could not restore $ORIG from $BAK"; FAIL=1; fi; done < "$T"
if [ "$FAIL" -eq 0 ]; then rm -f "$T"; echo "SOP-033 APT PROXY RESTORED"; else echo "NOT RESTORED: $T kept for retry"; exit 1; fi
```

Expected output: "SOP-033 APT PROXY RESTORED" or "Nothing to restore"
On failure: continue

## Rollback

Run the steps in Restore After Patching. They re-enable only the proxy settings this SOP changed, not every commented-out `#proxy=` line.

## Escalation

If proxy issues persist:
- Verify proxy server is operational: `curl -v -x http://proxy:3128 https://example.com`
- Check if proxy requires NTLM authentication (common in corporate environments)
- For HTTPS interception proxies, the proxy CA certificate may need to be added to the system trust store
- Verify security group allows outbound to proxy IP and port
- Consider configuring a VPC endpoint for S3/package repos to bypass proxy entirely

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-033 diagnosis 1 sha256:cab47548d873cd1f`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | linux | `cab47548d873cd1f` |
| step 1 | linux | `92742cc3bed3355d` |
| step 2 | linux | `62d0d465e7765696` |
| step 3 | linux | `ce08b1f01aff3fdd` |
| step 4 | linux | `6dc581518d0c356b` |
| step 5 | linux | `28c11a494b18a420` |
| step 6 | linux | `5b225b3d5a254b64` |
| validation 1 | linux | `786734a0648b45c0` |
| restore 1 | linux | `bd0931ee94baeb9d` |
| restore 2 | linux | `9394f70e6342e6bc` |
