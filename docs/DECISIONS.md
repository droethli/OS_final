# Technical decisions

2026-12-02; implementation based on initial commit `eb651fc`. The owner authorized
committing and pushing the implementation to the existing `origin/main` so it can
be cloned into the VMs. Use `git rev-parse HEAD` for the full implementation SHA.
Experiment execution remains with the owner. Each decision applies to both editions.

| Decision | Rationale and effect |
|---|---|
| Promote the handoff documents into repository root/docs; keep original untracked handoff untouched and ignored | Initial repository contained only a README. No history or unrelated source was replaced. |
| Standard-library unittest, parsers, lifecycle, profile and archive tools; matplotlib only for plots | Small audit surface. All runtime and plot dependency versions, including transitives, pinned. Pip/setuptools bootstrap is tooling, recorded separately, not application dependencies. |
| Isolated CI venv on both runners; explicit interpreter for every dependency/test command; matrix fail-fast disabled | GitHub Windows run 46979925707 failed because the runner's preinstalled pipx 1.19.1 required packaging>=26.3 while the project pins packaging==25.0. Keep project pins and guest configuration unchanged, exclude unrelated runner packages, and let both OS jobs finish for independent diagnostics. |
| Flask 3.1.3 and Gunicorn 23.0.0; fixed read-once JSON fixture | Deterministic, stateless work with no edition branching. Price is integer cents; body capped at 2048 bytes. No synthetic CPU work. |
| k6 1.0.0 as a fixed tested version, rather than floating latest | Open arrival-rate executor, JSON gzip, scenario epoch and unique scenario iteration IDs verified locally. Both actual guests still require host smoke tests. |
| 2 workers, 4 threads, backlog 256, keepalive 5 s, timeout/graceful timeout 30 s | Exact proposed common configuration, no automatic tuning or access logs. Process start ticks and group ownership protect stop operations. |
| Host-only private IPv4 and exact two-address allowlist, direct Windows route verification, no redirects | No public target or scanning. No wildcard app listener. IPv4 only. Every collection mode requires only the selected VM running. |
| Explicit test-only loopback exception in k6 | Contract permits local synthetic CI smoke. Requires smoke profile, `SYNTHETIC_LOOPBACK=1` and exact `127.0.0.1`; cannot enable public targets or formal loopback. Real runner never sets it. |
| Common integer rates rounded positive half up; minimum 1, optional shared safety peak cap | Low C otherwise rounds to zero. Trapezoidal planned integral remains distinct from actual starts+drops. Every formal stage has the specified duration. |
| Freeze file stays under ignored `data/local`, anchored to a clean implementation commit and source hashes | Avoids a self-referential commit hash. Copy exact frozen profile to host/guests as an artifact; tag the existing implementation commit locally. Never commit a profile with a pretend capacity. |
| Freeze requires reviewed real pilot artifacts and two passing repeats at each selected OS boundary | Reviews document server crash/generator evidence that counters alone cannot determine. Invalid pilots remain in the evidence index. Old code or configuration pilots require a new experiment root and repilot. |
| Host monitor begins before warm-up; guest monitor starts before idle baseline | Host guardrails cover all traffic; guest monitoring covers idle/event/drain/tail. Host preflight checks available memory/storage before any traffic. |
| Always cover event + 15 s drain budget + 15 s observation | k6 may exit early when nothing remains. Runner waits the remaining budget; actual scenario epoch controls analysis. |
| Guest data are written locally and copied after timed work | No per-sample SSH. A second raw guest copy is retained. Transfer receipt checks every guest file before whole-run sealing. |
| Separate invocation ID for remote directory ownership | If a reused guest run directory rejects preparation, host cleanup cannot stop its existing collector/app or alter artifacts. |
| Explicit whole virtual block device in local configuration | Automatic root-device discovery supports simple partitions; device mapper requires manual whole-device selection. Never sum both mapper/partition and parent counters. Diskstats sectors are always 512 bytes. |
| SHA256 inventory after validation/logs close; subsequent validation writes externally | Preserves immutable bytes. Aborted runs also sealed. Editing a sealed manifest requires a separate amendment/review file and retained original. |
| Deterministic percentile interpolation, p95 min 20, p99 min 100; descriptive paired differences | Per-trial samples, then trial medians/ranges/IQR. No p-values or request-level independence assumptions at n=3 (owner revised the original n=5 plan). Recovery stays fixed at 10 s windows; insufficient n remains insufficient. |
| Guest monitor gaps limit mechanisms without automatically excluding customer outcomes | Cleanup/export-only failures may retain complete client outcomes. Aborted client sessions remain incomplete. Corrupt client files or unknown host limits block comparisons. |
| Manual VM power operations, reboot/login, security/backend, storage policy and thermal observations | Avoid changing host state. Per-run observation records supplement read-only automated checks. Other VM state and common VM settings are checked automatically. |

