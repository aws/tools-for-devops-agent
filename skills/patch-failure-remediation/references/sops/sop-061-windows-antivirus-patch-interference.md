# SOP-061: Resolve Windows Patch Failure Due to Antivirus/Security Software Interference

| Field | Value |
|-------|-------|
| ID | SOP-061 |
| Category | windows_antivirus_patch_interference |
| Severity | Medium |
| Risk Level | Medium |
| Platforms | Windows |
| Distributions | Windows Server 2012 R2, 2016, 2019, 2022, 2025 |
| Requires Reboot | No |
| Estimated Duration | 180 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- Patch installation fails with `0x80070005` ("Access Denied") on system files
- `0x80070020` ("The process cannot access the file because it is being used by another process")
- TrustedInstaller cannot replace files locked by AV real-time scanning
- CBS.log shows "access denied" errors on WinSxS file operations
- Patches install on reboot but AV blocks post-install configuration
- Windows Defender conflicts with third-party AV (dual-AV scenario)
- Update rollback triggered by AV driver compatibility check

## Root Cause

Security software interferes with patching when:

- Real-time file scanning locks files TrustedInstaller needs to replace
- AV kernel-mode filter driver blocks CBS write operations to WinSxS
- Application control (Carbon Black, CrowdStrike) blocks update binaries
- Third-party AV hasn't set `ALLOW REGKEY` for Windows Update compatibility
- DLP (Data Loss Prevention) agents scanning SoftwareDistribution folder
- EDR hooks on process creation block TiWorker.exe child processes
- Server 2012 R2/2016: Spectre/Meltdown patch requires AV compatibility registry key

## Related Failure Patterns

- SOP-017 (Lock Conflict) — AV file locks present as lock conflicts
- SOP-057 (Driver Update) — AV filter drivers can conflict with driver updates

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Knowledge of customer's AV/EDR product for proper exclusion configuration

## Diagnosis

```powershell
Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct -ErrorAction SilentlyContinue | Select-Object displayName,productState
Get-Service | Where-Object { $_.DisplayName -match 'Symantec|McAfee|CrowdStrike|Trend|Sophos|Carbon|Cylance|SentinelOne|Defender' } | Select-Object Name,DisplayName,Status
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\QualityCompat' -ErrorAction SilentlyContinue
```

## Remediation Steps

### Step 1: Identify installed security products

```powershell
$avServices = Get-Service | Where-Object { $_.DisplayName -match 'Symantec|McAfee|CrowdStrike|Trend|Sophos|Carbon|Cylance|SentinelOne|Defender|ESET|Kaspersky|Bitdefender' -and $_.Status -eq 'Running' }
$avServices | ForEach-Object { Write-Output "RUNNING: $($_.DisplayName) ($($_.Name))" }
$drivers = Get-WindowsDriver -Online | Where-Object { $_.ProviderName -match 'Symantec|McAfee|CrowdStrike|Trend|Sophos|Carbon|Cylance|SentinelOne' }
Write-Output "AV filter drivers: $($drivers.Count)"
Write-Output "AV services found: $($avServices.Count)"
```

Expected output: AV products identified
On failure: continue

### Step 2: Check AV compatibility registry key (Spectre/Meltdown requirement)

```powershell
$qcPath = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\QualityCompat'
$val = (Get-ItemProperty $qcPath -Name 'cadca5fe-87d3-4b96-b7fb-a231484277cc' -ErrorAction SilentlyContinue).'cadca5fe-87d3-4b96-b7fb-a231484277cc'
if ($val -eq 0) { Write-Output "AV compatibility key: SET (OK)" }
else {
    New-Item $qcPath -Force -ErrorAction SilentlyContinue | Out-Null
    Set-ItemProperty $qcPath -Name 'cadca5fe-87d3-4b96-b7fb-a231484277cc' -Value 0 -Type DWord
    Write-Output "AV compatibility key: CREATED (was missing)"
}
```

Expected output: Compatibility key status
On failure: continue

### Step 3: Add Windows Update exclusions for common AV paths

