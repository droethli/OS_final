# Final Windows execution path: confirmation and six formal runs

Run these in **PowerShell 7 on the Windows laptop**, from the repository root.
Codex has not run your VMs or inspected your raw pilots. Reported success at 80/s
is a candidate rate; latency, monitor coverage and reviews still determine passing.
No lower-rate ladder restart is needed. Keep all existing raw/failed attempts.

The retained freeze rule needs **two passing current-source pilots per OS**.
Four targeted 60-second 80/s confirmations are the shortest path under that rule.
Old 7c26e52 measurements can be reanalyzed, but cannot be relabeled as current
source or used to bypass the frozen-source gate. No application, customer sequence,
dependencies, hardware or network change is needed. The formal event remains
300 seconds; three pairs provide very limited statistical strength.

## 1. Update all three checkouts once, before confirmation

Keep one VM running at a time. NAT may be connected for fetch only; disconnect
its cable before collection. Preserve local edits/data; do not reset or clean.
Use the final handoff SHA if pinning explicitly instead of `origin/main` below.

```powershell
Set-Location C:\experiment\OS_final # use your existing Windows checkout path
git status --short
git fetch origin
git checkout --detach origin/main
if ($LASTEXITCODE -ne 0) { throw 'Resolve checkout errors before proceeding' }
$Sha=(git rev-parse HEAD).Trim()
# Desktop alone, during preparation:
ssh desktop@192.168.56.101 "cd /home/desktop/OS_final && git fetch origin && git checkout --detach $Sha && git rev-parse HEAD"
# Shut Desktop down; start Server alone, during preparation:
ssh server@192.168.56.102 "cd /home/server/OS_final && git fetch origin && git checkout --detach $Sha && git rev-parse HEAD"
```

All three full SHAs must agree. Do not update source again between confirmations
and the six formal runs. Dependencies are unchanged; do not upgrade guest packages
or reinstall/retune the VMs. Keep Desktop VBoxSVGA / Server VMSVGA, both 128 MiB
VRAM/3D off; every other hardware requirement remains. Disable adapter 3, disconnect
NAT cable 1, keep adapter 2 host-only, and power off all nonselected VMs. Existing
schema-2 config and either `k6 v1.0.0` or `k6.exe v1.0.0` config values work.

## 2. Reanalyze existing pilots without changing them

Keep this PowerShell session open so the variables remain available. Every output
below is new. An existing path is an evidence-preservation error, not a reason to
delete an old report. Original `validation.json`, manifest SHA and seals stay intact.

```powershell
$Python='.venv/Scripts/python.exe'
$Config='data/local/config.json'
$Stamp=Get-Date -Format 'yyyyMMdd_HHmmss_fff'
$Calibration="confirm80_$Stamp"
$Experiment="launch_$Stamp"
$PilotRoot="data/raw/pilot/$Calibration"
$PilotProfile="data/local/pilot80_$Stamp.json"
$Reviews="data/local/pilot-reviews_$Stamp.json"
$Frozen="data/local/$Experiment-frozen.json"
New-Item -ItemType Directory -Force data/local,results/generated,data/exports | Out-Null
& $Python -m analysis.validate data/raw/pilot --out "results/generated/old-pilot-validation_$Stamp.json"
# A nonzero status reports retained invalid attempts; inspect the new report.
& $Python -m analysis.analyze data/raw/pilot --out "results/generated/old-pilot-analysis_$Stamp"
Import-Csv "results/generated/old-pilot-analysis_$Stamp/pilot-last40.csv" |
  Format-Table run_id,os,started,success,success_fraction,p95_ms,drop_fraction
```

Inspect `all_sessions`, `late_arrivals`, `late-arrival-windows.csv`, errors and
monitor coverage. Event outcomes exclude actual post-event starts; all raw counters
still reconcile. Pre-end arrivals completed during drain retain their event cohort.
Analyzer commit/source hashes and original `measurement_commit` are separate.
Reanalysis is not evidence that every earlier invalid attempt is now valid.

## 3. Confirm only 80/s, twice per guest

Read VU settings from actual existing 80/s profiles, rather than inventing them.
If those profiles disagree, stop and select/review a common configuration before
confirmation. A common rate cap of **80** deliberately caps the later peak at the
tested rate. A nominal uncapped 150% peak would be 120/s and is not established here.

