# Windows host and independent Ubuntu VM runbook

**Final execution pass:** the owner reports smoke/preliminary pilots complete and
authorizes **three formal pairs / six runs**. Follow [FINAL_RUNS](FINAL_RUNS.md)
for the shortest targeted 80/s confirmation, offline old-pilot reanalysis, freeze,
all six formal invocations and timestamped outputs. The general setup and initial
calibration examples below remain reference; do not restart the lower ladder.

Current owner-reported environment, 2026-12-04: Windows alias **Ethernet 3**,
VirtualBox adapter description **VirtualBox Host-Only Ethernet Adapter**, host
`192.168.56.1/24`, Server `192.168.56.102`, and Desktop **static
`192.168.56.101`**. The later Desktop console output supersedes the initially
reported `.103` address. No script scans for alternative addresses.

## Authorized target and remaining setup corrections

On 2026-12-04 the owner explicitly authorized revising **both** guests to
**Ubuntu 26.04.1 LTS / CPython 3.14.4**, preserving the workload, hypotheses and
all other controls. This replaces the earlier 24.04 / Python 3.12 target; it is
not a silent compatibility bypass. Preflight enforces the new exact runtime and
release and verifies the pinned installed dependencies on each guest.

Verified guest settings:

| Guest | VirtualBox name | SSH user / repository | Host-only IP / NIC | Whole root disk |
|---|---|---|---|---|
| Desktop | `UBUNTUDESKTOP` | `desktop`, `/home/desktop/OS_final` | static `192.168.56.101`, `enp0s8` | `sda`, 25 GiB, direct ext4 partition |
| Server | `UBUNTUSERVER` | `server`, `/home/server/OS_final` | static `192.168.56.102`, `enp0s8` | `sda`, 25 GiB, ext4 under LVM |

Both report Python 3.14.4; Server also confirmed that version inside `.venv`.
Both have 1 vCPU, 4 GiB RAM, 128 MiB VRAM and 3D off. The 2-vCPU / 40-GiB original
allocation was a proposal; retain the equal observed 1-vCPU / 25-GiB allocation
if space and pilot safety checks pass. Preserve the default partitioning/swap;
monitor `sda` once, not the LVM mapper plus its parent. Server reported kernel
`7.0.0-44-generic`; collect both actual kernels and keep each default choice.

**Before any automated collection:** shut down both guests and correct these
VirtualBox settings manually. Both currently have NAT cable 1 connected and an
extra adapter 3 on an internal network. Disable adapter 3, disconnect NAT cable 1
for collection, and leave only adapter 2 host-only connected. **Retain Desktop
`vboxsvga` / Server `vmsvga`**: the owner explicitly authorized these respective
controllers for stable operation. Both must have **128 MiB VRAM and 3D off**;
no other controller mapping is accepted. Confirm all other equal virtual hardware
using the read-only `showvminfo` commands. Do not modify unrelated VMs. Preflight
continues to block these conditions until corrected; no scripts rewrite VM,
Windows security or guest kernel settings. NAT remains available during prep.

The owner now reports automated smoke success and preliminary pilot counters on
both guests. Codex has not independently inspected the full raw files. The next
objective is final-source targeted confirmation and profile freeze, sequentially.
The owner reported a Desktop smoke preflight failure on controller equality.
Preserve that directory and every other failed attempt unchanged. The new
exception does not retroactively validate them. Its performance impact is unknown
and is not assumed zero; this controller difference is a potential confound.

## 1. Windows preparation and one shared source commit

Use PowerShell **7**. Commands assume a Windows checkout at
`C:\experiment\OS_final`; change that local path if needed. Install Git,
VirtualBox, Python 3.12 and PowerShell 7 during preparation if absent:

