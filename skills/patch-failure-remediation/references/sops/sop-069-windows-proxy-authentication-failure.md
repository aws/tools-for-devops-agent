# SOP-069: Resolve Windows Update Failure Due to Proxy Authentication Issues

| Field | Value |
|-------|-------|
| ID | SOP-069 |
| Category | windows_proxy_authentication_failure |
| Severity | Medium |
| Risk Level | Low |
| Platforms | Windows |
| Distributions | Windows Server 2012 R2, 2016, 2019, 2022, 2025 |
| Requires Reboot | No |
| Estimated Duration | 120 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- `0x80072EFD` ("ERROR_INTERNET_CANNOT_CONNECT") through proxy
- `0x80244017` ("WU_E_PT_HTTP_STATUS_DENIED") — HTTP 407 Proxy Auth Required
- `0x8024402C` ("WU_E_PT_WINHTTP_NAME_NOT_RESOLVED") via proxy
- Windows Update scan times out when proxy requires authentication
- WinHTTP proxy configured but SYSTEM account has no proxy credentials
- Updates work for logged-in users but fail for SYSTEM (SSM patching context)

## Root Cause

Proxy authentication blocks Windows Update when:

- WinHTTP proxy configured but SYSTEM account has no cached credentials
- Corporate proxy requires NTLM/Kerberos auth — SYSTEM cannot authenticate
- Proxy PAC file references user-context credentials
- WinINET proxy configured (per-user) but WinHTTP (system-wide) not set
- WPAD auto-discovery points to proxy requiring authentication
- Proxy bypass list doesn't include Windows Update/WSUS endpoints
- Server 2012 R2: WinHTTP doesn't inherit proxy from IE settings automatically

## Related Failure Patterns

- SOP-016 (WPAD Proxy) — WPAD detection issues
- SOP-021 (WSUS Unreachable) — proxy blocking WSUS traffic
- SOP-060 (Firewall) — proxy vs firewall differentiation

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Knowledge of customer's proxy infrastructure

## Diagnosis

```powershell
$winhttp = & netsh winhttp show proxy 2>&1
Write-Output "WinHTTP proxy: $winhttp"
$ie = Get-ItemProperty 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings' -ErrorAction SilentlyContinue
Write-Output "IE ProxyEnable: $($ie.ProxyEnable) ProxyServer: $($ie.ProxyServer)"
# Test direct connectivity vs proxy
$direct = Test-NetConnection -ComputerName "windowsupdate.microsoft.com" -Port 443 -WarningAction SilentlyContinue
Write-Output "Direct 443: $($direct.TcpTestSucceeded)"
```

## Remediation Steps

### Step 1: Check current proxy configuration

```powershell
$winhttp = & netsh winhttp show proxy 2>&1
Write-Output "=== WinHTTP (System) ==="
$winhttp | ForEach-Object { Write-Output "  $_" }
$sysproxy = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings' -ErrorAction SilentlyContinue
Write-Output "=== System IE Settings ==="
Write-Output "  ProxyEnable: $($sysproxy.ProxyEnable)"
Write-Output "  ProxyServer: $($sysproxy.ProxyServer)"
Write-Output "  ProxyOverride: $($sysproxy.ProxyOverride)"
```

Expected output: Proxy configuration displayed
On failure: continue

### Step 2: Set WinHTTP proxy bypass for Windows Update endpoints

