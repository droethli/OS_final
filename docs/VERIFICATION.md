# Development verification and laptop handback

Verified 2026-12-02. This is software verification, **not experimental evidence
about Ubuntu Desktop or Ubuntu Server**. No pilot, formal or demonstration trials
have run on the target laptop, and no frozen capacity/profile has been produced.

Environment: Linux development workspace, CPython 3.12.11, local `.venv` with
all pinned runtime/analysis packages installed and `pip check` passing. Portable
k6 **1.0.0** (`41b4984b75`, Go 1.24.2, linux/amd64) and PowerShell **7.4.6** were
downloaded to `/tmp` for verification; nothing installed globally. Existing
VirtualBox CLI is 6.1.50, but `/dev/vboxdrv` is absent, so it cannot run the two
VMs here. Windows, native Windows counters, the laptop hardware and the actual
Ubuntu guests are unavailable.

## Commands actually executed

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check --no-cache-dir -r requirements-dev.txt
.venv/bin/python -m pip check
MPLCONFIGDIR=/tmp/os-experiment-tools/mpl \
  K6_BINARY=/tmp/os-experiment-tools/k6-v1.0.0-linux-amd64/k6 \
  .venv/bin/python -m unittest discover -v
XDG_CACHE_HOME=/tmp/os-experiment-tools/cache \
  XDG_CONFIG_HOME=/tmp/os-experiment-tools/config \
  XDG_DATA_HOME=/tmp/os-experiment-tools/share \
  /tmp/os-experiment-tools/pwsh/pwsh -NoProfile -File tests/test_powershell.ps1