```powershell
winget install --exact --id Git.Git
winget install --exact --id Oracle.VirtualBox
winget install --exact --id Python.Python.3.12 --scope user
winget install --exact --id Microsoft.PowerShell
Get-Command git, ssh, scp, py, pwsh
$env:PATH += ';C:\Program Files\Oracle\VirtualBox'
Get-NetAdapter -Name 'Ethernet 3' | Select-Object Name, InterfaceDescription, ifIndex, Status
Get-NetIPAddress -InterfaceAlias 'Ethernet 3' -AddressFamily IPv4
VBoxManage list vms
```

The verified names are `UBUNTUDESKTOP` and `UBUNTUSERVER`; confirm them in the VM listing without recording UUIDs. Match alias `Ethernet 3`
to the stated description and host address. Do not change Windows security,
Hyper-V/VBS or kernel settings. OpenSSH Client must be available through Windows
optional features. Keep known-host verification enabled.

For a new checkout, run `git clone https://github.com/droethli/OS_final.git
C:\experiment\OS_final`. For an existing checkout use the following update path;
resolve any existing local edits before checkout, without deleting data:

```powershell
Set-Location C:\experiment\OS_final
git status --short
git fetch origin
$Sha=(git rev-parse origin/main).Trim()
git checkout --detach $Sha
git rev-parse HEAD
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install --no-cache-dir -r requirements-dev.txt
.venv/Scripts/python.exe -m pip check
New-Item -ItemType Directory -Force data/local, data/exports, results/generated | Out-Null
Invoke-WebRequest https://github.com/grafana/k6/releases/download/v1.0.0/k6-v1.0.0-windows-amd64.zip -OutFile data/local/k6.zip
Expand-Archive data/local/k6.zip data/local/k6
$env:PATH += ";$PWD/data/local/k6/k6-v1.0.0-windows-amd64"
k6 version
pwsh -NoProfile -File tests/test_powershell.ps1
.venv/Scripts/python.exe -m unittest discover -v
```

Do not overwrite an existing k6 archive/extraction needlessly; reuse the verified
local tool. Record exact Windows/Python/PowerShell/k6/VirtualBox versions and
backend, host CPU/RAM, storage/free space, power plan and observations.

## 2. Read-only guest inspection, then local configuration

Run these commands in **each guest console**, with only that VM running. They do
not start load. In the guest's actual repository directory:

