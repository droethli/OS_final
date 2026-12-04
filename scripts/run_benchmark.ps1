[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('smoke','pilot','formal','demo')][string]$Mode,
    [Parameter(Mandatory)][string]$GuestIP,
    [Parameter(Mandatory)][ValidateSet('desktop','server')][string]$OSLabel,
    [Parameter(Mandatory)][string]$RunId,
    [Parameter(Mandatory)][string]$PairId,
    [Parameter(Mandatory)][string]$ExperimentId,
    [Parameter(Mandatory)][string]$ProfilePath,
    [Parameter(Mandatory)][string]$ConfigPath,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$ObservationPath,
    [string]$Python='.venv/Scripts/python.exe'
)
# Requires PowerShell 7 on Windows. Paths are arguments, never executable command fragments.
. "$PSScriptRoot/preflight.ps1"
if (-not $IsWindows) { throw 'This orchestrator requires the Windows physical host' }
Set-Location "$PSScriptRoot/.."
foreach ($value in @($RunId,$PairId,$ExperimentId)) { Assert-Id $value }
$config=Get-Content -Raw $ConfigPath | ConvertFrom-Json -AsHashtable
$guestConfig=$null
$TrafficProfile=Get-Content -Raw $ProfilePath | ConvertFrom-Json -AsHashtable
$ProfilePath=(Resolve-Path $ProfilePath).Path
$OutputDirectory=[IO.Path]::GetFullPath($OutputDirectory)
$directory=Join-Path $OutputDirectory "$Mode/$ExperimentId/$PairId/$OSLabel-$RunId"
if (Test-Path (Join-Path $OutputDirectory $Mode)) {
    foreach ($existing in Get-ChildItem (Join-Path $OutputDirectory $Mode) -Recurse -Filter manifest.json) {
        $prior=Get-Content -Raw $existing.FullName | ConvertFrom-Json -AsHashtable
        if ($prior.run_id -eq $RunId) { throw 'Duplicate run ID within phase' }
    }
}
if (Test-Path $directory) { throw 'Run directory exists; never overwrite a trial' }
$null=New-Item -ItemType Directory -Path $directory
$log=Join-Path $directory 'runner.log'
$manifest=@{schema_version=1;phase=$Mode;synthetic=$false;run_id=$RunId;pair_id=$PairId;
    experiment_id=$ExperimentId;os=$OSLabel;status='preflight_failed';
    start_utc=[DateTimeOffset]::UtcNow.ToString('o');exit_codes=@{};errors=@();deviations=@();timings=@{}}
$hostProcess=$null; $guestProcess=$null; $k6Process=$null; $prepared=$false; $remoteTouched=$false
$finalized=$false
$stopFile=Join-Path $directory 'host.stop'; $abortFile=Join-Path $directory 'host.abort'
$pidFile=Join-Path $directory 'k6.pid'
$invocation=[guid]::NewGuid().ToString('N')
$manifest.invocation_id=$invocation
$remoteArgs="--phase $Mode --experiment $ExperimentId --pair $PairId --run $RunId --os $OSLabel --invocation $invocation"

