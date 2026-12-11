# SOP-056: Resolve Windows Group Policy Blocking Patch Installation

| Field | Value |
|-------|-------|
| ID | SOP-056 |
| Category | windows_gpo_blocking_patches |
| Severity | Medium |
| Risk Level | Medium |
| Platforms | Windows |
| Distributions | Windows Server 2012 R2, 2016, 2019, 2022, 2025 |
| Requires Reboot | No |
| Estimated Duration | 120 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- Windows Update configured to "Never check for updates" via GPO
- `0x8024002E` ("WU_E_WU_DISABLED") — Windows Update disabled by policy
- Patches download but never install (NoAutoUpdate = 1)
- WSUS GPO pointing to decommissioned/incorrect WSUS server
- Windows Update reports "Some settings are managed by your organization"
- Scan succeeds but installation blocked with access denied

## Root Cause

Group Policy overrides prevent patching when:

- `NoAutoUpdate` registry value set to 1 by domain GPO
- `DisableWindowsUpdateAccess` set to 1 blocking all WU operations
- `WUServer` / `WUStatusServer` pointing to unreachable WSUS server
- `DoNotConnectToWindowsUpdateInternetLocations` blocking direct Microsoft Update
- GPO sets `AUOptions` to "Notify" only but SSM expects "Auto Install"
- Domain-joined instance inherits stale GPO from OU no longer appropriate
- Server 2012 R2: WSUS server TLS settings incompatible after domain policy change

## Related Failure Patterns

- SOP-021 (WSUS Unreachable) — WSUS GPO pointing to wrong server
- SOP-024 (TLS Failure) — GPO-enforced TLS version blocking WSUS communication

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Understanding that changes may be reverted on next GPO refresh (every 90 minutes)

## Diagnosis

```powershell
$wuPolicy = Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate' -ErrorAction SilentlyContinue
$auPolicy = Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU' -ErrorAction SilentlyContinue
Write-Output "WUServer: $($wuPolicy.WUServer)"
Write-Output "NoAutoUpdate: $($auPolicy.NoAutoUpdate)"
Write-Output "UseWUServer: $($auPolicy.UseWUServer)"
Write-Output "DisableWindowsUpdateAccess: $($wuPolicy.DisableWindowsUpdateAccess)"
```

## Remediation Steps

### Step 1: Identify blocking GPO settings

```powershell
$wu = Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate' -ErrorAction SilentlyContinue
$au = Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU' -ErrorAction SilentlyContinue
$blocks = @()
if ($au.NoAutoUpdate -eq 1) { $blocks += "NoAutoUpdate=1" }
if ($wu.DisableWindowsUpdateAccess -eq 1) { $blocks += "DisableWindowsUpdateAccess=1" }
if ($au.UseWUServer -eq 1 -and $wu.WUServer) { $blocks += "WSUS=$($wu.WUServer)" }
if ($wu.DoNotConnectToWindowsUpdateInternetLocations -eq 1) { $blocks += "NoInternetWU=1" }
Write-Output "Blocking policies: $($blocks -join ', ')"
if ($blocks.Count -eq 0) { Write-Output "NO BLOCKING POLICIES FOUND" }
```

Expected output: Blocking policies identified
On failure: abort

### Step 2: Temporarily disable NoAutoUpdate if set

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
$trackFile = Join-Path $trackDir 'sop056-noautoupdate.json'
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
$auPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU'
if (Test-Path $auPath) {
    $val = (Get-ItemProperty $auPath -Name NoAutoUpdate -ErrorAction SilentlyContinue).NoAutoUpdate
    if ($val -eq 1) {
        # Record the original value and type first (put back by Restore After Patching)
        Save-RegState -File $trackFile -Path $auPath -Name 'NoAutoUpdate'
        Set-ItemProperty $auPath -Name NoAutoUpdate -Value 0
        Write-Output "NoAutoUpdate cleared (was 1)"
    } else { Write-Output "NoAutoUpdate already not blocking" }
} else { Write-Output "No AU policy path exists" }
```

Expected output: NoAutoUpdate status
On failure: continue

### Step 3: Disable DisableWindowsUpdateAccess if set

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
$trackFile = Join-Path $trackDir 'sop056-wuaccess.json'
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
$wuPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
if (Test-Path $wuPath) {
    $val = (Get-ItemProperty $wuPath -Name DisableWindowsUpdateAccess -ErrorAction SilentlyContinue).DisableWindowsUpdateAccess
    if ($val -eq 1) {
        # Record the original value and type first (put back by Restore After Patching)
        Save-RegState -File $trackFile -Path $wuPath -Name 'DisableWindowsUpdateAccess'
        Set-ItemProperty $wuPath -Name DisableWindowsUpdateAccess -Value 0
        Write-Output "DisableWindowsUpdateAccess cleared"
    } else { Write-Output "WU access not disabled by policy" }
} else { Write-Output "No WU policy path" }
```

