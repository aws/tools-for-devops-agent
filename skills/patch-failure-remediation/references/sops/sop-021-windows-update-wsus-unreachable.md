# SOP-021: Resolve Windows Update / WSUS Endpoint Unreachable During Patching

| Field | Value |
|-------|-------|
| ID | SOP-021 |
| Category | windows_update_wsus_unreachable |
| Severity | High |
| Risk Level | Medium |
| Platforms | Windows |
| Distributions | Windows Server 2016, 2019, 2022, 2025 |
| Requires Reboot | No |
| Estimated Duration | 180 seconds |
| Last Validated | 2026-06-11 |

## Symptoms

- Patch fails and PatchDiag pre-patch validation shows: `WindowsUpdateEndpointsReachability: Windows Update is not reachable` and `UpdateServiceConfigurationStatus: Not Healthy`
- `Invoke-PatchBaselineOperation : The find operation did not complete successfully. Additional failure information from Windows Update: HResult: -2145107940` (= `0x8024401C`, WU HTTP request timeout)
- A `HRESULT: 0` variant accompanied by `Windows Update is not reachable`
- `failed to run commands: exit status 0xffffffff`
- PatchDiag shows `UseWuServerRegKey: 1` (instance is configured to use an internal WSUS server)
- Compliance flaps COMPLIANT → NON_COMPLIANT across cycles (succeeds only when WSUS is reachable)

## Root Cause

The instance is configured by Group Policy to obtain updates from an **internal WSUS server** (`UseWUServer=1`) instead of public Microsoft Update. When that WSUS server — or the network path to it — is unavailable during the maintenance window, the Windows Update Agent (WUA) cannot complete the scan/install and times out. Common underlying causes:

- WSUS server down, overloaded, or its IIS app pool stopped during the window
- Network path blocked: security group / NACL / route table / firewall between the patched subnet and WSUS (typically TCP 8530 HTTP or 8531 HTTPS)
- DNS cannot resolve the WSUS hostname configured in `WUServer`
- Proxy required for WSUS but not configured for the WUA (`netsh winhttp` proxy / WinHTTP)
- A stale/incorrect `WUServer` GPO value pointing at a decommissioned WSUS host
- WSUS server certificate invalid (when using 8531/HTTPS)

This is an **infrastructure/configuration** problem, not an OS package problem. The fix is usually on the WSUS server or the network, not on the instance.

## Related Failure Patterns

- SOP-003 (Network Unreachable) — Linux equivalent for repo connectivity
- SOP-016 (WPAD Proxy) — Windows proxy autodiscovery issues that can also break WU reachability
- SOP-018 (Transient Post-Scan Auto-Close) — do NOT auto-close these; they are real and recur

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Operator can run `AWS-RunPowerShellScript`
- Knowledge of the expected WSUS endpoint/owner (for escalation)

## Diagnosis

All steps are **read-only**. Run via `AWS-RunPowerShellScript`:

```powershell
# 1. Is the instance pointed at WSUS, and where?
$wu = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
$au = "$wu\AU"
$useWsus = (Get-ItemProperty $au -Name UseWUServer -ErrorAction SilentlyContinue).UseWUServer
$server  = (Get-ItemProperty $wu -Name WUServer    -ErrorAction SilentlyContinue).WUServer
"UseWUServer=$useWsus  WUServer=$server"

# 2. Can we resolve and reach the WSUS host/port?
if ($server) {
  $u = [Uri]$server
  # WUServer often omits the port; [Uri].Port would then return the scheme default (80/443), not the WSUS port.
  # Prefer an explicitly configured PortNumber, else the port in the URL, else the WSUS default (8530 HTTP / 8531 HTTPS).
  $portReg = (Get-ItemProperty $wu -Name PortNumber -ErrorAction SilentlyContinue).PortNumber
  if ($portReg) { $port = [int]$portReg } elseif (-not $u.IsDefaultPort) { $port = $u.Port } elseif ($u.Scheme -eq 'https') { $port = 8531 } else { $port = 8530 }
  "Resolving $($u.Host) ... (port $port)"; Resolve-DnsName $u.Host -ErrorAction SilentlyContinue | Select-Object Name,IPAddress
  Test-NetConnection -ComputerName $u.Host -Port $port -InformationLevel Detailed
}

# 3. WUA service + last error
Get-Service wuauserv | Select-Object Status,StartType
(New-Object -ComObject Microsoft.Update.AutoUpdate).Results | Select-Object LastSearchSuccessDate,LastInstallationSuccessDate
```