```bash
cat /etc/os-release
python3 --version
whoami
pwd
ip -br -4 address
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
findmnt -n -o SOURCE,FSTYPE /
lsblk --inverse -o NAME,TYPE "$(findmnt -n -o SOURCE /)"
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

The configured disk is the whole underlying virtual disk, not a partition or
an LVM mapper. The owner verified `sda` for both guests, with Server root under
LVM. Confirm that before each experiment freeze. Desktop's static host-only
connection can be inspected with `nmcli -g GENERAL.CONNECTION device show enp0s8`
and `nmcli -f ipv4.method,ipv4.addresses,ipv4.gateway connection show '<connection name>'`.
Do not rewrite already working networking blindly.

On Windows, copy the verified template once. For an older schema-1 config, retain
a backup before replacing it; never overwrite it automatically:

```powershell
if (-not (Test-Path data/local/config.json)) { Copy-Item scripts/local_config.example.json data/local/config.json }
notepad data/local/config.json
$Cfg=Get-Content -Raw data/local/config.json | ConvertFrom-Json -AsHashtable
$Cfg.guests | ConvertTo-Json -Depth 10
# If migrating an old file, first back it up, then copy the schema-2 template.
# Copy-Item data/local/config.json data/local/config-before-schema2.json
# Copy-Item scripts/local_config.example.json data/local/config.json
```

Schema 2 has per-VM `ssh_user`, `guest_repo`, `ip`, `guest_interface`,
`guest_device`, `vm`, and `ip_assignment`. The shared host alias is `Ethernet 3`;
the adapter description is a separate verification field. The verified Server
login/path are `server` and `/home/server/OS_final`; Desktop uses `desktop` and
`/home/desktop/OS_final`. Update any observation only from new evidence.
Legacy global connection/device fields are rejected with a migration message.
Each guest also requires `expected_graphics_controller`: Desktop `vboxsvga`,
Server `vmsvga`. These values must match the reviewed source contract; editing
local expectations cannot authorize a different controller or disable checks.
To add only these fields to an existing schema-2 configuration without losing
other local settings, first make a new backup:

```powershell
$Backup="data/local/config-before-graphics-$(Get-Date -Format yyyyMMdd_HHmmss).json"
if (Test-Path $Backup) { throw 'Choose a fresh backup filename' }
Copy-Item data/local/config.json $Backup
$Cfg=Get-Content -Raw data/local/config.json | ConvertFrom-Json -AsHashtable
$Cfg.guests.desktop.expected_graphics_controller='vboxsvga'
$Cfg.guests.server.expected_graphics_controller='vmsvga'
$Cfg | ConvertTo-Json -Depth 20 | Set-Content -Encoding utf8NoBOM data/local/config.json
```

The `observed_ubuntu`/`observed_python` fields document discrepancies; they never
relax the required release or runtime checks.

## 3. Passwordless SSH and update each guest

While preparing the selected VM, verify its SSH host-key fingerprint against the
console output above before accepting the first Windows SSH connection. Generate
a dedicated user-owned key if needed, install its public half on each VM
sequentially, and unlock it with an available SSH agent for noninteractive runs:

```powershell
ssh-keygen -t ed25519 -f "$env:USERPROFILE/.ssh/os_experiment"
ssh-add "$env:USERPROFILE/.ssh/os_experiment"
# Desktop on; Server off. Verify the displayed host fingerprint before accepting.
Get-Content "$env:USERPROFILE/.ssh/os_experiment.pub" | ssh -p 22 desktop@192.168.56.101 'umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys; chmod 700 ~/.ssh; chmod 600 ~/.ssh/authorized_keys'
# Shut Desktop down, then start Server and verify its fingerprint.
Get-Content "$env:USERPROFILE/.ssh/os_experiment.pub" | ssh -p 22 server@192.168.56.102 'umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys; chmod 700 ~/.ssh; chmod 600 ~/.ssh/authorized_keys'
```

Run key generation and public-key append only once per key/guest. If the SSH agent
is unavailable, configure the normal Windows OpenSSH agent before batch use;
the runner does not enable or reconfigure host services. Add these entries to your
**private** `%USERPROFILE%\.ssh\config`, using the key path you created:

```sshconfig
Host 192.168.56.101
    User desktop
    IdentityFile ~/.ssh/os_experiment
    IdentitiesOnly yes
Host 192.168.56.102
    User server
    IdentityFile ~/.ssh/os_experiment
    IdentitiesOnly yes
