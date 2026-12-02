# Exact install-to-export commands

Run commands from the repository root. Examples assume Windows PowerShell **7**,
`C:\experiment\OS_final`, user `experiment`, guest repo `/home/experiment/OS_final`,
Desktop `.101`, Server `.102` on `192.168.56.0/24`. Verify/replace these values using
VIRTUALBOX_SETUP; they are not discovered laptop facts. Close host work during
measurements. All formal prerequisites below are mandatory.

## 1. Clone one implementation commit

The owner authorized publishing the implementation to the existing repository's
`main` branch. Clone it on Windows, record its full SHA, and use that exact SHA on
both guests. All experiment execution remains with the owner.

On Windows (create `C:\experiment` first if needed):

```powershell
git clone https://github.com/droethli/OS_final.git C:\experiment\OS_final
Set-Location C:\experiment\OS_final
$Sha=(git rev-parse HEAD).Trim()
git checkout --detach $Sha
git rev-parse HEAD
git status --porcelain
git bundle create C:\experiment\OS_final.bundle HEAD
New-Item -ItemType Directory -Force data/local, data/exports, results/generated | Out-Null
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install --no-cache-dir -r requirements-dev.txt
.venv/Scripts/python.exe -m pip check
Invoke-WebRequest https://github.com/grafana/k6/releases/download/v1.0.0/k6-v1.0.0-windows-amd64.zip -OutFile data/local/k6.zip
Expand-Archive data/local/k6.zip data/local/k6
$env:PATH += ";$PWD/data/local/k6/k6-v1.0.0-windows-amd64;C:\Program Files\Oracle\VirtualBox"
k6 version
pwsh -NoProfile -File tests/test_powershell.ps1
.venv/Scripts/python.exe -m unittest discover -v
Copy-Item scripts/local_config.example.json data/local/config.json
notepad data/local/config.json
```

Record Python, pip, k6, PowerShell, Windows, VirtualBox/backend, physical CPU/RAM,
SSD/free space and power policy. Config must name the **actual Windows interface
alias**, both exact guest IPs/VM names, common guest host-only interface and whole
virtual disk. `k6_version` is the tested prefix `k6 v1.0.0`. If Windows support
changes require code edits, test and commit them, then clone that new SHA on both
guests and repilot. The formal source and frozen profile must remain unchanged.

Clone/install identical source in each guest during preparation. From Windows:

```powershell
$Sha=(git rev-parse HEAD).Trim()
scp C:\experiment\OS_final.bundle experiment@192.168.56.101:/tmp/OS_final.bundle
scp C:\experiment\OS_final.bundle experiment@192.168.56.102:/tmp/OS_final.bundle
ssh experiment@192.168.56.101 "git clone /tmp/OS_final.bundle /home/experiment/OS_final && cd /home/experiment/OS_final && git checkout --detach $Sha && git rev-parse HEAD && bash scripts/setup.sh"
ssh experiment@192.168.56.102 "git clone /tmp/OS_final.bundle /home/experiment/OS_final && cd /home/experiment/OS_final && git checkout --detach $Sha && git rev-parse HEAD && bash scripts/setup.sh"
```

These are the same guest commands on both editions. The bundle contains the
exact host commit and permits offline source transfer. To clone directly from the
existing GitHub remote instead during preparation, replace bundle cloning
with `git clone https://github.com/droethli/OS_final.git`, then
`git checkout --detach <FULL_IMPLEMENTATION_SHA>` on host and each guest. The full
implementation SHA is the value of `$Sha` recorded on Windows; the initial
README-only repository SHA is not an implementation release. Never use a moving
branch during the experiment.

## 2. Smoke and inspect offline plumbing

Disconnect both NAT cables, keep host-only connected. Power off Server; boot and
log in idle on Desktop. Check key-based batch SSH. Return here for Server smoke
with Desktop off. The runner starts/stops its own app and collectors and performs
preflight; do not leave a manually started app bound to 8000.

