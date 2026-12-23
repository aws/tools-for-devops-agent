# SOP-072: Resolve Windows Update Failure Due to Scheduled Task / Maintenance Window Conflict

| Field | Value |
|-------|-------|
| ID | SOP-072 |
| Category | windows_scheduled_task_conflict |
| Severity | Low |
| Risk Level | Low |
| Platforms | Windows |
| Distributions | Windows Server 2012 R2, 2016, 2019, 2022, 2025 |
| Requires Reboot | No |
| Estimated Duration | 60 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- SSM patch operation times out waiting for Windows Update
- Another scheduled task already running `wuauclt.exe` or Windows Update scan
- Automatic Maintenance window conflicts with SSM patch maintenance window
- `0x80240022` ("WU_E_ALL_UPDATES_FAILED") due to concurrent access
- Patch operation starts but never completes — no error, just timeout
- TiWorker.exe already running from scheduled maintenance

## Root Cause

Scheduled task conflicts during SSM patching when:

- Windows Automatic Maintenance is running a scan at the same time
- Third-party patch management tool (SCCM, Ivanti) running concurrent scan
- Scheduled Task `Microsoft\Windows\WindowsUpdate\Scheduled Start` triggered
- GPO-configured automatic update time overlaps with SSM window
- Multiple SSM associations targeting same instance at same time
- Background intelligent transfer (BITS) jobs consuming bandwidth
- Server 2012 R2: Automatic Update scheduler runs outside configured hours

## Related Failure Patterns

- SOP-017 (Lock Conflict) — concurrent WU access creates locks
- SOP-052 (WUA Hang) — concurrent access can deadlock WUA

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)

## Diagnosis

```powershell
Get-ScheduledTask | Where-Object { $_.TaskPath -match 'WindowsUpdate|UpdateOrchestrator|Maintenance' -and $_.State -eq 'Running' } | Select-Object TaskName,State,TaskPath
Get-Process TiWorker,wuauclt,UsoClient -ErrorAction SilentlyContinue | Select-Object Name,Id,StartTime
Get-BitsTransfer -AllUsers -ErrorAction SilentlyContinue | Where-Object { $_.JobState -eq 'Transferring' } | Select-Object DisplayName,BytesTransferred
```

## Remediation Steps

### Step 1: Identify running update-related tasks

```powershell
$runningTasks = Get-ScheduledTask | Where-Object { $_.TaskPath -match 'WindowsUpdate|UpdateOrchestrator|Maintenance|SoftwareDistribution' -and $_.State -eq 'Running' }
$updateProcs = Get-Process TiWorker,wuauclt,UsoClient,musNotification -ErrorAction SilentlyContinue
Write-Output "Running WU tasks: $($runningTasks.Count)"
$runningTasks | ForEach-Object { Write-Output "  $($_.TaskName) ($($_.State))" }
Write-Output "Update processes: $($updateProcs.Count)"
$updateProcs | ForEach-Object { Write-Output "  $($_.Name) PID=$($_.Id) since $($_.StartTime)" }
```

Expected output: Tasks and processes listed
On failure: continue

### Step 2: Stop conflicting scheduled tasks

```powershell
# Record which task runs this step stops (a stopped run can't be resumed; see the note below).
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
$trackFile = Join-Path $trackDir 'sop072-tasks.json'
$tasks = @(Get-ScheduledTask | Where-Object { $_.TaskPath -match 'WindowsUpdate|UpdateOrchestrator' -and $_.State -eq 'Running' })
# Keep what an earlier run recorded: append, never overwrite
$stopped = @()
if (Test-Path -LiteralPath $trackFile) { $stopped = @((Get-Content -Raw -LiteralPath $trackFile | ConvertFrom-Json).Entries) }
foreach ($t in $tasks) {
    try {
        Stop-ScheduledTask -TaskName $t.TaskName -TaskPath $t.TaskPath -ErrorAction Stop
        $stopped += [pscustomobject]@{ TaskPath = $t.TaskPath; TaskName = $t.TaskName; StoppedAt = (Get-Date).ToString('o') }
        Write-Output "Stopped: $($t.TaskPath)$($t.TaskName)"
    } catch {
        # recorded only when it really stopped
        Write-Output "Could not stop: $($t.TaskPath)$($t.TaskName) - $($_.Exception.Message)"
    }
}
if ($stopped.Count -gt 0) { @{ Entries = $stopped } | ConvertTo-Json -Depth 4 | Set-Content -Path $trackFile -Encoding UTF8 }
if ($tasks.Count -eq 0) { Write-Output "No conflicting tasks running" }
```