```

For each guest while it alone is running, test batch login and read actual
release/runtime. A key needing a passphrase must already be unlocked in the agent:

```powershell
ssh -p 22 -o BatchMode=yes -o StrictHostKeyChecking=yes desktop@192.168.56.101 'cat /etc/os-release; python3 --version'
ssh -p 22 -o BatchMode=yes -o StrictHostKeyChecking=yes server@192.168.56.102 'cat /etc/os-release; python3 --version'
```

During preparation, install/update minimal prerequisites
inside each guest with NAT available, using the **same commands**:

```bash
sudo apt update
sudo apt install git python3 python3-venv openssh-server
sudo systemctl enable --now ssh
```

Update the existing repositories from Windows, sequentially (do not execute the
second SSH command until you have shut down the first guest and booted the other):

```powershell
$Sha=(git rev-parse HEAD).Trim()
ssh -p 22 desktop@192.168.56.101 "cd /home/desktop/OS_final && git fetch origin && git checkout --detach $Sha && python3 -c 'import sys; assert sys.version_info[:3] == (3,14,4), sys.version' && bash scripts/setup.sh && git rev-parse HEAD"
ssh -p 22 server@192.168.56.102 "cd /home/server/OS_final && git fetch origin && git checkout --detach $Sha && python3 -c 'import sys; assert sys.version_info[:3] == (3,14,4), sys.version' && bash scripts/setup.sh && git rev-parse HEAD"
```

The host and both guests must report the same full SHA. An offline alternative is
`git bundle create C:\experiment\OS_final.bundle HEAD`, scp that bundle to
`/tmp/OS_final.bundle` on each guest during prep, then `git fetch
/tmp/OS_final.bundle HEAD` and `git checkout --detach <HOST_FULL_SHA>`.

For an explicit compatibility inventory, run on each selected guest after the
source update: `cd /home/<actual-user>/OS_final && .venv/bin/python -m
scripts.guest_metadata`. Its JSON reports actual release/Python/build, dependency
mismatches, root filesystem/disk and NICs. Missing pins are reported, not hidden.
If the venv is absent, `python3 -m scripts.guest_metadata` can inspect the system
interpreter; its missing runtime-package diagnostics must be resolved before load.

## 4. Automated smoke: the next laptop objective

Finish configuration and resolve every blocker above. Disconnect NAT cable 1 on
both VMs, keep host-only adapter 2 connected, disable extra adapters, and power
off the other VM. A saved or paused VM is not a powered-off VM. Stop the manual
app from its own terminal with Ctrl+C before invoking the runner. To inspect a
conflicting listener, run `ss -ltnp '( sport = :8000 )'` in that guest; do not kill
arbitrary Python/Gunicorn processes. The runner refuses a busy port and owns only
the Gunicorn process group it starts.

```powershell
if (-not (Test-Path data/local/smoke01.json)) {
  .venv/Scripts/python.exe -m scripts.make_profile smoke --rate 1 --vus 4 --max-rate 5 --max-vus 8 --out data/local/smoke01.json
}
$SmokeStamp=Get-Date -Format 'yyyyMMdd_HHmmss'
$SmokePair="plumbing_$SmokeStamp"
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode smoke -GuestIP 192.168.56.101 -OSLabel desktop -RunId "smoke_d_$SmokeStamp" -PairId $SmokePair -ExperimentId prep02 -ProfilePath data/local/smoke01.json -ConfigPath data/local/config.json -OutputDirectory data/raw
# In Desktop console: sudo shutdown -h now
# Wait >=60 s; start Server alone.
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode smoke -GuestIP 192.168.56.102 -OSLabel server -RunId "smoke_s_$SmokeStamp" -PairId $SmokePair -ExperimentId prep02 -ProfilePath data/local/smoke01.json -ConfigPath data/local/config.json -OutputDirectory data/raw
.venv/Scripts/python.exe -m analysis.validate "data/raw/smoke/prep02/$SmokePair" --out "results/generated/smoke-validation-$SmokeStamp.json"
```

Gunicorn starts automatically, waits up to 15 s for its health contract, and is
stopped automatically in normal/failure cleanup using recorded PID identity and
invocation ownership. No separate server-start command is needed. The same
per-run profile bytes drive both guests, and the same app/config/locks execute.
Inspect both manifests, validation, raw points, host/guest samples and logs.
Rehearse interruption and export failures during smoke. Use new run IDs for every
retry; keep failed attempts. Clock uncertainty/drift must stay <=1 s. Unknown or
mismatched VM hardware, OS/runtime, code, target, disk, adapter or other-VM state
stops preflight. The script never switches to `.103`, a third NIC or a public URL.

## 5. Pilot calibration and common profile freeze (initial protocol reference)

For the current time-constrained final pass, use the four targeted 80/s
confirmations in [FINAL_RUNS](FINAL_RUNS.md), retaining the two-repeat rule and
all source-integrity/quality gates. Do not repeat the earlier low-rate ladder
unless the candidate fails and a lower boundary must be confirmed.

Only after both automated smokes pass, choose finite rate/VU caps from real host
headroom. Example values below are **not established safe limits**; substitute
joint reviewed caps and VUs, then use the same plateau profile on both guests:

```powershell
$MaxRate=80; $VUs=20; $MaxVUs=20 # examples only: establish from smoke and VU/host sizing
.venv/Scripts/python.exe -m scripts.make_profile pilot --rate 5 --vus $VUs --max-rate $MaxRate --max-vus $MaxVUs --out data/local/pilot5.json
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode pilot -GuestIP 192.168.56.101 -OSLabel desktop -RunId pilot_d5a -PairId rate5a -ExperimentId calibration01 -ProfilePath data/local/pilot5.json -ConfigPath data/local/config.json -OutputDirectory data/raw
# Shut down/cool down; boot Server alone, then:
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode pilot -GuestIP 192.168.56.102 -OSLabel server -RunId pilot_s5a -PairId rate5a -ExperimentId calibration01 -ProfilePath data/local/pilot5.json -ConfigPath data/local/config.json -OutputDirectory data/raw
.venv/Scripts/python.exe -m analysis.validate data/raw/pilot/calibration01 --out results/generated/pilot-validation01.json
.venv/Scripts/python.exe -m analysis.analyze data/raw/pilot/calibration01 --out results/generated/pilot-analysis01
```

Assess `pilot-last40.csv`: 60 s plateaus, starts in seconds 20–60 and outcomes
through drain. Increase jointly through 5/10/20/40/80 only while safe, refine near
the first failed plateau, and repeat each selected OS boundary at least twice.
Use unique profiles/run IDs/pair IDs; let host and guest recover between tests.
Do not infer capacity from a generator-limited run or discard failures. Verify
monitor overhead, actual VU use, dropped iterations, clock and resource traces.
Changing VUs, code/runtime, hardware or caps requires repiloting both.

Create ignored `data/local/pilot-reviews.json` after real review. This schema is
not evidence; include **every** actual pilot ID with truthful decisions/notes:

```json
{
  "physical_hardware_confirmed": true,
  "storage_and_backend_review": "Actual hardware, equal VM disks/controller/SSD policy, backend, installer/ISO, snapshots/Guest Additions, power, monitoring overhead and safety/VU evidence",
  "runs": {
    "ACTUAL_RUN_ID": {
      "no_host_or_generator_limit": true,
      "no_server_crash": true,
      "notes": "Actual supporting observations, warnings, failure classification and reasons"
    }
  }
}
```

```powershell
.venv/Scripts/python.exe -m scripts.freeze_profile data/raw/pilot/calibration01 --reviews data/local/pilot-reviews.json --experiment launch01 --vus $VUs --max-rate $MaxRate --max-vus $MaxVUs --out data/local/launch01-frozen.json
Get-FileHash data/local/launch01-frozen.json -Algorithm SHA256
git tag launch01-frozen
```

Freeze requires two actual passing repeats per selected boundary, equal exact
Python builds/runtime locks and virtual hardware under the exact graphics exception, verified static/reserved
addressing and one source commit. NIC and disk *names* may differ: per-OS mappings
are frozen separately; collection cadence stays identical at 1 s / 5 s PSS.
C is the lower observed sustainable reference, not a proven maximum. There is
one 300 s schedule, common VUs/caps/timeouts, and no OS-specific traffic scaling.
Formal profile-hash changes within an experiment are rejected before load.
Both controllers are observed in each manifest's `vm_by_os` and selected `vm`,
with `hardware_exception`. Freeze retains `hardware.vm_by_os`, the common fields
in `hardware.vm`, and `hardware.exception`. Formal checks compare each VM with
its own frozen record, including the powered-off peer's stored settings. Analysis
allows this exact difference and discloses it in trial/pair tables, metadata and
`limitations.txt`; it does not assume zero controller impact. Old pilots/frozen
profiles are not migrated to this source version. Keep them and calibrate both
guests again if any exist.

## 6. Formal trials — remain gated until real reviewed pilots exist

Reboot each guest per trial, log in idle, confirm no pending updates/reboot, AC,
unchanged backend/power policy and stable host. Other VM must be fully off.
Predeclare p01 D/S, p02 S/D, p03 D/S (six trials). Cool host >=60 s between
VMs. Write a fresh observation from actual checks before each trial:

```powershell
$Run='launch01_p01_d'
@{run_id=$Run;pair_index=1;position='first';clean_reboot=$true;idle_session=$true;
  on_ac=$true;no_pending_updates=$true;no_other_host_work=$true;backend_unchanged=$true;
  stable_baseline=$true;notes='Actual thermal/power/update observations and deviations'} |
  ConvertTo-Json | Set-Content -Encoding utf8 "data/local/$Run-observation.json"
