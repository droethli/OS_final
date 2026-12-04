# Does a server actually need a server operating system?

A local, paired experiment comparing default Ubuntu Desktop and Ubuntu Server
26.04.1 LTS under one simulated product launch. One Windows laptop runs k6 against
one VirtualBox guest at a time. Both guests use identical Flask code, pinned
dependencies, Gunicorn settings and scheduled session arrivals. Virtual hardware
is equal except for the specific graphics-controller exception described below.

The guest operating systems are specified below. Host hardware details are
owner-reported; installed OS builds and VM settings still require confirmation.

| Item | Operating system or hardware specification |
|---|---|
| Desktop guest OS | Ubuntu Desktop **26.04.1 LTS**, normal updated installation |
| Server guest OS | Ubuntu Server **26.04.1 LTS**, normal updated installation |
| Guest Python | **CPython 3.14.4** on both; exact builds and runtime pins must match before freeze |
| Windows host OS | **64-bit Windows** on an x64-based processor; exact edition, version and build pending confirmation |
| Processor model number | **Intel Core i5-1145G7**, 11th generation, rated at **2.60 GHz** |
| Installed host RAM | **16.0 GB**; **15.7 GB usable**, as reported by Windows |
| Laptop manufacturer and model | Not yet supplied; the processor model does not identify the laptop model |

Record each guest's exact Ubuntu ISO point release and installed kernel version,
along with the Windows edition/build and laptop model, before freezing the
experiment configuration. The commands are in [VirtualBox setup](docs/VIRTUALBOX_SETUP.md).

On 2026-12-04 the owner explicitly authorized revising both guests from the
original 24.04 / Python 3.12 design to **26.04.1 / Python 3.14.4**, preserving the
same application, workload, hypotheses and controls. The owner manually verified
the Orbit application and host-only network; **automated smoke is the next goal**.

The Windows host-only alias is **`Ethernet 3`**, distinct from its description
`VirtualBox Host-Only Ethernet Adapter`; host IP is `192.168.56.1/24`.
Desktop is now verified **static `192.168.56.101`**, superseding the earlier `.103`
report; its VM name/user/path are `UBUNTUDESKTOP`, `desktop`,
`/home/desktop/OS_final`. Server uses `192.168.56.102`, `UBUNTUSERVER`, `server`,
`/home/server/OS_final`. Both host-only NICs are `enp0s8` and whole disks `sda`;
Server's root is ext4 under LVM, so the collector counts the parent disk once.

[The schema-2 configuration template](scripts/local_config.example.json) records
those verified per-VM settings. Copy it to ignored `data/local/config.json`.
The owner authorized **Desktop VBoxSVGA / Server VMSVGA** for stability, both with
**128 MiB VRAM and 3D off**. Preflight checks each respective controller and keeps
every other hardware equality check. Both fingerprints and the exception are
recorded in manifests and frozen profiles. This is a potential confounding
variable with unknown performance impact; paired results cannot isolate an OS-only
effect. Before collection, disable adapter 3, disconnect the NAT cable, and power
off the other VM. Observed equal
allocations are 1 vCPU, 4 GiB RAM and 25 GiB disks. Preflight verifies the actual
release/runtime, code, virtual hardware, host alias/description, route and devices;
it reports discrepancies and stops. Gunicorn starts, waits for health and stops
automatically. Follow [the exact current runbook](docs/RUNBOOK.md).

Final protocol revision: **three formal pairs / six runs**, D/S, S/D, D/S;
each event remains 300 seconds. Smoke and preliminary 80/s pilot success are
owner-reported, not independently checked raw evidence here. The shortest current
path is two targeted 80/s confirmations per OS, then one shared capped profile.
Use [the final copy-and-paste execution guide](docs/FINAL_RUNS.md) for reanalysis,
confirmation, freezing, all six formal runs and unique output paths. Three paired
observations support descriptive comparisons with very limited statistical strength.

**Development implementation; no formal Ubuntu edition comparison exists. Formal trials are
blocked until actual laptop hardware, reviewed pilots on both guests and a shared
frozen profile are established.** Experiment scripts do not publish artifacts.

The application is a fictional notebook product and stateless reservation preview.
There is no database, real commerce, proxy, container, cloud service or separate
stress workload. Default kernels, swap, services and the logged-in idle Desktop
session are preserved. See the original [research](docs/RESEARCH.md) and
[implementation contract](docs/IMPLEMENTATION_SPEC.md).

```text
Windows: k6 + host collector + PowerShell runner
  → explicitly approved VirtualBox host-only IPv4:8000
Ubuntu guest: Gunicorn (2 gthread workers × 4 threads) → Flask → fixed catalog
  + unprivileged /proc collector → guest-local JSONL → post-run scp + checksums
Preserved raw artifacts → validation → per-trial/paired CSV → PNG/SVG
```

To install the app in either prepared Ubuntu guest, clone the repository, check
out the same full commit SHA on both guests, and run the common setup:

```bash
git clone https://github.com/droethli/OS_final.git
cd OS_final
git checkout --detach <SHARED_FULL_COMMIT_SHA>
bash scripts/setup.sh
```

Use the commit from the Windows host checkout for `<SHARED_FULL_COMMIT_SHA>`.
Setup installs dependencies; it does not start the app or run experiments.
Start with [VirtualBox and offline setup](docs/VIRTUALBOX_SETUP.md), then follow
the [copy-and-paste runbook](docs/RUNBOOK.md). The runbook includes matching-commit
cloning without publishing, installation, smoke, pilot, freeze, six formal trials,
validation, graphs and lossless export. Installations require network access only
during preparation. Measured runs use host-only networking with NAT disconnected.

For development on Linux with the guest's Python 3.14.4:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --no-cache-dir -r requirements-dev.txt
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -v
for f in scripts/*.sh monitoring/*.sh; do bash -n "$f"; done
# Optional installed/portable k6: activates the synthetic loopback workload test.
K6_BINARY=/absolute/path/to/k6 .venv/bin/python -m unittest tests.test_live -v
pwsh -NoProfile -File tests/test_powershell.ps1
```

Live integration requires permission to open loopback sockets. Test fixtures live
only in temporary directories, are labeled synthetic, and cannot be frozen.
PowerShell requires version 7 on Windows for the real orchestrator. CI checks
Linux/Windows code and synthetic fixtures; it performs no physical experiment and
has no deployment or publishing job.

Data are separated under `data/raw/{smoke,pilot,formal,demo}/`. Every run has a new
directory, raw k6 gzip points and summary, host CSV, guest JSONL, inventory,
manifest, logs, validation and SHA256 inventory. Raw data are ignored by Git and
remain on disk; [export and backup](data/README.md) are explicit. Empty, corrupt,
partial and low-sample measurements are never replaced with invented values.
Derived outputs go to a fresh `results/generated/` directory.

Read [methodology](docs/METHODOLOGY.md), [data dictionary](docs/DATA_DICTIONARY.md),
[technical decisions](docs/DECISIONS.md), [verification and remaining work](docs/VERIFICATION.md)
and [short demo guide](docs/DEMO_GUIDE.md). No slideshow is included.

If preflight fails, preserve its directory and use a new run ID after correction.
Check exact IP/subnet/interface mapping, known SSH host keys, disconnected NAT,
other guest powered off, matching Git SHA/source/runtime, free disk and collector
logs. Never disable security features or default services to make a run pass.