```powershell
$Seeds=@(Get-ChildItem data/raw/pilot -Recurse -Filter profile.json | ForEach-Object {
  $P=Get-Content -Raw $_.FullName | ConvertFrom-Json -AsHashtable
  if ($P.phase -eq 'pilot' -and $P.duration_s -eq 60 -and $P.start_rate -eq 80) {
    [pscustomobject]@{Path=$_.FullName;VUs=$P.vus;MaxVUs=$P.safety.max_vus}
  }
})
$Seeds | Format-Table
if (-not $Seeds.Count -or @($Seeds.VUs | Sort-Object -Unique).Count -ne 1 -or
    @($Seeds.MaxVUs | Sort-Object -Unique).Count -ne 1) { throw 'Review actual common 80/s VUs/caps first' }
$VUs=[int]$Seeds[0].VUs
$MaxVUs=[int]$Seeds[0].MaxVUs
$MaxRate=80
& $Python -m scripts.make_profile pilot --rate 80 --vus $VUs --max-rate $MaxRate --max-vus $MaxVUs --out $PilotProfile
if ($LASTEXITCODE -ne 0) { throw 'Profile creation failed' }
function Invoke-Confirm80 {
  param([ValidateSet('desktop','server')][string]$OS,[ValidatePattern('^[A-Za-z0-9_-]{1,16}$')][string]$Repeat)
  $IP=if ($OS -eq 'desktop') {'192.168.56.101'} else {'192.168.56.102'}
  pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode pilot -GuestIP $IP -OSLabel $OS -RunId "${Calibration}_${OS}_$Repeat" -PairId "rate80_$Repeat" -ExperimentId $Calibration -ProfilePath $PilotProfile -ConfigPath $Config -OutputDirectory data/raw
  if ($LASTEXITCODE -ne 0) { throw 'Preserved attempt failed; inspect its logs/validation before a fresh run ID' }
}
# Desktop alone, normal logged-in idle session; stop any manual app first.
Invoke-Confirm80 desktop a
Start-Sleep -Seconds 60 # verify stable host/guest before repeat
Invoke-Confirm80 desktop b
# Shut Desktop down; cool >=60 s, boot Server alone and let it settle.
Invoke-Confirm80 server a
Start-Sleep -Seconds 60
Invoke-Confirm80 server b
& $Python -m analysis.validate $PilotRoot --out "results/generated/$Calibration-validation.json"
& $Python -m analysis.analyze $PilotRoot --out "results/generated/$Calibration-analysis"
Import-Csv "results/generated/$Calibration-analysis/pilot-last40.csv" |
  Format-Table run_id,os,started,success,success_fraction,p95_ms,drop_fraction
```

Passing remains >=99% success/offered, <=500 ms successful-session p95, <=0.5%
drops, schedule/accounting/clock/coverage checks, no crash and reviewed exclusion
of host/generator limits. Counts alone do not establish this. If 80/s fails, retain
all evidence and confirm a lower common candidate twice on each guest; do not force
the freeze or repeat low-rate steps unnecessarily. Use fresh run IDs on any retry.

## 4. Review real evidence, then freeze

Read validation, last-40-second metrics and actual host/guest traces first. The
prompts below are attestations from your checks; answer `yes` only when supported.
Record the exact hardware/storage/ISO/backend/power/graphics policy and deviations.

```powershell
$Review=@{
  physical_hardware_confirmed=((Read-Host 'Actual physical/virtual hardware and controls confirmed? type yes') -ceq 'yes')
  storage_and_backend_review=(Read-Host 'Record actual disk/SSD/backend/ISO/Guest Additions/power/graphics and monitoring-overhead review')
  runs=@{}
}
Get-ChildItem $PilotRoot -Recurse -Filter manifest.json | ForEach-Object {
  $M=Get-Content -Raw $_.FullName | ConvertFrom-Json -AsHashtable
  Write-Host "Review $($M.run_id) in $($_.DirectoryName)"
  $Review.runs[$M.run_id]=@{
    no_host_or_generator_limit=((Read-Host 'Evidence excludes host/generator limitation? type yes') -ceq 'yes')
    no_server_crash=((Read-Host 'Evidence confirms no server crash? type yes') -ceq 'yes')
    notes=(Read-Host 'Actual supporting observations, warnings, failures and exclusion reasons')
  }
}
if (Test-Path $Reviews) { throw 'Review file exists; choose a new filename' }
$Review | ConvertTo-Json -Depth 30 | Set-Content -Encoding utf8NoBOM $Reviews
& $Python -m scripts.freeze_profile $PilotRoot --reviews $Reviews --experiment $Experiment --vus $VUs --max-rate $MaxRate --max-vus $MaxVUs --out $Frozen
if ($LASTEXITCODE -ne 0) { throw 'Freeze failed; inspect evidence, do not bypass' }
Get-FileHash $Frozen -Algorithm SHA256
Get-Content -Raw $Frozen
git tag "$Experiment-frozen"
```

Check C=80 only if supported, `peak_capped=true`, rates **4,20,80,80,20,4,4**,
300 seconds, `minimum_pairs=3`, order D/S,S/D,D/S, exact shared commit/runtime,
per-OS monitors and both graphics controllers. Keep the frozen file unchanged.
Do not push tags or data automatically. No formal run precedes a successful freeze.

## 5. All six formal runs