**Decision rule (no loop — evaluate once, branch):**
- `UseWUServer=1` AND `Test-NetConnection` to WSUS **fails** → WSUS/network problem → **Step 1** (escalate) or **Step 2** (approved fallback).
- `UseWUServer=1` AND WSUS reachable → likely WSUS-side (app pool/content) → **escalate to WSUS owner** (Escalation).
- `UseWUServer=0`/absent → not a WSUS case; the instance uses Microsoft Update — re-route to SOP-003-style network/proxy checks and the public WU endpoints.

## Remediation Steps

> This SOP performs **diagnosis and a single, bounded re-scan**. It does **not** loop. Configuration changes to the update source require approval (Step 2) because GPO governs them and they affect the customer's patch-source policy.

### Step 1: Confirm reachability with a bounded check (max 3 probes), then decide

```powershell
$wu='HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
$server=(Get-ItemProperty $wu -Name WUServer -ErrorAction SilentlyContinue).WUServer
$ok=$false
if($server){ $u=[Uri]$server; $portReg=(Get-ItemProperty $wu -Name PortNumber -ErrorAction SilentlyContinue).PortNumber; if($portReg){$port=[int]$portReg}elseif(-not $u.IsDefaultPort){$port=$u.Port}elseif($u.Scheme -eq 'https'){$port=8531}else{$port=8530}; foreach($i in 1..3){ if((Test-NetConnection $u.Host -Port $port).TcpTestSucceeded){$ok=$true;break}; Start-Sleep 5 } }
"WSUS_REACHABLE=$ok"
```

Expected: `WSUS_REACHABLE=True` if the transient window has passed.
- If `True` → go to Step 3 (re-scan once).
- If `False` after 3 probes → **STOP looping**; this is an infrastructure outage. Go to Escalation (do NOT keep retrying the patch against an unreachable server).

### Step 2 (OPTIONAL, REQUIRES APPROVAL): Temporary fallback to Microsoft Update

Only if the customer approves and the instances are allowed to reach public Microsoft Update. **Note:** this bypasses the update source the customer approved (WSUS) for one patch cycle; it is a workaround, not a fix. The step records the original `UseWUServer` value first, and Restore After Patching puts it back after the patch Install (whether it succeeded or failed) and straight away if remediation aborts, without waiting for a Group Policy refresh.