> Note: the proxy can be a required egress control, so this step changes it only for the patch window. It records the original WinHTTP setting first and adds the Windows Update endpoints to the existing bypass list (it never drops the customer's entries). Restore After Patching puts the original setting back after the patch Install (whether it succeeded or failed) and straight away if remediation aborts.

```powershell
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
$trackFile = Join-Path $trackDir 'sop069-proxy.json'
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
foreach ($k in @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings\Connections', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Internet Settings\Connections')) { Save-RegState -File $trackFile -Path $k -Name 'WinHttpSettings' }
$currentProxy = & netsh winhttp show proxy 2>&1
if ($currentProxy -match "Proxy Server") {
    $proxy = ($currentProxy | Select-String "Proxy Server").ToString() -replace ".*:\s+",""
    $existingLine = $currentProxy | Select-String "Bypass List"
    $list = @()
    if ($existingLine) { $existing = ($existingLine.ToString() -replace ".*:\s+","").Trim(); if ($existing -and $existing -ne '(none)') { $list = @($existing -split ';' | Where-Object { $_ }) } }
    foreach ($e in @('*.windowsupdate.microsoft.com', '*.update.microsoft.com', '*.download.windowsupdate.com', '*.download.microsoft.com', '169.254.169.254', '169.254.169.123')) { if ($list -notcontains $e) { $list += $e } }
    $bypass = $list -join ';'
    & netsh winhttp set proxy proxy-server="$proxy" bypass-list="$bypass" 2>&1 | Out-Null
    Write-Output "Proxy bypass list updated for Windows Update endpoints (existing entries kept; original recorded in $trackFile)"
} else { Write-Output "No proxy configured — connectivity issue is not proxy-related" }
```

Expected output: "Proxy bypass list updated ..." or "No proxy configured ..."
On failure: continue

### Step 3: Import IE proxy settings to WinHTTP (if IE has working config)

```powershell
if (-not (Test-Path (Join-Path $env:ProgramData 'PatchRemediation\sop069-proxy.json'))) { throw "Run Step 2 first: it records the original WinHTTP setting that Restore After Patching puts back" }
$ieSetting = Get-ItemProperty 'Registry::HKEY_USERS\.DEFAULT\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings' -ErrorAction SilentlyContinue
if (-not $ieSetting) {
    # Try importing from current user
    & netsh winhttp import proxy source=ie 2>&1 | Out-Null
    Write-Output "Imported IE proxy settings to WinHTTP"
} else { Write-Output "Checked .DEFAULT proxy settings" }
```

Expected output: Import status
On failure: continue

### Step 4: Configure proxy for SYSTEM account (LocalSystem IE settings)

```powershell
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
$trackFile = Join-Path $trackDir 'sop069-proxy.json'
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
$regPath = 'Registry::HKEY_USERS\S-1-5-18\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings'
if (-not (Test-Path $regPath)) {
    # Load SYSTEM user hive
    $regPath = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings'
}
# Set proxy bypass for WU in system context
Save-RegState -File $trackFile -Path $regPath -Name 'ProxyOverride'
$bypass = (Get-ItemProperty $regPath -Name ProxyOverride -ErrorAction SilentlyContinue).ProxyOverride
$wuBypass = "*.windowsupdate.microsoft.com;*.update.microsoft.com;169.254.169.254"
if ($bypass -and $bypass -notmatch "windowsupdate") {
    Set-ItemProperty $regPath -Name ProxyOverride -Value "$bypass;$wuBypass"
    Write-Output "Added WU bypass to existing proxy exceptions"
} elseif (-not $bypass) {
    Set-ItemProperty $regPath -Name ProxyOverride -Value $wuBypass -ErrorAction SilentlyContinue
    Write-Output "Set WU proxy bypass"
}
Write-Output "PROXY BYPASS CONFIGURED"
```

Expected output: "PROXY BYPASS CONFIGURED"
On failure: continue

### Step 5: Test Windows Update connectivity through proxy

```powershell
Restart-Service wuauserv -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3
try {
    $web = Invoke-WebRequest -Uri "https://windowsupdate.microsoft.com" -UseBasicParsing -TimeoutSec 15 -ErrorAction Stop
    Write-Output "PROXY REMEDIATION OK: WU endpoint reachable (HTTP $($web.StatusCode))"
} catch {
    $code = $_.Exception.Response.StatusCode.value__
    if ($code -eq 407) { Write-Output "STILL BLOCKED: HTTP 407 Proxy Auth Required" }
    elseif ($code) { Write-Output "HTTP $code from proxy" }
    else { Write-Output "Connection attempt result: $($_.Exception.Message)" }
}
```

Expected output: "PROXY REMEDIATION OK"
On failure: abort

## Validation

```powershell
# The remediation may fix the effective proxy config via any of the paths WU actually uses:
# the WinHTTP proxy (Step 2), the imported IE->WinHTTP config (Step 3), or the SYSTEM/system
# IE registry ProxyOverride bypass (Step 4). Validate whichever path applies — checking only
# WinHTTP would falsely fail a correct registry-based fix.
$winhttpBypass = (& netsh winhttp show proxy 2>&1) -match "windowsupdate"

$regPaths = @(
    'Registry::HKEY_USERS\S-1-5-18\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings',
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings'
)
$regBypass = $false
foreach ($p in $regPaths) {
    if (Test-Path $p) {
        $ov = (Get-ItemProperty $p -Name ProxyOverride -ErrorAction SilentlyContinue).ProxyOverride
        if ($ov -match "windowsupdate") { $regBypass = $true }
    }
}

# If no proxy is configured at all, direct connectivity to WU is itself a valid success state.
# Language-independent direct-access check: read the WinHTTP proxy flag DWORD from the registry instead of matching the localized "Direct access" text from netsh. Blob layout: bytes[0..3]=version, bytes[4..7]=change counter, bytes[8..11]=flags DWORD (1=DIRECT, 2=named proxy, 4=autoconfig). The flag byte is at offset 8; a missing key also defaults to direct.
$whRaw = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings\Connections' -Name WinHttpSettings -ErrorAction SilentlyContinue).WinHttpSettings
$noProxy = ($null -eq $whRaw) -or ($whRaw.Length -lt 9) -or ($whRaw[8] -eq 1)

if ($winhttpBypass -or $regBypass -or $noProxy) { "PROXY REMEDIATION OK" } else { "PROXY BYPASS NOT SET" }
```

Expected: "PROXY REMEDIATION OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Put back the original WinHTTP proxy and SYSTEM proxy bypass settings

```powershell
$trackDir = Join-Path $env:ProgramData 'PatchRemediation'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
$found = 0; $failed = 0
foreach ($n in @('sop069-proxy.json')) {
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
if ($found -eq 0) { Write-Output "NOTHING TO RESTORE: no SOP-069 tracking file found (no proxy setting was changed)" }
elseif ($failed -eq 0) { Write-Output "SOP-069 PROXY SETTING RESTORED" }
else { Write-Output "NOT RESTORED: SOP-069 RESTORE INCOMPLETE: $failed tracking file(s) kept"; exit 1 }
```

Expected output: "SOP-069 PROXY SETTING RESTORED" or "NOTHING TO RESTORE"
On failure: continue

## Rollback

Run the steps in Restore After Patching. Don't run `netsh winhttp reset proxy`: it removes the proxy altogether, which leaves the instance with less egress control than it started with.

## Escalation

If proxy authentication cannot be bypassed:
- Customer must configure proxy to allow unauthenticated access to Microsoft Update URLs
- Alternative: set up internal WSUS server that doesn't require proxy for client access
- For NTLM proxy: SYSTEM account cannot authenticate — proxy exception is required
- Consider using AWS PrivateLink endpoints if available for the service
- For Server 2012 R2: `proxycfg.exe` tool may be needed for legacy WinHTTP configuration
- Check if customer has a PAC file that can be updated to bypass WU URLs

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-069 diagnosis 1 sha256:7b74760c4e1a3bad`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | windows | `7b74760c4e1a3bad` |
| step 1 | windows | `52354870a11ddc56` |
| step 2 | windows | `9ffc979d4972baa1` |
| step 3 | windows | `e4786d523de7fc86` |
| step 4 | windows | `fc63993a8377db59` |
| step 5 | windows | `be35cdec175ce76c` |
| validation 1 | windows | `037e68c2d1ef2472` |
| restore 1 | windows | `eda8f402fb6ed7bb` |