```powershell
.venv/Scripts/python.exe -m scripts.make_profile smoke --rate 1 --vus 4 --max-rate 5 --max-vus 8 --out data/local/smoke.json
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode smoke -GuestIP 192.168.56.101 -OSLabel desktop -RunId smoke_d01 -PairId plumbing -ExperimentId prep01 -ProfilePath data/local/smoke.json -ConfigPath data/local/config.json -OutputDirectory data/raw
# Shut Desktop down from its console: sudo shutdown -h now
# Wait >=60 s, start Server, then:
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode smoke -GuestIP 192.168.56.102 -OSLabel server -RunId smoke_s01 -PairId plumbing -ExperimentId prep01 -ProfilePath data/local/smoke.json -ConfigPath data/local/config.json -OutputDirectory data/raw
.venv/Scripts/python.exe -m analysis.validate data/raw/smoke/prep01 --out results/generated/smoke-validation.json
```

The example smoke caps are plumbing limits, not calibrated rates. Inspect each
run's `validation.json`, `host.csv`, `guest.jsonl`, `k6-summary.json`, errors and
transfer receipt. Confirm four issued HTTP requests per successful session,
actual epoch, guest CPU/PSI/memory/interface/device, host process counters and
clock uncertainty. Host counters missing or too costly must be resolved before
calibration; local parser tests do not establish Windows compatibility.