```powershell
# REQUIRES CHANGE APPROVAL — alters update source
$trackDir = Join-Path $env:ProgramData 'PatchRemediation'
if (-not (Test-Path $trackDir)) { New-Item -ItemType Directory -Path $trackDir -Force | Out-Null }
# Restore trusts what this folder holds, so only SYSTEM and Administrators may own or change it
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
if (-not (Test-Trusted $trackDir)) { throw "$trackDir is not owned by SYSTEM or Administrators - not using it; check it by hand" }
$acl = New-Object System.Security.AccessControl.DirectorySecurity; $acl.SetAccessRuleProtection($true, $false)
foreach ($sid in $trusted) { $acl.AddAccessRule((New-Object System.Security.AccessControl.FileSystemAccessRule((New-Object System.Security.Principal.SecurityIdentifier $sid), 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'))) }
Set-Acl -LiteralPath $trackDir -AclObject $acl
Get-ChildItem -LiteralPath $trackDir -Recurse -Force | Where-Object { -not (Test-Trusted $_.FullName) } | ForEach-Object { throw "$($_.FullName) is not owned by SYSTEM or Administrators - not using $trackDir; check it by hand" }
$trackFile = Join-Path $trackDir 'sop021-wsus.json'
function Save-RegState([string]$File, [string]$Path, [string]$Name) {
    # Record whether the value existed, its original value and type. An entry already recorded is never overwritten.
    $entries = @()
    if (Test-Path $File) { $entries = @((Get-Content -Raw $File | ConvertFrom-Json).Entries) }
    if (@($entries | Where-Object { $_.Path -eq $Path -and $_.Name -eq $Name }).Count -gt 0) { return }
    $state = [ordered]@{ Path = $Path; Name = $Name; KeyExisted = (Test-Path $Path); Existed = $false; Type = $null; Value = $null }
    if ($state.KeyExisted) {
        $key = Get-Item -Path $Path
        if ($key.GetValueNames() -contains $Name) {
            $state.Existed = $true
            $state.Type = $key.GetValueKind($Name).ToString()
            $raw = $key.GetValue($Name, $null, 'DoNotExpandEnvironmentNames')
            if ($state.Type -eq 'Binary') { $raw = [Convert]::ToBase64String([byte[]]$raw) }
            $state.Value = $raw
        }
    }
    $entries += [pscustomobject]$state
    ConvertTo-Json -InputObject ([pscustomobject]@{ Entries = @($entries) }) -Depth 5 | Set-Content -Path $File -Encoding UTF8 -ErrorAction Stop
}
Save-RegState -File $trackFile -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU' -Name 'UseWUServer'
Set-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU' -Name UseWUServer -Value 0
Restart-Service wuauserv
"Temporarily set UseWUServer=0 (original recorded in $trackFile; Restore After Patching puts it back)"
```

On failure or if not approved: skip to Escalation.

### Step 3: Verify WSUS connectivity is restored

Once WSUS is reachable (either transient issue cleared or Step 2 fallback applied), confirm the Windows Update Agent can communicate:

```powershell
$wu = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
$server = (Get-ItemProperty $wu -Name WUServer -ErrorAction SilentlyContinue).WUServer
if ($server) { $u = [Uri]$server; $portReg = (Get-ItemProperty $wu -Name PortNumber -ErrorAction SilentlyContinue).PortNumber; if ($portReg) { $port = [int]$portReg } elseif (-not $u.IsDefaultPort) { $port = $u.Port } elseif ($u.Scheme -eq 'https') { $port = 8531 } else { $port = 8530 }; $result = Test-NetConnection -ComputerName $u.Host -Port $port -WarningAction SilentlyContinue; if ($result.TcpTestSucceeded) { "WSUS connectivity restored" } else { "WSUS still unreachable" } } else { "No WSUS configured" }
```

Expected output: "WSUS connectivity restored"
On failure: abort — WSUS is still unreachable; escalate to the WSUS server owner and network team. Do not retry patching against an unreachable server.

## Validation

```powershell
$wu = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
$server = (Get-ItemProperty $wu -Name WUServer -ErrorAction SilentlyContinue).WUServer
if ($server) { $u = [Uri]$server; $portReg = (Get-ItemProperty $wu -Name PortNumber -ErrorAction SilentlyContinue).PortNumber; if ($portReg) { $port = [int]$portReg } elseif (-not $u.IsDefaultPort) { $port = $u.Port } elseif ($u.Scheme -eq 'https') { $port = 8531 } else { $port = 8530 }; $result = Test-NetConnection -ComputerName $u.Host -Port $port -WarningAction SilentlyContinue; if ($result.TcpTestSucceeded) { "WSUS REMEDIATION OK" } else { "WSUS REMEDIATION FAILED" } } else { "No WSUS configured - using Microsoft Update" }
(New-Object -ComObject Microsoft.Update.AutoUpdate).Results | Select-Object LastSearchSuccessDate
```

Expected: "WSUS REMEDIATION OK" with a recent LastSearchSuccessDate

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Put back the original WSUS setting changed in Step 2