The implementation adds small helpers (`common.py`, guest lifecycle/metadata,
`make_profile.py`, `export_data.py`, `metrics.py`) to keep the prescribed scripts
auditable. The contract and research retain the original design and hypotheses;
the owner-authorized release revision below is explicitly annotated. One trailing
handoff space was normalized for Git checks. No additional scenario, OS tuning,
presentation or infrastructure was added.

Official implementation references: [k6 execution API](https://grafana.com/docs/k6/latest/javascript-api/k6-execution/),
[k6 gzip JSON output](https://grafana.com/docs/k6/latest/results-output/real-time/json/),
[Flask package release](https://pypi.org/project/Flask/3.1.3/),
and the original research reference register. These document APIs, not experiment findings.

## 2026-12-04: verified environment and authorized target revision

The owner supplied console evidence for both guests and **explicitly authorized**
revising the experiment from Ubuntu 24.04 LTS / Python 3.12 to **Ubuntu Desktop
and Server 26.04.1 LTS / CPython 3.14.4**. This supersedes the original release
choice in this document and the contract. H1–H6, default-service/kernel policy,
application and Gunicorn settings, four-request session, one shared arrival
schedule, pilot thresholds, formal pairs, raw data and scope controls remain.
There are no actual formal/pilot findings to migrate. A different later release,
code or profile requires a new experiment version and paired repiloting.

Schema 2 keeps SSH user/repository/IP/NIC/disk/VM name per guest. These are
operational identifiers, not different workloads or hardware allocation. Latest
Desktop evidence fixes static `.101` (earlier `.103` superseded), user `desktop`,
path `/home/desktop/OS_final`, VM `UBUNTUDESKTOP`; Server is `.102`, `server`,
`/home/server/OS_final`, `UBUNTUSERVER`. Both host-only NICs are `enp0s8` and whole
disks `sda`; Server uses LVM, so inverse lsblk traces root to its parent once.
Windows route checks use alias **Ethernet 3** and separately verify its adapter
description and host address/prefix. Null/unverified fields fail explicitly;
legacy global fields are rejected with a migration diagnostic. MACs, VM UUIDs,
Windows identifiers and unrelated VM details are not copied into source.

The owner reports equal 1 vCPU / 4 GiB / 25 GiB allocations. This is within the
original permission to choose equal laptop-appropriate hardware. At that revision,
blockers were connected NAT cables, extra adapter 3 (`intnet`), and different graphics
controllers (`vmsvga` vs `vboxsvga`). Corrections are manual with VMs off; preflight
continues to reject them. The other guest must be fully off in every mode,
including this laptop's demo. No VM power/security/kernel changes are automated.

Gunicorn now waits up to 15 s for health after owned startup, and cleans up its own
process on readiness failure. Profile execution uses the exact per-run snapshot;
changing an existing formal experiment's profile hash is rejected. Freeze stores
per-OS target/monitor mappings while enforcing identical 1 s / 5 s PSS cadence,
Python builds/runtime pins and physical/virtual hardware. Offline validation can
still read historical flat monitor mappings. No customer application or workload
logic was changed.

Only the analysis NumPy pin changes, from 2.2.6 to **2.3.5**, which provides
[Python 3.14 support](https://pypi.org/project/numpy/2.3.5/). Guest runtime pins stay
identical. Linux CI uses the exact guest Python 3.14.4; Windows CI continues to
verify the host analysis environment on Python 3.12. Both use isolated venvs.
A temporary Python 3.14.4 under `/tmp` is used for local software verification,
not to modify either VM or fabricate Ubuntu measurements.

Linux CI's Ubuntu 26.04 runner lacks an actions/setup-python 3.14.4 build. Use
uv 0.13.13 from PyPI in a temporary isolated target directory to create an exact
Python 3.14.4 venv, the same portable runtime method verified locally. An initial
setup-uv attempt also failed before tests because its release mirror lacked the
uv artifact. The PyPI bootstrap installs no global packages and avoids that
mirror. This changes CI provisioning, not the installed guest OS/Python, formal
validation or benchmark configuration.

## 2026-12-04: specific graphics-controller stability exception

After a reported Desktop smoke preflight failure (`vboxsvga` selected versus
`vmsvga` peer), the owner explicitly required those respective controllers for
stable VM operation and authorized this sole hardware exception. This supersedes
the earlier instruction to match controllers, not any other hardware control.
UBUNTUDESKTOP must use VBoxSVGA; UBUNTUSERVER must use VMSVGA; both must retain
128 MiB VRAM and disabled 3D. All other sanitized VirtualBox fields still match.

One source-controlled JSON record supplies the exact mapping to PowerShell and
Python. Local config expectations must agree with it. Preflight observes both
VMs even while the peer is powered off; manifests retain selected `vm`, full
`vm_by_os`, and `hardware_exception`. Freeze retains common fields separately
from per-OS fingerprints and the exact exception. Repeated pilots, formal
preflight and offline validation reject changed mappings or other hardware drift.
Historical artifacts remain readable under strict old checks, without rewriting
or retroactively accepting failed runs. Current-source pilots are still required.

The exception is informational provenance for eligible paired comparisons, not
a waiver of host/generator, missing-data, clock or accounting checks. Analysis
records controllers/exception ID and discloses a potential confound whose impact
is unknown and is not assumed zero. No OS-only causal attribution is justified.
Application, workload, hypotheses, protocol/collectors, thresholds and scope are
unchanged. Existing local data and the owner's failed smoke directories were
not modified. Testing and the review of remaining controls are recorded in
VERIFICATION.md; future actual VM execution remains the owner's task.

## 2026-12-04: final boundary/version corrections and three-pair protocol

The owner reports completed smoke and preliminary pilots at
`7c26e52cfb068df97248344188938bc3aed3fce0`. Two reported runs contained one
post-event start (cohort 60 / stage drain) that completed successfully but was
rejected by the old parser: `server-pilot_s20_20261204104802` (1,200 total
successes) and `desktop-pilot_d80_20261204110058` (4,800 total successes).
Server's reported 80/s run had 4,799 successes with in-event cohorts. These are
**owner-reported counters, not independently reanalyzed raw data** here. At 80/s,
reported host peaks were 43%/41% CPU, k6 peaks 5.08%/3.47%, host minimum available
RAM 4,147.31/5,107.46 MiB (Desktop/Server), no monitor errors or safety aborts.
They motivate targeted confirmation; they establish neither p95 eligibility nor
absolute maximum capacity. Full raw files are not present in this checkout.

The generator already records actual start cohorts correctly, including drain
starts. Leave the customer workload and instrumentation unchanged. Correct the
parser to retain bounded post-event starts/drop emissions without clamping.
Top-level event-cohort outcomes exclude them, `all_sessions` reconciles all raw
and summary counters/latency samples/HTTP requests, and separate late counts and
windows preserve their outcomes/timing. Pre-end arrivals completed during drain
remain event arrivals. Peak/recovery and internal stage boundaries retain their
definitions. Missing, malformed, noninteger, negative, out-of-budget and
incomplete data still fail. External reports retain separate measurement and
analysis provenance; sealed raw metadata/validation are never rewritten.

Parse both exact `k6 v1.0.0` and `k6.exe v1.0.0` spellings with optional normal
build text, rather than prefix matching. Both existing config formats remain
compatible; other versions/prefix tricks/prereleases are rejected. Preserve the
raw observed tool string in experimental metadata.

The owner explicitly reduced formal collection to **three pairs / six trials**,
D/S, S/D, D/S. Keep the 300-second event, hypotheses, graphics exception and every
other control. Freeze, profile validation, observations, dataset validation,
paired analysis and figure labels agree on three pairs. Individual differences,
median/range/IQR remain descriptive; reduced n=3 has very limited strength and
cannot support strong significance or equivalence claims.

Retain the two-passing-repeat and current-source gates: four fresh 80/s plateaus
(two per OS) at the final shared commit, with VUs taken from actual earlier 80/s
profiles. Do not restart 5–40. Historical reanalysis informs the candidate but
cannot relabel old SHA measurements as current-source freeze evidence. Rejected
historical attempts remain externally indexed evidence; every freeze input must
match current source, including retained failed attempts. Use a shared max_rate=80 so a C=80 reference yields
a jointly capped 80/s peak rather than an unconfirmed 120/s. If 80/s fails the
retained latency/host/coverage criteria, confirm a lower shared candidate.

Reliability review also confirmed that the runner could exit successfully after
post-collection validation failed. It now preserves the completed measurement
status/artifacts and returns exit code 2 for invalid/unsealed final validation,
so the manual helper stops. Source/commit, clocks, hardware/network isolation,
monitor cadence, ownership, raw seals, no-overwrite and reviewer requirements
remain. Explicit synthetic formal-protocol testing is permitted only with
`--fixtures` outside real formal paths; real/default validation and freezing
reject synthetic inputs. This permits exercising six-run logic without presenting
fixtures as formal measurements. No VM experiment or presentation is created.