python3 -m compileall -q application scripts monitoring analysis tests
for f in scripts/*.sh monitoring/*.sh; do bash -n "$f"; done
git diff --check
.venv/bin/python -m monitoring.collect_metrics \
  --out data/local/development-linux-collector.jsonl --interface lo \
  --device unavailable_fixture_device --duration 3
```

The sandbox initially denied dependency DNS and all socket creation. Authorized
downloads and local socket tests were rerun with the necessary execution access.
PowerShell's cache/config/data directories were redirected to `/tmp`, because
home directories are read-only here. Those environment restrictions are not
guest performance measurements. The final live suite ran outside the socket
restriction and passed; it did not send benchmark traffic to a public address.

## Observed results

**28 Python tests passed in 17.698 s, zero skipped, zero failures** in the final
full suite. This includes:

- Fixed homepage/product/availability/health, deterministic confirmations,
  invalid JSON/IDs/quantities/types/extra fields/body sizes and method handling.
- Live Gunicorn with the common configuration and two workers; concurrent
  independent previews; own-process start/stop, conflict refusal, absent/reused
  PID protection and remote invocation ownership.
- k6 open-arrival synthetic loopback sessions, exact four-request successful
  accounting, public-target rejection, semantic fail-fast behavior and fixed
  2 s timeout classification. Usage reporting/proxies are disabled for traffic.
- Shape/duration/integral/half-up rounding, input/cap/address guards, shared lower
  capacity using two distinct observed passing IDs, and freeze rejection without
  actual physical hardware or with synthetic pilot fixtures.
- Linux CPU tick units/duplicate accounting, active seconds, sector byte units,
  PSI units and excluded CPU full, counter reset/missing data and actual /proc
  reading. Three live collector CLI samples had advancing monotonic timestamps;
  the deliberately unavailable device was null with explicit errors.
- Raw gzip parsing, malformed/truncated records, missing counters, unfinished
  sessions, drops/offered versus HTTP accounting, sparse percentiles, zero
  denominators, cohort recovery, incomplete/duplicate pairing, missing guest
  samples and visibility of failed preflight/bad manifests.
- Fixture-mode gates, per-trial/window/stage/paired tables, PNG/SVG generation
  with synthetic watermark, checksum modification detection, and archive/index
  creation with no-overwrite behavior. Test artifacts stayed in temporary
  directories and were removed by test cleanup; no result figures were committed.

After final allowlist hardening, `python -m unittest tests.test_profile -v`
was rerun: all four tests passed in 0.006 s, including rejection of an invalid,
public or off-subnet second allowlisted address before remote command assembly.

PowerShell 7.4.6 passed parsing of all scripts, identifier guards, a mocked
VirtualBox configuration parser/extra-NIC rejection, and synthetic host CSV unit/
writer plus changed-route abort checks. **These mocks do not verify actual
Windows CIM, NetTCPIP, Storage or VirtualBox behavior.** Python compile, shell
syntax, dependency consistency and tracked whitespace checks passed.

Issues caught during development and corrected include a test allowlist mistake,
formal missing-capacity handling, rapid-restart TIME_WAIT probe behavior,
detached process-handle cleanup, a mock's PowerShell script-scope error, visibility
of malformed/early-failure manifests, and ownership protection on rejected remote
directories. These were software defects/test issues, not benchmark outcomes.

The live Linux diagnostic is preserved (ignored) at
`data/local/development-linux-collector.jsonl`, with an explicit provenance file
`development-linux-collector-provenance.json`. It is actual development-environment
counter sampling, not a synthetic counter fixture or an Ubuntu edition result.
It is outside all formal/pilot/demo directories. No laptop raw data exist yet.
Sanitized metadata collection was also executed and checked for the actual
development Python/dependency versions, CPU/memory fields, source hashes and Git
SHA; its explicitly labeled wrapper is `data/local/development-linux-metadata.json`.
All local Markdown documentation links were checked and resolved successfully.

## Acceptance account

| Contract area | Implementation and verification | Remaining laptop work |
|---|---|---|
| Same app/runtime/server configuration | Locked dependencies, common code/config, unit/live Gunicorn tests | Clone one implementation SHA; verify identical actual Python build/dependencies and semantic smoke on both Ubuntu editions |
| Local open arrival-rate workload | Tested k6 success/failure/timeout, exact shape/integral/guards in tests | Windows k6 smoke and host-only route/redirect checks on both guests; no 300 s formal run performed here |
| Linux metrics | Raw /proc collector, units/reset/missing tests, live CLI timing | Correct root virtual disk/NIC; actual systemd/session/kernel/OOM access, PSS permissions, gaps and monitor overhead in both pilots |
| Windows metrics | Native CIM/process/storage/route code, parser and synthetic writer/abort tests | Native counters, locale behavior, process IDs/CPU normalization, memory/disk guardrails and overhead on this Windows host |
| Orchestration | Preflight, own processes, invocation safety, clocks, timing, finally, transfer receipt/seal implemented; syntax/unit components verified | Full normal, interrupted, failed-SSH/export, conflicting-port, repeated-ID and safety-stop rehearsal against both actual guests; forced terminal kill cannot guarantee finally |
| Calibration/freeze | Constant plateau generation, last-40-s tables, repeated-boundary selection, source/hardware checks, frozen shape/gates | Actual CPU/RAM/SSD/backend/install policy, safe caps/VUs, reviewed passing repeats on each guest and common frozen profile; positive real-data freeze not executed |
| Validation/analysis | Fixtures cover malformed/missing/incomplete/duplicate/zero/drop/recovery/hash behavior; descriptive pairs/graphs/export tested | Review real host/generator limitations and invalid/replacement pairs; validate actual data and choose supported mechanism plots |
| CI/CD testing | First run exposed a Windows shared-environment dependency conflict; both runners now use explicit isolated venv interpreters; YAML parsing, venv isolation and pinned dependency checks passed locally | Current GitHub Actions run records the native runner outcome; no physical experiment is run by CI |
| Documentation/export/demo | Exact preparation/clone/install/run/export commands, schemas, protocol and demo guide provided | Rehearse commands on laptop, independently back up/restore raw archive and rehearse actual 3-minute demo |

## Required execution order and limitations

1. Clone the committed implementation from the existing repository, or transfer
   the exact host commit through the Git bundle in RUNBOOK. Clone/check out
   the same full SHA on Windows and both guests; record installed versions.
2. Establish actual physical/virtual hardware and default install choices. Verify
   direct host-only addresses, SSH keys/known hosts, NAT cables disconnected,
   the other VM powered off, clocks and native monitoring. Read-only checks do
   not automatically prove disk provisioning, SSD placement, backend, snapshots,
   clean reboot/login, thermal stability or unrelated host activity; record those.
3. Execute smoke, including normal/interrupt/failure/export rehearsals. Resolve
   any native Windows/VirtualBox incompatibilities in source and retest before
   proceeding. Software fixes require the same new SHA on all three machines.
4. Calibrate the same session plateaus on both guests. Set explicit joint safe
   rate/VU caps from real host headroom, measure monitoring overhead, review all
   failures and confirm passing boundaries twice. If the host limits traffic or
   no rate passes, capacity remains unestablished. Do not start formal work.
5. Freeze shared hardware/software/protocol/profile using preserved reviewed
   pilots, record profile hash/local tag, then perform the ten sequential formal
   trials with per-run reboot/observations and alternating pairs. Preserve all
   failures; changes start a new experiment version with both guests repeated.
6. Validate, review eligibility and incomplete pairs, analyze/graph real results,
   export all raw phases, verify backup/restore and return the evidence package.
   Rehearse the separate offline demo. No presentation has been created.

The runner guides manual VM power operations and relies on operator observations
for some controls. Bounded kernel OOM logs are attempted without elevation; access
failure is recorded and is not evidence of no OOM. No reliable temperature sensor,
physical disk-latency measurement, listener-queue tracing or dashboard is added.
The app has no durable storage workload. Sparse recovery windows remain
unresolved rather than changing definitions after formal data. Clock and sampler
resolution limit fine temporal attribution. The original five-pair plan (now
superseded by the three-pair revision below) was descriptive classroom
evidence; no request-level significance, universal OS capacity, GUI-only cause or
production extrapolation is supported. A host-limited experiment must say so.

Initial Git HEAD was `eb651fcf54f95c4db1a3b54a646c82344470afa8`, branch `main`,
remote `origin=https://github.com/droethli/OS_final.git`. The owner subsequently
authorized committing and pushing the implementation to that existing branch.
Use `git rev-parse HEAD` for the full implementation commit; the Git history is
the source of version identity. Original handoff and unrelated presentation/download
artifacts are preserved locally and ignored; no presentation content was read or
created. Raw data, venv and generated artifacts are ignored. No history rewrite,
VM creation or formal experiment was performed. Publication authorization covers
the source implementation; raw-data publication remains a separate owner action.

## 2026-12-04 follow-up: per-VM automation and approved 26.04.1 target

The owner supplied real console/configuration observations, then explicitly
approved revising **both** guests to Ubuntu 26.04.1 LTS / CPython 3.14.4. These
observations establish connection details and current configuration, **not pilot
or formal measurements**. Desktop static `.101` supersedes the earlier `.103`.
Both guest usernames/paths, VM names, NICs and whole disks are now represented in
the schema-2 template, without MACs, UUIDs or Windows identifiers. Root LVM maps to
its whole disk once. Scope, H1–H6, app/server/session logic and rate shape remain.

Implemented and checked: independent SSH and scp destinations, repositories,
interfaces and disks; correct alias `Ethernet 3` versus adapter description;
strict release/runtime/pin diagnostics; exact owned Gunicorn readiness/cleanup;
per-run profile snapshot and formal experiment profile-hash guard; per-OS frozen
monitor/target identifiers with common cadence; and only the selected VM running
in every collection mode. The old flat frozen-monitor schema remains readable
for historical data. Application and k6 source files and runtime pins are unchanged.
Only NumPy in the analysis lock moved to 2.3.5 for Python 3.14 support.

A standalone CPython **3.14.4** and fresh project venv were created under `/tmp`
using temporary uv 0.13.13; system Python and both VMs were untouched. Actual
commands executed included:

```bash
/tmp/os-experiment-tools/python/cpython-3.14.4-linux-x86_64-gnu/bin/python3.14 -m venv /tmp/os-experiment-tools/venv314
/tmp/os-experiment-tools/venv314/bin/python -m pip install --no-cache-dir -r requirements-dev.txt
/tmp/os-experiment-tools/venv314/bin/python -m pip check
MPLCONFIGDIR=/tmp/os-experiment-tools/mpl314 \
  K6_BINARY=/tmp/os-experiment-tools/k6-v1.0.0-linux-amd64/k6 \
  /tmp/os-experiment-tools/venv314/bin/python -m unittest discover -v
XDG_CACHE_HOME=/tmp/os-experiment-tools/cache \
  XDG_CONFIG_HOME=/tmp/os-experiment-tools/config \
  XDG_DATA_HOME=/tmp/os-experiment-tools/share \
  /tmp/os-experiment-tools/pwsh/pwsh -NoProfile -File tests/test_powershell.ps1
/tmp/os-experiment-tools/venv314/bin/python -m compileall -q application scripts monitoring analysis tests
for f in scripts/*.sh monitoring/*.sh; do bash -n "$f"; done
```

Observed full Python 3.14.4 suite: **33 tests passed, zero skipped/failures in
14.843 s**. This includes the five new configuration/runtime/missing-package/LVM/
per-OS-monitor tests and all existing labeled fixture/loopback checks. Dependency
check and compilation/shell checks passed. PowerShell parser plus synthetic host
and configuration/transport/alias/release/single-VM/common-profile tests passed.
An intermediate PowerShell fixture lacked its new required `k6_version`; the
fixture was corrected and checks passed. No validation requirement was bypassed.

The previous 3.12 development suite also passed 33 tests before the authorized
runtime revision; it is supplementary software evidence, not the guest runtime
claim. The updated CI uses exact Python 3.14.4 on Linux and Python 3.12 for the
Windows host analysis environment. Its native-platform result is recorded by
GitHub Actions for the pushed commit; local mocks do not prove real Windows
NetTCPIP/Storage/CIM/VirtualBox behavior.

**Requirements at that revision:** match graphics controllers (superseded by the
specific owner-authorized exception documented below), disable adapter 3 (`intnet` on both),
disconnect NAT cable 1 after setup, and fully power off every nonselected VM.
Preflight refuses saved/paused/running alternatives and checks running VM count.
Ensure normal batch SSH authentication, update all three checkouts to the same
new SHA, install identical guest pins and stop the manually managed app before
runner-owned startup. The 25 GiB / 1-vCPU observations are equal proposals to
confirm with the complete virtual hardware and host headroom before freeze.
No actual automated VM smoke, pilot, formal trial or demo was run by Codex.
The exact sequential commands and complete path to pilot/freeze/formal/analysis/
backup are in RUNBOOK. Formal experimentation remains blocked until actual
reviewed pilot results establish the one shared profile.

CI follow-up for commit `828efce`: Windows native software checks passed. Linux
stopped before any test at `actions/setup-python`: no Python 3.14.4 binary was
available for its Ubuntu 26.04 runner. This is a tool-provisioning failure, not an
application or VM benchmark result. Linux CI now uses pinned uv 0.13.13 to create
an isolated exact-3.14.4 environment from portable CPython, matching the successful
local test method. Windows retains setup-python and its isolated host venv. The
Python/release gates and workload are unchanged. Final run outcome is recorded by
GitHub Actions for the follow-up commit.

The first portable-tool follow-up (`293560e`) also stopped before Linux tests:
setup-uv's release mirror did not provide uv 0.13.13 for Linux x86_64. Windows
checks passed again. The bootstrap now installs the same pinned uv package from
PyPI into a runner-temporary `--target` directory, matching the successful local
method without installing global dependencies. These two provisioning failures
are retained here; neither is a VM performance observation.
The revised PyPI `--target` bootstrap was executed locally in a fresh `/tmp`
directory and successfully created a seeded, isolated CPython 3.14.4 venv.

Verified GitHub Actions result: [run 47366870381](https://github.com/droethli/OS_final/actions/runs/47366870381),
implementation commit `e14c0231eca6e68a340fde211456901cda7ef0bd`, **passed both
Linux (exact Python 3.14.4) and Windows (host Python 3.12) jobs**. Both dependency,
Python and PowerShell checks passed; Linux shell syntax and the dedicated k6
synthetic loopback integration also passed. The runner emitted nonblocking
Node.js 20 deprecation notices for checkout/setup-python actions and ran those
actions on Node.js 24. These are CI tooling notices, not benchmark limitations.
There is no actual VM smoke result yet. Local `main` was pushed normally to the
existing remote without rewriting history; private UML/raw/local artifacts stay
ignored. See the current commit's Actions run for subsequent documentation checks.

## 2026-12-04 follow-up: authorized graphics-controller exception

Owner-reported evidence: automated Desktop smoke stopped at preflight because
Desktop `vboxsvga` differed from Server `vmsvga`. The owner then explicitly
authorized these respective controllers for stable operation, both with 128 MiB
VRAM and 3D off. The earlier requirement to match graphics controllers is
superseded. The failed smoke artifacts were not supplied here, inspected or
rewritten. Keep them on the laptop and use the fresh IDs in RUNBOOK section 4.

PowerShell and Python consume one reviewed JSON exception. Both observed VM
fingerprints and the authorization are retained in manifests, frozen profiles and
derived metadata. Pilot repeats and freezing reject any other hardware difference
or changing pair. Formal preflight checks each OS's frozen controller and all
shared settings, including the powered-off peer. Offline validation and analysis
recognize only this mapping; paired hardware drift disables paired effects.
Historical flat profiles remain strict. The limitation report states the unknown
graphics confound and makes no zero-impact or isolated OS-effect assumption.

Review of the remaining preflight controls found no exception needed elsewhere:

| Control | Retained behavior |
|---|---|
| VM isolation | Exactly the selected VM running; peer fully powered off; no unrelated running VM |
| Network topology | Adapter 1 NAT with cable off, adapter 2 host-only with cable on; no extra NICs or forwarding |
| Target/route | Exact two private IPv4s, verified subnet/host address, Ethernet 3 alias and adapter description, direct route, ports 8000/22, no redirects |
| Other VM hardware | Same required inventory and equality for every field except the specified controller; VRAM 128 MiB and 3D off explicitly enforced |
| Guest compatibility | Ubuntu 26.04.1 LTS, CPython 3.14.4, pinned dependencies, ext4, configured NIC and single whole root disk; reboot-required check |
| Source/workload | Same host/guest Git SHA and source hashes; immutable per-run profile; formal clean frozen SHA/profile/runtime/build and per-OS kernel/target/monitor checks |
| Host/data integrity | Memory/storage guardrails, clocks <=1 s, owned Gunicorn/collector cleanup, verified export/seals, finite timings, duplicate-ID/directory rejection |

Disk format/provisioning/size, host SSD location, snapshots, Guest Additions,
installer/ISO and backend policy remain manual review items before calibration
and freeze, as already documented. This exception does not automate or waive
those checks. The controller effect cannot be isolated by this design.

Actual local commands (temporary tools only, no global installation):

```bash
MPLCONFIGDIR=/tmp/os-graphics-tools/mpl314 \
  K6_BINARY=/tmp/os-graphics-tools/k6-v1.0.0-linux-amd64/k6 \
  /tmp/os-graphics-tools/venv314/bin/python -m unittest discover -v
XDG_CACHE_HOME=/tmp/os-graphics-tools/cache \
  XDG_CONFIG_HOME=/tmp/os-graphics-tools/config \
  XDG_DATA_HOME=/tmp/os-graphics-tools/share \
  /tmp/os-graphics-tools/pwsh/pwsh -NoProfile -File tests/test_powershell.ps1
/tmp/os-graphics-tools/venv314/bin/python -m pip check
/tmp/os-graphics-tools/venv314/bin/python -m compileall -q application scripts monitoring analysis tests
for f in scripts/*.sh monitoring/*.sh; do bash -n "$f"; done
git diff --check
```

Observed: **40 tests passed on CPython 3.14.4 in 14.331 s, zero skipped/failures**,
including seven new synthetic graphics/hardware/paired-analysis tests and the
existing labeled loopback Gunicorn/k6 success, semantic-failure and timeout tests.
PowerShell 7.4.6 parser/guard tests passed, including mutations of every retained
hardware field, wrong/swapped controllers, VRAM/3D, frozen drift, NAT cable,
extra NIC, missing inventory and forwarding. Dependency, compilation, shell and
Git whitespace checks passed. An intermediate PowerShell test reloaded preflight
and lost its VBoxManage mock; its read-only inventory call failed with an IPC
error. The mock was restored explicitly and the suite passed. No VM was started
and no benchmark traffic was sent to a guest. Initial focused Python checks also
passed on development Python 3.12 (23 tests before the last added regression).

The application, workload, both dependency locks, hypotheses, timing/thresholds,
raw counters and scope are unchanged. No real pilot, formal, demonstration or
automated VM smoke was executed here. No raw/local data was modified. Updated
source must be installed at one shared SHA on all three checkouts before new
smoke attempts, then current-source reviewed pilots must establish the common
profile before formal experimentation. CI runs software tests/fixtures only;
the final pushed commit's native-platform result is recorded in GitHub Actions.

Native CI verification for implementation commit
`d6cd6e94d42b2dd75906336719b0e9affadbc423`:
[GitHub Actions run 47379538124](https://github.com/droethli/OS_final/actions/runs/47379538124)
**passed Linux and Windows jobs**. Linux used exact CPython 3.14.4, passed Python,
PowerShell, shell, dependencies and dedicated k6 synthetic loopback checks;
Windows passed the applicable Python 3.12 host-analysis and PowerShell checks.
Linux-only Gunicorn tests are intentionally skipped on Windows. Existing
nonblocking action Node.js deprecation notices remain; no new CI failure or
unresolved software-test failure was observed. The subsequent documentation-only
commit records this outcome; its own run is available from the Actions history.
The implementation and test record were committed and pushed normally to the
existing `main`; no raw artifacts were committed or history rewritten.

## 2026-12-04 final pass: boundary accounting, Windows version and three pairs

The owner reports successful smoke/preliminary pilots at 7c26e52. No raw pilot
directory is present in this checkout; the affected IDs/counts and reported 80/s
host headroom are owner-supplied observations, recorded as such in DECISIONS.
No independent claim is made that old p95/coverage/eligibility have passed.

Corrected analysis accepts finite event/drain cohorts, retains actual boundary
starts, reconciles every raw/summary counter with `all_sessions`, and reports
post-event starts/drop emissions in `late_arrivals` and separate windows. It does
not rewrite points, clamp arrivals or mix late sessions into event-cohort success,
latency or recovery. The generator/customer code remains unchanged. Old sealed
pilots can be reanalyzed into new external reports with separate analyzer SHA/
hashes and original measurement SHA. Original `validation.json` stays unchanged.
Passing freeze evidence must still match the current clean source and repeat
the selected boundary twice per OS; historical successes cannot bypass that gate.

Exact k6 parsing accepts both executable-name spellings and both existing config
formats while rejecting wrong versions/prereleases/prefix lookalikes. The runner
now returns exit 2 if final validation fails, retaining measurement status/raw
artifacts. The three-pair protocol agrees across profile validation, freeze,
observations, dataset checks, individual paired effects, summaries and plots.
Three pairs have very limited strength; no strong significance claim is made.

Review covered target/route/version/hardware/source preflight; Linux collector
units/missing/reset/PSS/lifecycle; Windows sampler units, route/memory/disk guards,
PID identity and finite duration; raw point parsing, all/late/event accounting,
stage transitions/drain/drop/recovery; pilot reviews/repeats/source/freeze shape;
formal observation/order checks; pair completeness; analysis/graph labels;
unique IDs and exclusive outputs. Existing controls remain, including the exact
graphics exception, NAT off/no extra NICs/one VM, unprivileged owned Gunicorn,
identical code/workload/runtime, clocks, source hashes and verified immutable
export. No further confirmed blocking runtime defect was found in that review.
Native Windows/VirtualBox/SSH behavior still requires execution on the laptop.

Actual commands run:

```bash
MPLCONFIGDIR=/tmp/os-final-pass-mpl \
  K6_BINARY=/tmp/os-graphics-tools/k6-v1.0.0-linux-amd64/k6 \
  /tmp/os-graphics-tools/venv314/bin/python -m unittest discover -v
XDG_CACHE_HOME=/tmp/os-graphics-tools/cache \
  XDG_CONFIG_HOME=/tmp/os-graphics-tools/config \
  XDG_DATA_HOME=/tmp/os-graphics-tools/share \
  /tmp/os-graphics-tools/pwsh/pwsh -NoProfile -File tests/test_powershell.ps1
/tmp/os-graphics-tools/venv314/bin/python -m pip check
/tmp/os-graphics-tools/venv314/bin/python -m compileall -q scripts analysis tests
git diff --check
```

Observed full final suite: **43 tests passed on CPython 3.14.4 in 18.594 s,
zero skips/failures**. An earlier full pass before the freeze-assembly extraction
also passed 43 tests in 18.825 s. Focused regression checks passed 19 tests in
7.289 s. PowerShell 7.4.6 parser/guard tests passed, including exact k6 spellings
and negative version cases. All six PowerShell blocks in FINAL_RUNS were parsed
without executing any command. Dependency/compilation/whitespace checks passed.

New synthetic tests reproduce the 1,200/4,800 boundary shapes and 4,799 in-event
shape; verify unchanged seals; cover formal stage edges, exact/end-adjacent starts,
pre-end completion during drain, event/late drops and sparse recovery; and exercise
the production freeze assembly (software/hardware/monitor/target/protocol checks)
followed by six explicitly synthetic formal-shaped runs through validation,
paired analysis, PNG/SVG generation and checksummed export. Such fixtures require
explicit fixture mode outside real formal directories; default real-data tools
and real formal paths reject them. Freeze's actual-pilot/synthetic rejection gates
remain tested. Positive freezing of actual reviewed VM measurements has not been
executed here; it depends on laptop evidence. No synthetic output is a finding.

The shortest retained-gate calibration path is four targeted 80/s confirmations
on one final shared commit, not a lower-rate ladder restart. VUs come from actual
old 80/s profiles. A common administrative cap of 80/s keeps the nominal 150% peak
inside the newly confirmed range; it is not a measured maximum or a claim that
120/s is unsafe. If 80/s fails existing p95/host/coverage criteria, confirm a lower
common candidate. FINAL_RUNS contains all commands, truthful review/observation
prompts and timestamped outputs. Reduced n=3, capped peak, possible absence of
overload, host-sharing limits and the graphics confound remain explicit.

No application, customer workload, collector methodology, dependency lock,
hypothesis or hardware/network requirement changed. No raw data was edited,
no real VM experiments were run remotely, and no presentation was created.
CI verification is recorded for the pushed commit in GitHub Actions.
Final source-integrity review also retains the strict check for **every** pilot
input to freezing (including failed attempts), and rejects a missing commit.
Historical reanalysis remains an external report; no source-bridging exemption is
used. The dedicated current-source confirmation root avoids mixing revisions.
The strict final source-gate suite passed all 43 tests again in 18.899 s.
Runner finalization also requires successful validation **and** sealing before
returning success; a partial/failed seal cannot be mistaken for a valid run merely
because a validation file was written first.

Native [CI run 47400791145](https://github.com/droethli/OS_final/actions/runs/47400791145)
for `5c18f0e06a729d60cbc070a751de5a060d0a57e5` passed **both Linux (exact guest
Python 3.14.4) and Windows (host Python 3.12)**, including applicable Python,
dependency and PowerShell checks plus Linux shell and dedicated k6 loopback checks.
The final strict-source/finalization follow-up runs the same CI; its result is
available in Actions for the final handoff SHA. No source version is substituted
for actual VM evidence, and no unresolved local software-test failure remains.