Optional manual application/collector diagnosis on **either guest**, outside any
measured interval (set that guest's actual IP and interface):

```bash
cd /home/experiment/OS_final
IP=192.168.56.101
RUN_DIR=data/local/manual-smoke-01
mkdir "$RUN_DIR"
FIXTURE_SHA=$(.venv/bin/python -c 'from scripts.common import sha; print(sha("application/fixtures/catalog.json"))')
bash scripts/reset_experiment.sh --fixture-sha "$FIXTURE_SHA"
bash scripts/start_server.sh --ip "$IP" --allowed 192.168.56.101,192.168.56.102 --subnet 192.168.56.0/24 --directory "$RUN_DIR"
.venv/bin/python -c 'import urllib.request; print(urllib.request.urlopen("http://192.168.56.101:8000/health",timeout=2).read())'
.venv/bin/python -m monitoring.collect_metrics --out "$RUN_DIR/guest.jsonl" --interface enp0s8 --device sda --duration 5
bash monitoring/system_info.sh > "$RUN_DIR/system-info.txt"
bash scripts/stop_server.sh --directory "$RUN_DIR"
```

If interruption occurs, repeat only `stop_server.sh` for this directory; never
`pkill` other Python/Gunicorn processes. Stale identities/conflicting ports fail
explicitly. The manual files are diagnostics, not formal measurements.

## 3. Pilot both and establish safe common limits

Before calibration, choose finite local rate/VU caps from host RAM/headroom and
the smoke traces. The following is an **example command with operator-chosen
values**; `20` VUs and `80` sessions/s are not established safe on your laptop.
Replace them jointly before running if needed. Do not run it just because it is
printed. Do not raise limits when host guardrails stop traffic.

```powershell
$MaxRate=80   # replace after actual host/smoke review
$VUs=20      # replace after duration × peak-rate sizing + margin and RAM review
$MaxVUs=$VUs
.venv/Scripts/python.exe -m scripts.make_profile pilot --rate 5 --vus $VUs --max-rate $MaxRate --max-vus $MaxVUs --out data/local/pilot5.json
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode pilot -GuestIP 192.168.56.101 -OSLabel desktop -RunId pilot_d5a -PairId rate5a -ExperimentId calibration01 -ProfilePath data/local/pilot5.json -ConfigPath data/local/config.json -OutputDirectory data/raw
# Shutdown, cooldown, boot other guest. Repeat using the exact same profile:
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode pilot -GuestIP 192.168.56.102 -OSLabel server -RunId pilot_s5a -PairId rate5a -ExperimentId calibration01 -ProfilePath data/local/pilot5.json -ConfigPath data/local/config.json -OutputDirectory data/raw
.venv/Scripts/python.exe -m analysis.validate data/raw/pilot/calibration01 --out results/generated/pilot-validation-01.json
.venv/Scripts/python.exe -m analysis.analyze data/raw/pilot/calibration01 --out results/generated/pilot-review-01
```

Inspect all evidence; pilot capacity evaluation in freeze uses last 40 s start
cohorts, while the general pilot analysis shows whole plateaus. Repeat at 10, 20,
40, 80 only while safe; refine the boundary. Use new profile filenames, run IDs
and pair IDs for every attempt. Repeat each selected OS boundary at least twice
with the exact final VU allocation/caps/source/runtime/hardware. Wait for latency,
PSI, RAM and host conditions to recover or reboot before the next plateau. Keep
all invalid/failed pilots; they belong in the review, even if they cannot qualify.

Measure monitor overhead in pilot by observing collector host/guest CPU and
sampling lag, and if needed repeat the same pilot plateau with monitoring
disabled as an explicitly diagnostic pilot run. Preserve it and record why it
cannot qualify for freeze. Do not add a separate stress benchmark. If overhead,
host limitations or low recovery-window n cannot be resolved under the fixed
contract, document the blocker; do not invent capacity or change formal criteria.

Create `data/local/pilot-reviews.json` only after reviewing actual runs. This is a
schema example, **not evidence**; replace IDs and text with every real pilot ID:

```json
{
  "physical_hardware_confirmed": true,
  "storage_and_backend_review": "ACTUAL CPU/RAM/SSD; ISO hashes/choices; equal dynamic VDI sizes/controller; ext4; snapshot and Guest Additions policy; VirtualBox backend; monitor overhead; peak/VU sizing; host caps and power observations",
  "runs": {
    "ACTUAL_RUN_ID": {
      "no_host_or_generator_limit": true,
      "no_server_crash": true,
      "notes": "ACTUAL evidence: host CPU/RAM, k6 CPU/RAM, VU use/drops, errors/restarts, clocks and monitor lag; describe any warning and classification"
    }
  }
}
```

Use `false` for failed/limited observations and explain them. Freeze checks the
sealed artifacts itself; a positive review cannot make failed counters pass.

```powershell
.venv/Scripts/python.exe -m scripts.freeze_profile data/raw/pilot/calibration01 --reviews data/local/pilot-reviews.json --experiment launch01 --vus $VUs --max-rate $MaxRate --max-vus $MaxVUs --out data/local/launch01-frozen.json
Get-FileHash data/local/launch01-frozen.json -Algorithm SHA256
git tag launch01-frozen
scp data/local/launch01-frozen.json experiment@192.168.56.101:/home/experiment/OS_final/data/local/launch01-frozen.json
scp data/local/launch01-frozen.json experiment@192.168.56.102:/home/experiment/OS_final/data/local/launch01-frozen.json
```

Create `data/local` in each guest first if the manual diagnosis was skipped:
`ssh experiment@IP 'mkdir -p /home/experiment/OS_final/data/local'`.
The local tag does not publish anything. Preserve the profile, hash and reviewed
pilots together. The runner copies exact profile bytes into every formal run.

## 4. Formal gate and ten sequential trials

**Stop here until real hardware, both pilots, host safety/VU headroom, clock and
monitor support, passing reviewed boundaries, and shared profile are established.**
Rehearse failure cleanup/export in smoke before formal use. Minimum alternating
order is p01 D/S, p02 S/D, p03 D/S, p04 S/D, p05 D/S. Reboot each guest for each
trial. Do not boot the next guest until the other is shut down and cooldown >=60 s.

Each trial requires a newly written observation file named for its run ID. Fill
the booleans from actual observations immediately after reboot/login and verify
idle stability before running. Example for p01 first Desktop (not an assertion
that these conditions are true now):

```powershell
$Run='launch01_p01_d'
$Observation=@{
  run_id=$Run; pair_index=1; position='first'; clean_reboot=$true; idle_session=$true;
  on_ac=$true; no_pending_updates=$true; no_other_host_work=$true;
  backend_unchanged=$true; stable_baseline=$true;
  notes='Record actual thermal/power/update observations and any deviations here'
}
$Observation | ConvertTo-Json | Set-Content -Encoding utf8 "data/local/$Run-observation.json"
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode formal -GuestIP 192.168.56.101 -OSLabel desktop -RunId $Run -PairId p01 -ExperimentId launch01 -ProfilePath data/local/launch01-frozen.json -ConfigPath data/local/config.json -ObservationPath "data/local/$Run-observation.json" -OutputDirectory data/raw
```

After clean shutdown/cooldown, reboot/login Server, create its observation with
`run_id=launch01_p01_s`, `pair_index=1`, `position=second`, then run the same command
with `-GuestIP 192.168.56.102 -OSLabel server -RunId launch01_p01_s` and that file.
For all remaining trials, use this explicit execution table; substitute the row's
values into the same command and its freshly verified observation file:

| PairId / pair_index | Position | OSLabel | GuestIP | RunId |
|---|---|---|---|---|
| p01 / 1 | first | desktop | 192.168.56.101 | launch01_p01_d |
| p01 / 1 | second | server | 192.168.56.102 | launch01_p01_s |
| p02 / 2 | first | server | 192.168.56.102 | launch01_p02_s |
| p02 / 2 | second | desktop | 192.168.56.101 | launch01_p02_d |
| p03 / 3 | first | desktop | 192.168.56.101 | launch01_p03_d |
| p03 / 3 | second | server | 192.168.56.102 | launch01_p03_s |
| p04 / 4 | first | server | 192.168.56.102 | launch01_p04_s |
| p04 / 4 | second | desktop | 192.168.56.101 | launch01_p04_d |
| p05 / 5 | first | desktop | 192.168.56.101 | launch01_p05_d |
| p05 / 5 | second | server | 192.168.56.102 | launch01_p05_s |

The harness waits 120 s stabilization, starts the common app, warms it, collects
idle baseline, executes event and drains/observes. It exports only after timing.
Guardrails stop its own k6 process for host available memory below 512 MiB or 5%
for 10 s, free disk below 2 GiB, or missing critical safety counters. Ctrl+C also
enters `finally`; a forced terminal/Windows crash may prevent cleanup, so inspect
the guest and run the own-directory stop command before retrying. Preserve files
even if SSH/export fails. Recopy from the guest later into a **new recovery copy**
with an amendment, never edit a sealed original. Use new IDs after any failure.

Do not invalidate a run merely for genuine guest OOM/crash, high latency or slow
recovery. Review client/host validity separately from guest mechanism gaps. Do
not replace an unfavorable valid result. If a pair needs replacement, record its
reason and both original run IDs, use e.g. `p02replacement1`, keep `pair_index=2`
and the same alternating order, and rerun both after clean reboot/cooldown. The
analysis reports old/incomplete pairs; retain an external review specifying which
comparisons are justified. No silent exclusions or optional stopping.

## 5. Validate, analyze, graph and export

Run after timed collection, with a new output location each time:

```powershell
.venv/Scripts/python.exe -m analysis.validate data/raw/formal/launch01 --out results/generated/launch01-validation.json
.venv/Scripts/python.exe -m analysis.analyze data/raw/formal/launch01 --out results/generated/launch01-analysis
.venv/Scripts/python.exe -m analysis.graphs results/generated/launch01-analysis
New-Item -ItemType Directory -Force data/exports | Out-Null
.venv/Scripts/python.exe -m scripts.export_data data/raw --out data/exports/launch01-all-phases.tar.gz
Get-FileHash data/exports/launch01-all-phases.tar.gz -Algorithm SHA256
Copy-Item data/exports/launch01-all-phases.tar.gz E:\ExperimentBackup\
Copy-Item data/exports/launch01-all-phases.tar.gz.index.json E:\ExperimentBackup\
Get-FileHash E:\ExperimentBackup\launch01-all-phases.tar.gz -Algorithm SHA256
```

If validation flags host/generator ambiguity or you need a documented exclusion,
write an external `data/local/formal-reviews.json` keyed by run ID, e.g.
`{"ACTUAL_RUN_ID":{"comparison_eligible":false,"reason":"actual observed interference and evidence"}}`.
A positive `comparison_eligible:true` also requires a reason and cannot repair
corrupt/incomplete client data. Reanalyze into a **fresh** output directory with
`--reviews data/local/formal-reviews.json`; all trials remain in per-trial output,
and only reviewed eligible values enter paired summaries/plots. Default analysis
holds warning-bearing runs out of comparisons. Read and report every reason.

Replace `E:\ExperimentBackup` with an existing independent storage location. Back
up local reviews/observations and derived results too. Test archive extraction to
a fresh directory, then revalidate extracted raw directories. Keep originals.
Analysis refuses fixtures by default, retains invalid rows, disables pairing for
mixed profiles/commits/phases or incomplete/duplicate pairs, and omits missing
values rather than plotting zeros. Read `limitations.txt` before interpretation.
No findings are warranted until validity review; no slide creation is performed.

Return the archive/index/hash, frozen profile/reviews, validation, per-trial and
paired tables, secondary metrics, graphs, actual SHA and limitations for research
interpretation. Any push, repository publication or raw-data upload is a separate
owner-authorized action. No GitHub credentials or private course files are needed.
