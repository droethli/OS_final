# Does a server actually need a server operating system?

A local, paired experiment comparing default Ubuntu Desktop and Ubuntu Server
24.04 LTS under one simulated product launch. One Windows laptop runs k6 against
one VirtualBox guest at a time. Both guests use identical Flask code, pinned
dependencies, Gunicorn settings, virtual hardware and scheduled session arrivals.

**Development implementation; no Ubuntu edition results exist. Formal trials are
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
cloning without publishing, installation, smoke, pilot, freeze, ten formal trials,
validation, graphs and lossless export. Installations require network access only
during preparation. Measured runs use host-only networking with NAT disconnected.

For development on Linux with Python 3.12:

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