Expected output: Tasks stopped or none found (a task that could not be stopped is listed as `Could not stop` and not recorded)
On failure: continue

Not restorable: a scheduled-task run that this step stops can't be resumed. The tasks themselves are not disabled and their triggers are unchanged, so each one runs again at its next scheduled time; Restore After Patching reports which runs were stopped.

### Step 3: Disable Automatic Maintenance during patch window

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
$trackFile = Join-Path $trackDir 'sop072-maintenance.json'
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
$maintPath = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Schedule\Maintenance'
# Record whether the key and MaintenanceDisabled existed, and the original value and type (put back by Restore After Patching)
Save-RegState -File $trackFile -Path $maintPath -Name 'MaintenanceDisabled'
if (-not (Test-Path $maintPath)) { New-Item $maintPath -Force | Out-Null }
Set-ItemProperty $maintPath -Name 'MaintenanceDisabled' -Value 1 -Type DWord
Write-Output "Automatic Maintenance disabled"
```

Expected output: "Automatic Maintenance disabled"
On failure: continue

### Step 4: Restart stuck scheduler services and clean up orphaned scanner processes

```powershell
# NEVER force-kill TiWorker.exe: it is the Windows Modules Installer worker and killing it
# mid-servicing corrupts the component store (the failure SOP-065 repairs). A legitimate
# cumulative update can run TiWorker well past 60 min, so it is deliberately excluded here.
# Prefer restarting the servicing scheduler services over killing processes.
# Restart only services that are already running, so a stopped service is never started and
# each service ends this step in the state it started in.
foreach ($name in @('usosvc','wuauserv')) {
    $svc = Get-Service -Name $name -ErrorAction SilentlyContinue
    if ($svc -and $svc.Status -eq 'Running') {
        Restart-Service -Name $name -Force -ErrorAction SilentlyContinue
        Write-Output "Restarted $name (was running)"
    } else {
        Write-Output "Left $name as it was ($(if ($svc) { $svc.Status } else { 'not present' }))"
    }
}
# Only the stuck scheduler/scan clients (never TiWorker) may be terminated, and only if very old.
$orphaned = Get-Process wuauclt,UsoClient -ErrorAction SilentlyContinue | Where-Object { ((Get-Date) - $_.StartTime).TotalMinutes -gt 120 }
if ($orphaned) {
    $orphaned | Stop-Process -Force
    Write-Output "Killed $($orphaned.Count) orphaned scanner process(es)"
} else { Write-Output "No orphaned scanner processes" }
```

Expected output: Process cleanup status
On failure: continue

### Step 5: Verify no conflicting operations remain

```powershell
# Exclude TiWorker: Step 4 deliberately never kills it (a legitimate cumulative update runs it long), so counting it here would falsely report an unresolved conflict
$conflicts = Get-Process wuauclt,UsoClient -ErrorAction SilentlyContinue
$tasks = Get-ScheduledTask | Where-Object { $_.TaskPath -match 'WindowsUpdate|UpdateOrchestrator' -and $_.State -eq 'Running' }
if ($conflicts.Count -eq 0 -and $tasks.Count -eq 0) { Write-Output "SCHEDULE CONFLICT CLEARED" }
else { Write-Output "STILL CONFLICTING: Processes=$($conflicts.Count) Tasks=$($tasks.Count)" }
```

Expected output: "SCHEDULE CONFLICT CLEARED"
On failure: abort

## Validation

```powershell
$procs = Get-Process wuauclt,UsoClient -ErrorAction SilentlyContinue
$tasks = Get-ScheduledTask | Where-Object { $_.TaskPath -match 'WindowsUpdate|UpdateOrchestrator' -and $_.State -eq 'Running' }
if ($procs.Count -eq 0 -and $tasks.Count -eq 0) { "SCHEDULE REMEDIATION OK" } else { "CONFLICTS REMAIN" }
```

Expected: "SCHEDULE REMEDIATION OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Restore the original Automatic Maintenance setting

```powershell
# Step 3 disabled Automatic Maintenance for the patch window; put MaintenanceDisabled back exactly as it was
# (delete it if it did not exist before, otherwise restore its original value and type)
$trackDir = Join-Path $env:ProgramData 'PatchRemediation'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
$found = 0; $failed = 0
foreach ($n in @('sop072-maintenance.json')) {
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
if ($found -eq 0) { Write-Output "NOTHING TO RESTORE: no SOP-072 tracking file found (Automatic Maintenance setting was not changed)" }
elseif ($failed -eq 0) { Write-Output "SOP-072 AUTOMATIC MAINTENANCE SETTING RESTORED" }
else { Write-Output "NOT RESTORED: SOP-072 RESTORE INCOMPLETE: tracking file kept"; exit 1 }
```

Expected output: "SOP-072 AUTOMATIC MAINTENANCE SETTING RESTORED"
On failure: continue

### Restore Step 2: Report the scheduled-task runs Step 2 stopped

```powershell
# These runs can't be resumed (see the note under Step 2). Their tasks are still enabled and
# run again at their next trigger; this step only reports them and clears the record.
$trackFile = Join-Path (Join-Path $env:ProgramData 'PatchRemediation') 'sop072-tasks.json'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
if ((Test-Path $trackFile) -and -not ((Test-Trusted (Split-Path $trackFile)) -and (Test-Trusted $trackFile))) { Write-Output "NOT RESTORED: $trackFile is not owned by SYSTEM or Administrators - not trusting it; check by hand"; exit 1 }
if (-not (Test-Path $trackFile)) { Write-Output "NOTHING TO REPORT: Step 2 stopped no task runs" }
else {
    foreach ($e in @((Get-Content -Raw $trackFile | ConvertFrom-Json).Entries)) {
        $t = Get-ScheduledTask -TaskName $e.TaskName -TaskPath $e.TaskPath -ErrorAction SilentlyContinue
        Write-Output ("Stopped run (not resumable): {0}{1}; task state now: {2}" -f $e.TaskPath, $e.TaskName, $(if ($t) { $t.State } else { 'not found' }))
    }
    Remove-Item -Path $trackFile -Force -ErrorAction SilentlyContinue
    Write-Output "SOP-072 STOPPED TASK RUNS REPORTED"
}
```

Expected output: "SOP-072 STOPPED TASK RUNS REPORTED" or "NOTHING TO REPORT: Step 2 stopped no task runs"
On failure: continue

## Rollback

Run the steps in Restore After Patching.

## Escalation

If scheduling conflicts persist:
- Check if SCCM/MECM agent is running independent patch cycles
- Verify SSM maintenance windows don't overlap for same target
- For persistent TiWorker issues: check if CBS has a stuck transaction (SOP-065)
- Disable Windows Update scheduled tasks permanently if patching is SSM-managed only
- For Server 2012 R2: disable `wuauserv` automatic start if only using SSM for patching
- Review if multiple patch associations target same instance

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-072 diagnosis 1 sha256:cf7c605be73c1683`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | windows | `cf7c605be73c1683` |
| step 1 | windows | `fb9be53fa6ef7e40` |
| step 2 | windows | `ef5e80ba671f9b52` |
| step 3 | windows | `b51c447821b571f4` |
| step 4 | windows | `cd1299182a52d2f8` |
| step 5 | windows | `31b30005213a9767` |
| validation 1 | windows | `e410d26bba2616dc` |
| restore 1 | windows | `3de9315e73364eaa` |
| restore 2 | windows | `3c89aaf2a69df56c` |