pwsh -NoProfile -File scripts/run_benchmark.ps1 -Mode formal -GuestIP 192.168.56.101 -OSLabel desktop -RunId $Run -PairId p01 -ExperimentId launch01 -ProfilePath data/local/launch01-frozen.json -ConfigPath data/local/config.json -ObservationPath "data/local/$Run-observation.json" -OutputDirectory data/raw
```

For the second trial, use Server `.102`, `-OSLabel server`, a fresh
`launch01_p01_s` observation with `position=second`. Continue the exact same
command pattern with new run IDs and the predeclared sequence:

| Pair / index | First | Second |
|---|---|---|
| p01 / 1 | desktop `.101`, `launch01_p01_d` | server `.102`, `launch01_p01_s` |
| p02 / 2 | server `.102`, `launch01_p02_s` | desktop `.101`, `launch01_p02_d` |
| p03 / 3 | desktop `.101`, `launch01_p03_d` | server `.102`, `launch01_p03_s` |

Protocol stays 120 s stabilization, 20 s common low-rate warm-up, 30 s wait,
30 s idle baseline, 300 s event, 15 s drain budget and 15 s tail. Collectors record
actual times. Genuine poor performance/crashes/OOM are outcomes, not convenient
exclusions. Host/generator interference or incomplete client data require review;
preserve originals and use documented replacement pair IDs with the same original
pair index/order. No optional stopping or silent omission. A forced host/terminal
crash may bypass finally: recover from retained guest files into a separate copy,
record an amendment, and never overwrite a sealed trial.

## 7. Validation, graphs, lossless export and backup

```powershell
$ReportStamp=Get-Date -Format 'yyyyMMdd_HHmmss_fff'
$Analysis="results/generated/launch01-analysis_$ReportStamp"
.venv/Scripts/python.exe -m analysis.validate data/raw/formal/launch01 --out "results/generated/launch01-validation_$ReportStamp.json"
.venv/Scripts/python.exe -m analysis.analyze data/raw/formal/launch01 --out $Analysis
.venv/Scripts/python.exe -m analysis.graphs $Analysis
.venv/Scripts/python.exe -m scripts.export_data data/raw --out "data/exports/all-phases_$ReportStamp.tar.gz"
Get-FileHash "data/exports/all-phases_$ReportStamp.tar.gz" -Algorithm SHA256
```

Use fresh derived/output names, retain all phases and failures, and read
`limitations.txt`. Warning-bearing trials require an external eligibility review
before paired comparisons. Supply `--reviews data/local/formal-reviews.json` to a
fresh analysis directory; the file is keyed by run ID with `comparison_eligible`
and an evidence-backed `reason`. It cannot repair corrupt/incomplete client data.
Never mix smoke/pilot/demo/fixtures with formal inference.

Copy archive, `.index.json`, frozen profile/reviews, observations and derived
results to independent storage, compare `Get-FileHash` there, then rehearse
extraction to a new folder and revalidate the extracted raw data. No upload is
automatic. Return archive/hash/index, profile, actual commit, validation, per-trial
and paired CSVs, figures and limitations for interpretation; no slideshow yet.