```powershell
# Add exclusions to Windows Defender (if active)
$defenderActive = (Get-Service WinDefend -ErrorAction SilentlyContinue).Status -eq 'Running'
if ($defenderActive) {
    $exclusions = @(
        "$env:SystemRoot\SoftwareDistribution",
        "$env:SystemRoot\WinSxS",
        "$env:SystemRoot\System32\catroot2",
        "$env:SystemRoot\Temp\MpCmdRun.log"
    )
    # Record the exclusions that already existed and the ones this step adds; only the added ones are removed by Restore After Patching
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
    $trackFile = Join-Path $trackDir 'sop061-defender-exclusions.json'
    $current = @((Get-MpPreference -ErrorAction Stop).ExclusionPath | Where-Object { $_ })
    $toAdd = @($exclusions | Where-Object { $current -notcontains $_ })
    $preexisting = $current; $added = @()
    if (Test-Path $trackFile) {
        $prev = Get-Content -Raw $trackFile | ConvertFrom-Json
        $preexisting = @($prev.PreexistingExclusionPaths | Where-Object { $_ })
        $added = @($prev.AddedExclusionPaths | Where-Object { $_ })
    }
    $added = @(@($added) + @($toAdd) | Select-Object -Unique)
    ConvertTo-Json -InputObject ([pscustomobject]@{ PreexistingExclusionPaths = @($preexisting); AddedExclusionPaths = @($added) }) -Depth 3 | Set-Content -Path $trackFile -Encoding UTF8 -ErrorAction Stop
    foreach ($ex in $toAdd) { Add-MpPreference -ExclusionPath $ex -ErrorAction SilentlyContinue }
    Write-Output "Defender exclusions added for WU paths"
} else { Write-Output "Defender not active — third-party AV likely in use" }
```

Expected output: Exclusions added or third-party AV noted
On failure: continue

### Step 4: Temporarily disable real-time protection for patch installation

> Note: Real-time protection is disabled ONLY for the patch window. This step records the original setting first; Restore After Patching puts it back after the patch Install (whether it succeeded or failed) and straight away if remediation aborts (for example at Step 5).

```powershell
$defenderActive = (Get-Service WinDefend -ErrorAction SilentlyContinue).Status -eq 'Running'
if ($defenderActive) {
    # Record the original real-time monitoring preference first (never overwrite an earlier record)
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
    $trackFile = Join-Path $trackDir 'sop061-defender-realtime.json'
    if (-not (Test-Path $trackFile)) {
        $orig = [bool](Get-MpPreference -ErrorAction Stop).DisableRealtimeMonitoring
        [pscustomobject]@{ Setting = 'DisableRealtimeMonitoring'; OriginalValue = $orig } | ConvertTo-Json | Set-Content -Path $trackFile -Encoding UTF8 -ErrorAction Stop
    }
    Set-MpPreference -DisableRealtimeMonitoring $true -ErrorAction SilentlyContinue
    Write-Output "Defender real-time monitoring disabled temporarily"
} else {
    Write-Output "MANUAL ACTION: Third-party AV real-time scan should be temporarily disabled"
    Write-Output "Cannot programmatically disable third-party AV"
}
```

Expected output: Protection disabled or manual action noted
On failure: continue

### Step 5: Verify no file locks on update directories

```powershell
$testFile = "$env:SystemRoot\SoftwareDistribution\test_write_$(Get-Random).tmp"
try {
    [System.IO.File]::WriteAllText($testFile, "test")
    Remove-Item $testFile -Force
    Write-Output "AV INTERFERENCE CLEARED: Write access OK"
} catch {
    Write-Output "AV STILL BLOCKING: $($_.Exception.Message)"
}
```

Expected output: "AV INTERFERENCE CLEARED"
On failure: abort

## Validation

```powershell
$testFile = "$env:SystemRoot\SoftwareDistribution\verify_$(Get-Random).tmp"
try {
    [System.IO.File]::WriteAllText($testFile, "verify")
    Remove-Item $testFile -Force
    $qc = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\QualityCompat' -Name 'cadca5fe-87d3-4b96-b7fb-a231484277cc' -ErrorAction SilentlyContinue).'cadca5fe-87d3-4b96-b7fb-a231484277cc'
    if ($qc -eq 0) { "AV REMEDIATION OK" } else { "AV COMPAT KEY MISSING" }
} catch { "AV STILL INTERFERING" }
```

Expected: "AV REMEDIATION OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Restore Defender real-time protection to its original setting