Reboot the selected VM for **every trial**, including consecutive trials on the
same OS. Desktop logged in idle, Server idle; all other VMs fully off. AC, fixed
power/backend, no updates/reboot pending or host/browser work. NAT off, no extra
NIC. The runner supplies the 120 s stabilization, 20 s warm-up, 30 s wait, 30 s
idle baseline, 300 s event, 15 s drain and 15 s tail, with automatic Gunicorn.

This helper records observations only after your explicit attestation. It never
boots/reconfigures a VM. Do not paste all six invocations unattended.

```powershell
function Invoke-FormalTrial {
  param([ValidateSet('desktop','server')][string]$OS,
        [ValidateRange(1,3)][int]$Index,
        [ValidateSet('first','second')][string]$Position,
        [ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Attempt='a')
  $Pair=('p{0:00}_{1}' -f $Index,$Attempt)
  $Run="${Experiment}_${Pair}_$OS"
  $Observation="data/local/$Run-observation.json"
  if (Test-Path $Observation) { throw 'Observation exists; use a documented fresh replacement pair/attempt' }
  if ((Read-Host "After fresh reboot/login and all controls above: type READY for $Run") -cne 'READY') { throw 'Not ready' }
  $Notes=Read-Host 'Record actual power/thermal/update/backend/idle observations and deviations'
  if ([string]::IsNullOrWhiteSpace($Notes)) { throw 'Actual observation notes required' }
  @{run_id=$Run;pair_index=$Index;position=$Position;clean_reboot=$true;idle_session=$true;
    on_ac=$true;no_pending_updates=$true;no_other_host_work=$true;backend_unchanged=$true;
    stable_baseline=$true;notes=$Notes} | ConvertTo-Json | Set-Content -Encoding utf8NoBOM $Observation
  $IP=if ($OS -eq 'desktop') {'192.168.56.101'} else {'192.168.56.102'}
  pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode formal -GuestIP $IP -OSLabel $OS -RunId $Run -PairId $Pair -ExperimentId $Experiment -ProfilePath $Frozen -ConfigPath $Config -ObservationPath $Observation -OutputDirectory data/raw
  if ($LASTEXITCODE -ne 0) { throw 'Preserved trial failed collection/validation; inspect before continuing' }
}
# Pair 1: Desktop, then Server. Reboot/login/idle before each call.
Invoke-FormalTrial desktop 1 first
# Shut Desktop down, cool >=60 s; boot Server alone.
Invoke-FormalTrial server 1 second
# Pair 2: Server first. Reboot Server again; cool/stabilize host.
Invoke-FormalTrial server 2 first
# Shut Server down, cool >=60 s; boot Desktop alone.
Invoke-FormalTrial desktop 2 second
# Pair 3: Desktop first. Reboot Desktop again; cool/stabilize host.
Invoke-FormalTrial desktop 3 first
# Shut Desktop down, cool >=60 s; boot Server alone.
Invoke-FormalTrial server 3 second
```

Preserve failures. If a pair needs replacement for a documented validity reason,
repeat **both** guests at the same index/order using `-Attempt b`, with fresh
observations; retain attempt a. External reviews must exclude invalid/confounded
attempts with evidence before comparison. Genuine poor performance is an outcome,
not grounds for replacement. Multiple eligible pairs at one index block paired
analysis. Three pairs are descriptive; no optional stopping or significance claims.

## 6. Validate, analyze, graph and export with new paths

```powershell
$ReportStamp=Get-Date -Format 'yyyyMMdd_HHmmss_fff'
$FormalRoot="data/raw/formal/$Experiment"
$Analysis="results/generated/$Experiment-analysis_$ReportStamp"
& $Python -m analysis.validate $FormalRoot --out "results/generated/$Experiment-validation_$ReportStamp.json"
# Nonzero includes retained failed/incomplete attempts; read diagnostics.
& $Python -m analysis.analyze $FormalRoot --out $Analysis
& $Python -m analysis.graphs $Analysis
Get-Content "$Analysis/limitations.txt"
Import-Csv "$Analysis/paired.csv" | Format-Table pair_id,metric,desktop,server,server_minus_desktop
Import-Csv "$Analysis/paired-summary.csv" | Format-Table metric,n,median,minimum,maximum,q25,q75
$Archive="data/exports/all-phases_$ReportStamp.tar.gz"
& $Python -m scripts.export_data data/raw --out $Archive
Get-FileHash $Archive -Algorithm SHA256
```

Warnings need a truthful external eligibility review. Write an ignored JSON keyed
by actual run ID, each with `comparison_eligible` and evidence-backed `reason`.
Reanalyze with `--reviews data/local/<your-review-file>.json` into another fresh
directory; then generate graphs there. This cannot repair corrupt/missing client
data. Plots show actual trial counts and the three-pair descriptive limitation.
Keep all raw phases, seals, frozen profile/reviews, observations, archive/index and
derived outputs; copy to independent storage and verify hashes. Return actual
evidence for interpretation. No slideshow or automatic upload is created.