```powershell
$trackDir = Join-Path $env:ProgramData 'PatchRemediation'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
$found = 0; $failed = 0
foreach ($n in @('sop021-wsus.json')) {
    $trackFile = Join-Path $trackDir $n
    if (-not (Test-Path $trackFile)) { Write-Output "No tracking file $n - nothing to restore for it"; continue }
    if (-not ((Test-Trusted $trackDir) -and (Test-Trusted $trackFile))) { $found++; $failed++; Write-Output "NOT RESTORED: $trackFile is not owned by SYSTEM or Administrators - not trusting it; check by hand"; continue }
    $found++; $fileFailed = $false
    foreach ($e in @((Get-Content -Raw $trackFile | ConvertFrom-Json).Entries)) {
        try {
            if ($e.Existed) {
                if (-not (Test-Path $e.Path)) { New-Item -Path $e.Path -Force -ErrorAction Stop | Out-Null }
                $v = $e.Value
                if ($e.Type -eq 'Binary') { $v = [Convert]::FromBase64String([string]$e.Value) }
                elseif ($e.Type -eq 'MultiString') { $v = [string[]]@($e.Value) }
                New-ItemProperty -Path $e.Path -Name $e.Name -Value $v -PropertyType $e.Type -Force -ErrorAction Stop | Out-Null
                Write-Output "Restored $($e.Path)\$($e.Name) to its original value $($e.Value) ($($e.Type))"
            } else {
                Remove-ItemProperty -Path $e.Path -Name $e.Name -ErrorAction SilentlyContinue
                Write-Output "Removed $($e.Path)\$($e.Name) (it did not exist before)"
                if (-not $e.KeyExisted -and (Test-Path $e.Path)) {
                    $k = Get-Item -Path $e.Path
                    if ($k.ValueCount -eq 0 -and $k.SubKeyCount -eq 0) {
                        Remove-Item -Path $e.Path -Force -ErrorAction SilentlyContinue
                        Write-Output "Removed key $($e.Path) (it did not exist before)"
                    }
                }
            }
        } catch {
            $fileFailed = $true
            Write-Output "WARNING: could not restore $($e.Path)\$($e.Name): $($_.Exception.Message)"
        }
    }
    if ($fileFailed) { $failed++; Write-Output "Kept $trackFile so this step can be re-run" }
    else { Remove-Item -Path $trackFile -Force -ErrorAction SilentlyContinue }
}
if ($found -eq 0) { Write-Output "NOTHING TO RESTORE: no SOP-021 tracking file found (no WSUS setting was changed)" }
elseif ($failed -eq 0) { Restart-Service wuauserv -ErrorAction SilentlyContinue; Write-Output "SOP-021 WSUS SETTING RESTORED" }
else { Write-Output "NOT RESTORED: SOP-021 RESTORE INCOMPLETE: $failed tracking file(s) kept"; exit 1 }
```

Expected output: "SOP-021 WSUS SETTING RESTORED" or "NOTHING TO RESTORE" (Step 2 not run)
On failure: continue

## Rollback

Run the steps in Restore After Patching. No rollback is needed for the read-only diagnosis path.

## Prevention

- Monitor WSUS availability/capacity and align its maintenance with the patch window (don't restart WSUS/IIS during the window).
- Add a **pre-window WSUS reachability pre-flight** (Test-NetConnection from a sample instance in each patch subnet); alert and defer affected instances rather than letting them fail.
- Validate the `WUServer` GPO value points at a live WSUS host; remove stale entries.
- Ensure SG/route/proxy/DNS from every patched subnet to WSUS (8530/8531) is correct.

## Escalation

If WSUS/network cannot be made reachable within the window:
- Capture: `UseWUServer`, `WUServer`, `Test-NetConnection` output, `Resolve-DnsName` result, and the PatchDiag `WindowsUpdateEndpointsReachability` line.
- Escalate to the **WSUS server owner and the network team** with subnet/SG/route IDs and the WSUS host:port.
- Do not repeatedly re-run patching against an unreachable WSUS — it will keep failing identically (this SOP intentionally caps retries at one re-scan).

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-021 diagnosis 1 sha256:feb051732fddcea2`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | windows | `feb051732fddcea2` |
| step 1 | windows | `2c2426ba1ecec805` |
| step 2 | windows | `f48d5ee8ed83a6e8` |
| step 3 | windows | `1a73aa8b0705d38d` |
| validation 1 | windows | `bafd0f5a3598101e` |
| restore 1 | windows | `589d2acd7efb4777` |