```powershell
$trackFile = Join-Path (Join-Path $env:ProgramData 'PatchRemediation') 'sop061-defender-realtime.json'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
if ((Test-Path $trackFile) -and -not ((Test-Trusted (Split-Path $trackFile)) -and (Test-Trusted $trackFile))) { Write-Output "NOT RESTORED: $trackFile is not owned by SYSTEM or Administrators - not trusting it; check by hand"; exit 1 }
if (-not (Test-Path $trackFile)) {
    Write-Output "NOTHING TO RESTORE: no SOP-061 real-time monitoring tracking file found (Defender real-time monitoring was not changed)"
    Write-Output "MANUAL ACTION: if third-party AV real-time scanning was disabled by hand for Step 4, re-enable it now"
} else {
    $orig = [bool](Get-Content -Raw $trackFile | ConvertFrom-Json).OriginalValue
    Set-MpPreference -DisableRealtimeMonitoring $orig -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
    $mp = Get-MpPreference -ErrorAction SilentlyContinue
    if ($mp -and [bool]$mp.DisableRealtimeMonitoring -eq $orig) {
        Remove-Item -Path $trackFile -Force -ErrorAction SilentlyContinue
        Write-Output "DisableRealtimeMonitoring=$orig (as before remediation)"
        Write-Output "SOP-061 DEFENDER REAL-TIME MONITORING RESTORED"
    } else {
        Write-Output "WARNING: DisableRealtimeMonitoring is '$($mp.DisableRealtimeMonitoring)' but was '$orig' before remediation - tracking file kept; manual restoration required (check Tamper Protection)"
    }
}
```

Expected output: "SOP-061 DEFENDER REAL-TIME MONITORING RESTORED"
On failure: continue

### Restore Step 2: Remove only the Defender exclusions this SOP added

```powershell
$trackFile = Join-Path (Join-Path $env:ProgramData 'PatchRemediation') 'sop061-defender-exclusions.json'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
if ((Test-Path $trackFile) -and -not ((Test-Trusted (Split-Path $trackFile)) -and (Test-Trusted $trackFile))) { Write-Output "NOT RESTORED: $trackFile is not owned by SYSTEM or Administrators - not trusting it; check by hand"; exit 1 }
if (-not (Test-Path $trackFile)) {
    Write-Output "NOTHING TO RESTORE: no SOP-061 exclusions tracking file found (no Defender exclusions were added)"
} else {
    $added = @((Get-Content -Raw $trackFile | ConvertFrom-Json).AddedExclusionPaths | Where-Object { $_ })
    foreach ($ex in $added) {
        Remove-MpPreference -ExclusionPath $ex -ErrorAction SilentlyContinue
        Write-Output "Removed exclusion added by SOP-061: $ex"
    }
    $mp = Get-MpPreference -ErrorAction SilentlyContinue
    $left = @()
    if ($mp) { $now = @($mp.ExclusionPath | Where-Object { $_ }); $left = @($added | Where-Object { $now -contains $_ }) }
    if ($mp -and $left.Count -eq 0) {
        Remove-Item -Path $trackFile -Force -ErrorAction SilentlyContinue
        Write-Output "SOP-061 DEFENDER EXCLUSIONS RESTORED"
    } else {
        Write-Output "WARNING: could not confirm removal of exclusion(s): $($left -join ', ') - tracking file kept"
    }
}
```

Expected output: "SOP-061 DEFENDER EXCLUSIONS RESTORED"
On failure: continue

## Rollback

Run the steps in Restore After Patching.

## Escalation

If AV interference persists:
- For CrowdStrike: sensor exclusions must be configured in Falcon Console (not locally)
- For Symantec/Broadcom: add `TrustedInstaller.exe` and `TiWorker.exe` to scan exclusions
- For Carbon Black: ensure `svchost.exe` with WUA service is on the approved list
- Contact customer security team to add patching maintenance window in AV policy
- For Server 2012 R2/2016: ensure AV compatibility key exists — Microsoft blocks updates without it
- If dual-AV scenario (Defender + third-party): disable Defender via GPO

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-061 diagnosis 1 sha256:17bfd77f62fcb4f8`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | windows | `17bfd77f62fcb4f8` |
| step 1 | windows | `859eb20d603867ef` |
| step 2 | windows | `6d36d97c628060a2` |
| step 3 | windows | `cc0f89eb7807d60e` |
| step 4 | windows | `70333af9f50af1ba` |
| step 5 | windows | `9775c876c1071fe7` |
| validation 1 | windows | `50d8f9a6fb38f904` |
| restore 1 | windows | `961a1c16ad85f510` |
| restore 2 | windows | `8ee437aebecc7ee1` |