Expected output: Policy cleared or not blocking
On failure: continue

### Step 4: Override WSUS to allow direct Microsoft Update (if WSUS unreachable)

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
$trackFile = Join-Path $trackDir 'sop056-usewuserver.json'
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
$wuPath = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU'
if (Test-Path $wuPath) {
    $useWsus = (Get-ItemProperty $wuPath -Name UseWUServer -ErrorAction SilentlyContinue).UseWUServer
    if ($useWsus -eq 1) {
        # Record the original value and type first (put back by Restore After Patching)
        Save-RegState -File $trackFile -Path $wuPath -Name 'UseWUServer'
        Set-ItemProperty $wuPath -Name UseWUServer -Value 0
        Write-Output "UseWUServer disabled — will use Microsoft Update directly"
    } else { Write-Output "Not using WSUS policy" }
} else { Write-Output "No AU policy path" }
```

Expected output: WSUS override status
On failure: continue

### Step 5: Restart Windows Update to apply changes

```powershell
Restart-Service wuauserv -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3
Write-Output "GPO OVERRIDE APPLIED - WUA restarted"
```

Expected output: "GPO OVERRIDE APPLIED - WUA restarted"
On failure: abort

## Validation

```powershell
$au = Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU' -ErrorAction SilentlyContinue
$wu = Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate' -ErrorAction SilentlyContinue
$blocked = ($au.NoAutoUpdate -eq 1) -or ($wu.DisableWindowsUpdateAccess -eq 1)
if (-not $blocked) { "GPO REMEDIATION OK" } else { "STILL BLOCKED BY POLICY" }
```

Expected: "GPO REMEDIATION OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Restore the original Windows Update policy values

```powershell
$trackDir = Join-Path $env:ProgramData 'PatchRemediation'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
$found = 0; $failed = 0
foreach ($n in @('sop056-noautoupdate.json', 'sop056-wuaccess.json', 'sop056-usewuserver.json')) {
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
if ($found -eq 0) { Write-Output "NOTHING TO RESTORE: no SOP-056 tracking files found (no policy values were changed)" }
elseif ($failed -eq 0) { Write-Output "SOP-056 POLICY VALUES RESTORED" }
else { Write-Output "NOT RESTORED: SOP-056 RESTORE INCOMPLETE: $failed tracking file(s) kept"; exit 1 }
```

Expected output: "SOP-056 POLICY VALUES RESTORED"
On failure: continue

### Restore Step 2: Restart Windows Update so it re-reads the restored policy

```powershell
$wu = Get-Service wuauserv -ErrorAction SilentlyContinue
if ($wu -and $wu.Status -eq 'Running') {
    Restart-Service wuauserv -Force -ErrorAction SilentlyContinue
    Write-Output "WUA restarted to apply restored policy"
} else { Write-Output "WUA not running - not started (service state left unchanged)" }
```

Expected output: "WUA restarted to apply restored policy"
On failure: continue

## Rollback

Run the steps in Restore After Patching first if they have not already run. Then, only on a domain-joined instance (where a domain GPO would re-apply), refresh Group Policy so the domain's policy is re-applied on top of the restored local values:

```powershell
$cs = Get-CimInstance Win32_ComputerSystem -ErrorAction SilentlyContinue
if ($cs -and $cs.PartOfDomain) {
    & gpupdate /force 2>&1 | Out-Null
    Write-Output "GPO refreshed - domain policies re-applied"
} else { Write-Output "Not domain-joined - no GPO refresh needed (local values already restored)" }
```

## Escalation

If GPO continues to block:
- Changes will be reverted on next group policy refresh (~90 min or at reboot)
- Contact customer AD/GPO team to fix policy for patching OU
- For non-domain instances: check local policy via `gpedit.msc`
- Consider moving the instance to a patching-friendly OU
- For Server 2012 R2 domain-joined: dual-scan may need to be enabled (`DisableDualScan = 0`)
- Verify no Intune/MDM policies overriding Windows Update settings (Server 2019+)

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-056 diagnosis 1 sha256:faad1057e69eb188`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | windows | `faad1057e69eb188` |
| step 1 | windows | `da87f8b25b72c78c` |
| step 2 | windows | `e00acb62856acf74` |
| step 3 | windows | `0c0b8f8b2481c5d1` |
| step 4 | windows | `d52c340a5da8f050` |
| step 5 | windows | `0e1436617010721b` |
| validation 1 | windows | `101cffb7954063c9` |
| restore 1 | windows | `48b830e25eab6752` |
| restore 2 | windows | `9c4f64e132d7fcf4` |
| rollback 1 | windows | `9a6873486c3641ad` |