function Log([string]$Message) {
    Add-Content -Path $log -Value "$([DateTimeOffset]::UtcNow.ToString('o')) $Message" -Encoding utf8
    Write-Host $Message
}
function Start-Logged([string]$Program, [string[]]$Arguments, [string]$Prefix, [hashtable]$Environment=@{}) {
    # Start-Process joins ArgumentList: quote each validated argument explicitly.
    $quoted=foreach ($arg in $Arguments) {
        if ($arg.Contains('"') -or $arg.Contains("`n") -or $arg.Contains("`r") -or $arg.EndsWith('\')) {
            throw 'Unsupported quote/newline/trailing slash in process argument'
        }
        '"'+$arg+'"'
    }
    $saved=@{}
    try {
        foreach ($key in $Environment.Keys) { $saved[$key]=[Environment]::GetEnvironmentVariable($key); [Environment]::SetEnvironmentVariable($key,$Environment[$key]) }
        return Start-Process -FilePath $Program -ArgumentList ($quoted -join ' ') -PassThru -NoNewWindow `
            -RedirectStandardOutput "$Prefix.stdout.log" -RedirectStandardError "$Prefix.stderr.log"
    } finally { foreach ($key in $saved.Keys) { [Environment]::SetEnvironmentVariable($key,$saved[$key]) } }
}
function Wait-Owned($Process, [int]$Timeout=360) {
    $deadline=[DateTimeOffset]::UtcNow.AddSeconds($Timeout)
    while (-not $Process.HasExited) {
        if ($hostProcess -and $hostProcess.HasExited) { throw 'Host collector stopped before requested' }
        if (Test-Path $abortFile) { throw "Safety abort: $(Get-Content -Raw $abortFile)" }
        if ([DateTimeOffset]::UtcNow -gt $deadline) { throw 'Owned process exceeded finite duration' }
        Start-Sleep -Milliseconds 250
        $Process.Refresh()
    }
    $Process.WaitForExit()
    return $Process.ExitCode
}
function Wait-Monitored([int]$Seconds) {
    for ($i=0; $i -lt $Seconds; $i++) {
        if (Test-Path $abortFile) { throw "Host guardrail: $(Get-Content -Raw $abortFile)" }
        if ($hostProcess -and $hostProcess.HasExited) { throw 'Host collector failed' }
        Start-Sleep -Seconds 1
    }
}
function Run-K6([string]$Path, [string]$Name, [string]$Phase) {
    $environment=@{PROFILE=$Path;GUEST_IP=$GuestIP;ALLOWED_IPS=(@($config.guests.desktop.ip,$config.guests.server.ip)-join ',');
        RUN_ID=$RunId;MODE=$Phase;SUMMARY_PATH=(Join-Path $directory "$Name-summary.json");
        K6_NO_USAGE_REPORT='true';NO_PROXY='*';HTTP_PROXY='';HTTPS_PROXY='';ALL_PROXY=''}
    $script:k6Process=Start-Logged k6 @('run','--out',"json=$(Join-Path $directory "$Name.json.gz")",'workload/product_launch.js') (Join-Path $directory $Name) $environment
    [IO.File]::WriteAllText($pidFile,[string]$k6Process.Id)
    return Wait-Owned $k6Process 340
}
try {
    Copy-Item $ProfilePath (Join-Path $directory 'profile.json')
    $manifest.profile_sha256=(Get-FileHash (Join-Path $directory 'profile.json') -Algorithm SHA256).Hash.ToLowerInvariant()
    $runProfilePath=Join-Path $directory 'profile.json'
    $TrafficProfile=Get-Content -Raw $runProfilePath | ConvertFrom-Json -AsHashtable
    # The validated and measured profile is the immutable per-run copy, not an editable input path.
    $env:PROFILE_CHECK=$runProfilePath; $env:PROFILE_PHASE=$Mode
    $null=Invoke-Checked $Python @('-c','import os,json; from scripts.common import validate_profile; validate_profile(json.load(open(os.environ["PROFILE_CHECK"])),os.environ["PROFILE_PHASE"])')
    $guestConfig=Get-GuestSettings $config $OSLabel
    if ($Mode -eq 'formal') {
        foreach ($previous in Get-ChildItem (Join-Path $OutputDirectory $Mode) -Recurse -Filter manifest.json) {
            Assert-SharedProfile (Get-Content -Raw $previous.FullName | ConvertFrom-Json -AsHashtable) $ExperimentId $manifest.profile_sha256
        }
        if ($TrafficProfile.experiment_id -ne $ExperimentId) { throw 'Frozen profile belongs to a different experiment' }
        if (-not $ObservationPath) { throw 'Formal requires a per-run observation file; see RUNBOOK' }
        $observations=Get-Content -Raw $ObservationPath | ConvertFrom-Json -AsHashtable
        foreach ($key in @('clean_reboot','idle_session','on_ac','no_pending_updates','no_other_host_work','backend_unchanged','stable_baseline')) {
            if ($observations[$key] -ne $true) { throw "Missing formal observation: $key" }
        }
        if ($observations.run_id -ne $RunId) { throw 'Observation belongs to another run' }
        if ($observations.pair_index -notin 1..3 -or $observations.position -notin @('first','second')) { throw 'Formal observation requires predeclared pair_index 1..3 and position first/second' }
        $order=$TrafficProfile.freeze.protocol.order[$observations.pair_index-1] -split '-'
        $expected=if ($observations.position -eq 'first') { $order[0] } else { $order[1] }
        if ($OSLabel -ne $expected) { throw 'OS does not match predeclared alternating order' }
        $manifest.order=@{pair_index=$observations.pair_index;position=$observations.position;sequence=$order}
        $manifest.observations=$observations
    }
    $pre=Invoke-Preflight $config $GuestIP $OSLabel $Mode $TrafficProfile $Python
    $manifest.commit=$pre.local.commit; $manifest.clean=$pre.local.clean
    $manifest.source_hashes=$pre.local.source_hashes; $manifest.guest=$pre.guest; $manifest.preflight_guest=$pre.guest
    $manifest.host=$pre.host_info; $manifest.vm=$pre.vm
    $manifest.vm_by_os=$pre.vm_by_os; $manifest.hardware_exception=$pre.hardware_exception
    $manifest.monitoring=@{interface=$guestConfig.guest_interface;device=$guestConfig.guest_device;interval_s=1;pss_every_s=5}
    $manifest.target=@{guest_ip=$GuestIP;subnet=$config.host_only_subnet;host_interface=$config.host_only_interface;
        allowed_ips=@($config.guests.desktop.ip,$config.guests.server.ip);port=8000;
        ip_assignment=$guestConfig['ip_assignment']}
    $manifest.versions=@{k6=$pre.k6;powershell=$PSVersionTable.PSVersion.ToString()}
    $manifest.clocks=@{before=(Get-Clock $config $GuestIP)}
    if ($manifest.clocks.before.uncertainty_s -gt 1) { throw 'Clock uncertainty over 1 s' }
    $drive=Get-Volume -FilePath $directory
    if ($drive.SizeRemaining -lt 2GB) { throw 'Less than 2 GiB free' }
    Log 'Preflight passed; no VM settings changed.'
    if ($Mode -eq 'formal') { Log 'Stabilizing 120 s after confirmed reboot/login.'; Start-Sleep -Seconds 60; Start-Sleep -Seconds 60 }
    $manifest.timings.stabilized_utc=[DateTimeOffset]::UtcNow.ToString('o')
    $remoteTouched=$true
    $null=Invoke-Guest $config $GuestIP ".venv/bin/python -m scripts.guest_run prepare $remoteArgs --ip $GuestIP --allowed $($config.guests.desktop.ip),$($config.guests.server.ip) --subnet $($config.host_only_subnet)"
    $prepared=$true
    $health=Invoke-WebRequest -Uri "http://${GuestIP}:8000/health" -MaximumRedirection 0 -TimeoutSec 2 -NoProxy
    if ($health.StatusCode -ne 200 -or ($health.Content | ConvertFrom-Json).status -ne 'ok') { throw 'Health contract failed' }
    $hostProcess=Start-Logged pwsh @('-NoProfile','-File',"$PSScriptRoot/collect_host_metrics.ps1",'-OutputPath',(Join-Path $directory 'host.csv'),
        '-StopFile',$stopFile,'-AbortFile',$abortFile,'-K6PidFile',$pidFile,'-VolumePath',$directory,
        '-TargetIP',$GuestIP,'-HostInterface',$config.host_only_interface,'-DurationSeconds','500') (Join-Path $directory 'host-monitor')
    Wait-Monitored 2
    if ($Mode -in @('formal','pilot')) {
        $warm=Join-Path $directory 'warmup-profile.json'
        $warmProfile=@{schema_version=1;phase='smoke';frozen=$false;start_rate=$TrafficProfile.start_rate;vus=$TrafficProfile.vus;duration_s=20;
            request_timeout_s=2;graceful_stop_s=15;safety=$TrafficProfile.safety;
            stages=@(@{name='warmup';duration_s=20;target=$TrafficProfile.start_rate})}
        Write-JsonFile $warm $warmProfile
        $manifest.timings.warmup_start_utc=[DateTimeOffset]::UtcNow.ToString('o')
        $exit=Run-K6 $warm 'warmup' 'smoke'; $manifest.exit_codes.warmup=$exit
        $manifest.timings.warmup_end_utc=[DateTimeOffset]::UtcNow.ToString('o')
        if ($exit -ne 0) { throw 'Warm-up failed' }
        Start-Sleep -Seconds 30
    }
    $collectorCommand=".venv/bin/python -m scripts.guest_run collect $remoteArgs --interface $($guestConfig.guest_interface) --device $($guestConfig.guest_device)"
    $guestProcess=Start-Logged ssh (Get-SSHArguments $config $GuestIP $collectorCommand) (Join-Path $directory 'guest-ssh')
    $manifest.status='running'; $manifest.timings.baseline_start_utc=[DateTimeOffset]::UtcNow.ToString('o')
    Write-JsonFile (Join-Path $directory 'manifest.json') $manifest
    Wait-Monitored 30
    if ($guestProcess.HasExited) { throw 'Guest collector exited early' }
    Log "Starting $Mode event; raw output retained locally."
    $manifest.timings.event_launch_utc=[DateTimeOffset]::UtcNow.ToString('o')
    if ((Get-FileHash $runProfilePath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $manifest.profile_sha256) { throw 'Per-run profile changed before measured event' }
    $manifest.exit_codes.k6=Run-K6 $runProfilePath 'k6' $Mode
    $manifest.timings.k6_exit_utc=[DateTimeOffset]::UtcNow.ToString('o')
    # Always cover the full 15 s drain budget plus a 15 s observation tail.
    $elapsed=([DateTimeOffset]::UtcNow-[DateTimeOffset]::Parse($manifest.timings.event_launch_utc)).TotalSeconds
    Wait-Monitored ([int][Math]::Max(15,[Math]::Ceiling($TrafficProfile.duration_s+30-$elapsed)))
    if ($manifest.exit_codes.k6 -ne 0) { throw 'k6 failed; preserve partial data' }
    $manifest.status='completed'
} catch {
    $manifest.errors+= $_.Exception.Message
    if ($manifest.status -ne 'preflight_failed') { $manifest.status='aborted' }
    Log $_.Exception.Message
} finally {
    if ($k6Process -and -not $k6Process.HasExited) { Stop-Process -Id $k6Process.Id -ErrorAction SilentlyContinue; $k6Process.WaitForExit() }
    if ($hostProcess) {
        [IO.File]::WriteAllText($stopFile,'stop')
        if (-not $hostProcess.WaitForExit(15000)) { Stop-Process -Id $hostProcess.Id -ErrorAction SilentlyContinue; $manifest.errors+='host collector timeout'; $manifest.status='incomplete' }
        $hostProcess.WaitForExit();$manifest.exit_codes.host_collector=$hostProcess.ExitCode
    }
    if ($remoteTouched) {
        try {
            $null=Invoke-Guest $config $GuestIP ".venv/bin/python -m scripts.guest_run stop-collector $remoteArgs"
            if ($guestProcess -and -not $guestProcess.WaitForExit(45000)) { throw 'Guest collector cleanup timeout' }
            if ($guestProcess) { $manifest.exit_codes.guest_collector=$guestProcess.ExitCode }
            $manifest.clocks.after=Get-Clock $config $GuestIP
            $null=Invoke-Guest $config $GuestIP ".venv/bin/python -m scripts.guest_run finish $remoteArgs"
            $remote="$($guestConfig.guest_repo)/data/raw/$Mode/$ExperimentId/$PairId/$OSLabel-$RunId"
            $null=Invoke-Checked scp (Get-SCPArguments $config $GuestIP $remote $directory)
            $receipt=Get-Content -Raw (Join-Path $directory 'guest-receipt.json') | ConvertFrom-Json -AsHashtable
            foreach ($name in $receipt.Keys) {
                if ($name -notmatch '^[A-Za-z0-9_.-]+$' -or
                    (Get-FileHash (Join-Path $directory $name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $receipt[$name]) { throw "Transfer checksum failed: $name" }
            }
            Log "Guest export verified: $($receipt.Count) files."
        } catch { $manifest.errors+="cleanup/export: $($_.Exception.Message)"; $manifest.status='incomplete' }
    }
    $manifest.end_utc=[DateTimeOffset]::UtcNow.ToString('o')
    Write-JsonFile (Join-Path $directory 'manifest.json') $manifest
    $env:RUN_DIRECTORY=$directory
    # Validation before sealing; later validation verifies every sealed byte.
    try {
        $null=Invoke-Checked $Python @('-c','import os; from pathlib import Path; from scripts.common import write_json,seal; from analysis.validate import validate_run; p=Path(os.environ["RUN_DIRECTORY"]); write_json(p/"validation.json",validate_run(p,sealed=False)); seal(p)')
        $finalized=$true
    } catch { Write-Warning "Final validation/seal failed: $_" }
    Write-Host "Preserved run: $directory"
}
if ($manifest.status -ne 'completed') { exit 1 }
$validationPath=Join-Path $directory 'validation.json'
if (-not $finalized -or -not (Test-Path $validationPath) -or -not (Get-Content -Raw $validationPath | ConvertFrom-Json -AsHashtable).valid) {
    Write-Warning 'Collection completed but validation failed; preserve this attempt and inspect validation.json before proceeding.'
    exit 2
}
Write-Host 'Shut down this guest cleanly. Cool host at least 60 s and verify stable conditions before the next trial.'
