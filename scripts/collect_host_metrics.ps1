param(
    [Parameter(Mandatory)][string]$OutputPath,
    [Parameter(Mandatory)][string]$StopFile,
    [Parameter(Mandatory)][string]$AbortFile,
    [Parameter(Mandatory)][string]$K6PidFile,
    [Parameter(Mandatory)][string]$VolumePath,
    [Parameter(Mandatory)][string]$TargetIP,
    [Parameter(Mandatory)][string]$HostInterface,
    [int]$DurationSeconds=500
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
[Threading.Thread]::CurrentThread.CurrentCulture=[Globalization.CultureInfo]::InvariantCulture
if (Test-Path $OutputPath) { throw 'Host output already exists' }
$logical=[Environment]::ProcessorCount
$watch=[Diagnostics.Stopwatch]::StartNew()
$previous=@{}; $lowSince=$null
$boxPids=@(Get-Process -Name VirtualBoxVM,VBoxHeadless -ErrorAction SilentlyContinue | ForEach-Object Id)
$writer=[IO.StreamWriter]::new($OutputPath,$false,[Text.UTF8Encoding]::new($false))
$header=$true
try {
    while ($watch.Elapsed.TotalSeconds -lt $DurationSeconds -and -not (Test-Path $StopFile)) {
        $begin=$watch.Elapsed.TotalSeconds
        $errors=[Collections.Generic.List[string]]::new()
        $available=$null; $total=$null; $cpu=$null; $free=$null
        $routeOK=$false; $routeInterface=$null; $nextHop=$null
        try {
            $route=Find-NetRoute -RemoteIPAddress $TargetIP | Select-Object -Last 1
            $routeInterface=$route.InterfaceAlias; $nextHop=$route.NextHop
            $routeOK=$routeInterface -eq $HostInterface -and $nextHop -eq '0.0.0.0'
        } catch { $errors.Add('host_route_unavailable') }
        try {
            $memory=Get-CimInstance Win32_OperatingSystem
            $available=[double]$memory.FreePhysicalMemory/1024
            $total=[double]$memory.TotalVisibleMemorySize/1024
        } catch { $errors.Add('host_memory_unavailable') }
        try { $cpu=(Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'").PercentProcessorTime }
        catch { $errors.Add('host_cpu_unavailable') }
        try { $free=[double](Get-Volume -FilePath $VolumePath).SizeRemaining/1MB }
        catch { $errors.Add('host_disk_free_unavailable') }
        $row=[ordered]@{ epoch_s=[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()/1000.0;
            utc=[DateTimeOffset]::UtcNow.ToString('o'); monotonic_s=$begin; host_cpu_pct=$cpu;
            available_mib=$available; total_mib=$total; disk_free_mib=$free;
            route_interface=$routeInterface;route_next_hop=$nextHop }
        $k6Pids=@()
        if (Test-Path $K6PidFile) { $k6Pids=@([int](Get-Content -Raw $K6PidFile)) }
        foreach ($kind in @('k6','virtualbox')) {
            $ids=if ($kind -eq 'k6') { $k6Pids } else { $boxPids }
            $items=@(foreach ($processId in $ids) { Get-Process -Id $processId -ErrorAction SilentlyContinue })
            $cpuSeconds=$null; $working=$null; $private=$null; $rate=$null
            if ($items.Count) {
                $cpuSeconds=($items | Measure-Object CPU -Sum).Sum
                $working=($items | Measure-Object WorkingSet64 -Sum).Sum/1MB
                $private=($items | Measure-Object PrivateMemorySize64 -Sum).Sum/1MB
                if ($previous.ContainsKey($kind) -and $cpuSeconds -ge $previous[$kind].cpu -and
                    ($ids -join ',') -eq $previous[$kind].ids) {
                    $rate=100*($cpuSeconds-$previous[$kind].cpu)/($begin-$previous[$kind].t)/$logical
                }
                $previous[$kind]=@{cpu=$cpuSeconds;t=$begin;ids=($ids -join ',')}
            }
            $row["${kind}_pids"]=$ids -join '|'; $row["${kind}_cpu_seconds"]=$cpuSeconds
            $row["${kind}_cpu_pct"]=$rate; $row["${kind}_working_mib"]=$working; $row["${kind}_private_mib"]=$private
        }
        $reason=''
        if ($null -ne $available -and ($available -lt 512 -or $available -lt .05*$total)) {
            if ($null -eq $lowSince) { $lowSince=$begin }
            if ($begin-$lowSince -ge 10) { $reason='host_memory_below_guardrail_10s' }
        } else { $lowSince=$null }
        if ($null -ne $free -and $free -lt 2048) { $reason='host_disk_below_2GiB' }
        if ($null -eq $available -or $null -eq $free) { $reason='critical_safety_counter_unavailable' }
        if (-not $routeOK) { $reason='target_route_left_approved_host_only_interface' }
        $row.abort_reason=$reason; $row.errors=$errors -join '|'
        $csv=@([pscustomobject]$row | ConvertTo-Csv -NoTypeInformation)
        if ($header) { $writer.WriteLine($csv[0]); $header=$false }
        $writer.WriteLine($csv[1]); $writer.Flush()
        if ($reason) { [IO.File]::WriteAllText($AbortFile,$reason); break }
        Start-Sleep -Milliseconds ([int][Math]::Max(1,1000-1000*($watch.Elapsed.TotalSeconds-$begin)))
    }
} finally { $writer.Dispose() }
