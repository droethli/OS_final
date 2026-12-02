# Manual component equivalents (non-formal troubleshooting)

These commands expose the same components if orchestration fails. They are smoke
diagnostics, **not a substitute for a complete verified formal run manifest**.
Keep the results outside formal paths. Stop after diagnosis, fix/retest the
orchestrator and repilot if source changes. Verify host-only route/allowlist,
other guest off and NAT disconnected first, as in RUNBOOK.

On Windows PowerShell 7, with the app started using RUNBOOK's own-directory
`start_server.sh` command and the Linux collector running in a guest terminal:

```powershell
$Config=Get-Content -Raw data/local/config.json | ConvertFrom-Json -AsHashtable
$TrafficProfile=Get-Content -Raw data/local/smoke.json | ConvertFrom-Json -AsHashtable
. ./scripts/preflight.ps1
Invoke-Preflight $Config 192.168.56.101 desktop smoke $TrafficProfile .venv/Scripts/python.exe
$D=Join-Path $PWD 'data/local/manual-host-01'
New-Item -ItemType Directory $D | Out-Null
Get-Clock $Config 192.168.56.101 | ConvertTo-Json | Set-Content "$D/clock-before.json"
$MonitorArgs=@('-NoProfile','-File',"$PWD/scripts/collect_host_metrics.ps1",'-OutputPath',"$D/host.csv",'-StopFile',"$D/host.stop",'-AbortFile',"$D/host.abort",'-K6PidFile',"$D/k6.pid",'-VolumePath',$D,'-TargetIP','192.168.56.101','-HostInterface',$Config.host_only_interface,'-DurationSeconds','120')
$Monitor=Start-Process pwsh -ArgumentList ($MonitorArgs | ForEach-Object { '"'+$_+'"' }) -PassThru
$env:PROFILE=(Resolve-Path data/local/smoke.json).Path
$env:GUEST_IP='192.168.56.101'
$env:ALLOWED_IPS='192.168.56.101,192.168.56.102'
$env:RUN_ID='manual_smoke01'
$env:MODE='smoke'
$env:K6_NO_USAGE_REPORT='true'
$env:NO_PROXY='*'
$env:SUMMARY_PATH="$D/k6-summary.json"
$Load=$null
try {
  $Load=Start-Process k6 -ArgumentList @('run','--out',"json=$D/k6.json.gz",'workload/product_launch.js') -PassThru -RedirectStandardOutput "$D/k6.stdout.log" -RedirectStandardError "$D/k6.stderr.log"
  Set-Content "$D/k6.pid" $Load.Id
  while (-not $Load.HasExited) {
    if (Test-Path "$D/host.abort") { Stop-Process -Id $Load.Id; throw (Get-Content -Raw "$D/host.abort") }
    Start-Sleep -Milliseconds 250
  }
  $Load.WaitForExit()
  Set-Content "$D/k6-exit.txt" $Load.ExitCode
} finally {
  if ($Load -and -not $Load.HasExited) { Stop-Process -Id $Load.Id }
  Set-Content "$D/host.stop" stop
  $Monitor.WaitForExit()
}
Get-Clock $Config 192.168.56.101 | ConvertTo-Json | Set-Content "$D/clock-after.json"
scp experiment@192.168.56.101:/home/experiment/OS_final/data/local/manual-smoke-01/guest.jsonl "$D/guest.jsonl"
Get-FileHash "$D/guest.jsonl"
```

The manual example assumes the documented repository path without spaces. Inspect
collector errors and host safety counters while testing. End with the guest's
own-directory `stop_server.sh`. A crash/forced terminal close can interrupt these
manual steps too. Never delete preserved files or kill arbitrary matching names.
The full runner adds verified transfer receipts, schema/version/source/hardware
checks, baseline/warm-up/event/tail orchestration, manifests, final validation and
whole-run sealing that these diagnostics intentionally do not claim to provide.
