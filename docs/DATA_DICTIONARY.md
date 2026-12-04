# Data contracts (schema version 1)

Final protocol revision (2026-12-04): three pairs/six formal runs, order D/S,
S/D, D/S; `freeze.protocol.minimum_pairs=3`. Event duration remains 300 s.
Formal observation `pair_index` is 1–3. Descriptive outputs and figure labels
report the actual pair count with the very limited strength of n=3.

Boundary accounting: top-level `started/completed/success/failure/dropped` and
latencies describe the requested **event arrival cohorts** (or selected interval).
`all_sessions` contains global counts, offered/unfinished and successful/failed
latency sample counts, including post-event arrivals, for reconciliation against
all raw/summary/HTTP points. `late_arrivals` retains post-event counts, offered,
unfinished and first/last actual start timestamps in seconds relative to scenario
epoch. No cohort is clamped or discarded. Valid cohort labels are multiples of
10 within the finite event + 15 s drain budget. Late arrivals keep their own
`late_windows`, exported as `late-arrival-windows.csv`. Completions of pre-end
arrivals still contribute to their original event cohort and actual completion
throughput during drain; late-arrival completion throughput stays separate.
Dropped cohorts use actual emission time with the existing approximate attribution
limitation; post-event drops do not enter event success/recovery denominators.

External validation and `analysis-metadata.json` record `analysis_provenance`
(current analyzer commit, clean state and source hashes). Derived trial rows
retain `measurement_commit`, and metadata retains `measurement_commits`. These
never overwrite original measurement manifests, raw points, validation or seals.
Synthetic formal-protocol fixtures require explicit `--fixtures` and remain
outside every real `formal` directory; default real-data tools reject them, and
freezing always rejects synthetic pilots. Test figures are marked synthetic.

All JSON uses UTF-8 (readers tolerate BOM), finite numbers, UTC ISO8601, and
`null` for unavailable values. CSV uses an empty cell for NA. Counters containing
a genuine observed zero may be zero. JSONL is one complete object per line;
malformed/truncated points are errors, never silently skipped. `errors` or
`mechanism_warnings` explain missing data. No full environment, SSH material,
serial numbers, machine IDs or usernames are intentionally inventoried.

## Run identity and provenance

`manifest.json` contains `schema_version=1`, `phase` (`smoke|pilot|formal|demo`),
`synthetic=false` for laptop collection, `experiment_id`, `pair_id`, `run_id`,
`os` (`desktop|server`), `status`, start/end UTC, `exit_codes`, `errors`,
`deviations`, `timings`, `commit`, `clean`, `source_hashes`, `profile_sha256`,
`guest`, `preflight_guest`, `host`, `vm`, `vm_by_os`, `hardware_exception`, `monitoring`, `versions`, `clocks`, and
formal `observations`/`order`. IDs are <=64 ASCII letters/digits/underscore/hyphen.
Early failed preflight manifests intentionally lack unobserved fields and fail
measurement validation; they still preserve error/log evidence.

Status: `preflight_failed`, `running` (interrupted before finalization),
`completed`, `aborted`, or `incomplete` (cleanup/export). A completed k6 event with
only export failure may retain customer outcomes while limiting mechanisms.
Formal `order` is pair index 1–5, first/second position, planned OS sequence;
`observations` also records reboot/idle/AC/update/backend/host stability and notes.
Observation booleans must be supplied from actual human checks; source cannot
prove a clean reboot or thermal stability solely from counters.

`guest` is sanitized metadata: commit/clean, source hashes, exact Python version,
build/compiler, all runtime dependencies, kernel release, vCPU count, MemTotal
KiB, root filesystem, uptime s, reboot-required flag, baseline process/thread and
running service unit counts. `preflight_guest` preserves that initial fingerprint.
`baseline.json` repeats a snapshot after app warm-up before idle collection.
`host` records physical CPU model/cores/logical CPUs, RAM bytes, Windows build/version,
VirtualBox/k6 versions, power-plan observation and logical count. `vm` is the
selected guest's sanitized `showvminfo` subset. `vm_by_os` retains both observed
fingerprints under `desktop` and `server`, including each `graphicscontroller`.
`hardware_exception` is the exact reviewed record from
`scripts/hardware_contract.json`: authorization date/ID, controller mapping,
VRAM/3D requirements, stability reason and unknown-impact/confound limitation.
Desktop is `vboxsvga`, Server `vmsvga`, both `vram="128"`, `accelerate3d="off"`.
No other hardware difference is permitted. Manual disk/backend/installation evidence
lives in frozen `hardware.manual_review`; do not mistake that review for an
automated measurement. `monitoring` stores interface/device, 1 s interval and
5-sample PSS cadence. Version checks compare exact source/runtime/hardware and
each edition's frozen kernel without matching Desktop kernel to Server kernel.

Clock before/after objects: `host_epoch_s` = midpoint, `offset_s` = guest minus
host, `rtt_s`, `uncertainty_s` = RTT/2. Minimum-RTT sample of five SSH queries is
retained. Raw timestamps remain intact; guest alignment subtracts linearly
interpolated offset. Primary t=0 comes from k6 `scenario_epoch_ms`, not nominal
sample count, setup time, first HTTP completion or process launch timestamp.

`profile.json` is byte-for-byte copied input: schema/phase/frozen, start rate,
stages `{name,duration_s,target}`, total duration s, fixed timeout/graceful stop s,
VU allocation and explicit `safety.max_rate/max_vus`. Formal adds `capacity`,
highest confirmed boundaries, cap flag, experiment ID and `freeze`: commit,
source hashes, hardware, software, monitoring, pilot artifact hashes/reviews/
assessments and protocol. Stages are sessions/s; formal total is exactly 300 s.
Dimensionless `workload/profile.template.json` is design input, not runnable data.

New freezes store common fields **excluding** `graphicscontroller` in
`freeze.hardware.vm`, full fingerprints in `freeze.hardware.vm_by_os`, and the
exact authorization in `freeze.hardware.exception`. Each trial must match its
OS entry and both recorded fingerprints must match the frozen pair. Historical
flat profiles use their original strict equality check, with no retroactive
exception. Derived `per-trial.csv` and `paired.csv` identify controllers and
exception ID; `analysis-metadata.json` retains `hardware_exceptions`, and
`limitations.txt` explicitly discloses the unknown graphics confound. Recording
this authorized difference does not suppress unrelated warnings or validity gates.

## Client data

`k6.json.gz`: original gzip JSON lines from k6 1.0.0, Metric definitions and Point
records `{metric,type,data:{time,value,tags}}`. `k6-summary.json`: unmodified
handleSummary output. Raw/summary custom counts must agree. stdout/stderr and
process exit code are retained. Warm-up uses separate `warmup*` files and never
contributes to measured event summaries.

| Metric | Unit / meaning |
|---|---|
| `scenario_epoch_ms` | Gauge, actual scenario start Unix epoch milliseconds, emitted with sessions |
| `session_started` | Counter, once at iteration entry |
| `session_completed` | Counter, once after final check/failure handling |
| `session_success`, `session_failure` | Counter 1 for matching outcome, 0 for other; both observed even if all succeed/fail |
| `session_duration_ms` | Trend, all completed sessions, wall-clock start to final check |
| `successful_session_duration_ms` | Trend, successful sessions only |
| `failed_session_duration_ms` | Trend, failed sessions only; no points when no failures |
| `dropped_iterations` | Built-in unsent scheduled iterations, separate from HTTP errors |
| `http_reqs`, `http_req_failed` | Actual issued HTTP count; one boolean failed sample per issued request |
| `http_req_duration`, blocked, connecting, waiting | Built-in ms timings; duration excludes connection setup |
| `checks` | Semantic/status assertion samples |
| `vus`, `vus_max` | Observed allocated/used generator VU context |
| `iterations`, data sent/received | Completed iteration context and byte counters; iterations is not a start counter |

Session tags: `cohort` is the start-time 10 s bucket in seconds, `stage` is the
start stage, `endpoint` is one of four fixed paths. `reason` is bounded to
`none|timeout|network|http|semantic|script`. Session IDs are only in JSON bodies,
never tags/URLs. Drops are assigned by emission timestamp, approximate cohort.

Offered = started+dropped; completed = success+failure; unfinished = started−completed;
success fraction = success/offered, NA for offered=0. Failed/unfinished/dropped
sessions never become fast successful responses. Peak latency uses success raw
samples with start cohorts 100–160 s. Completion throughput uses emission time,
including drain separately. Planned = trapezoidal integral of rounded rates;
deviation tolerance max(2,1% planned). Identical schedule does not guarantee
identical delivered HTTP work. All counters are cumulative sums of point values.

## Linux guest JSONL

`guest.jsonl` retains `utc`, `epoch_s`, `monotonic_s`, `ticks_per_s`,
`page_size_bytes`, `interface`, `device`, raw groups below, app PIDs/PSS and errors.
`interval` is a convenience derivation; analysis recomputes from raw counters.

| Group | Raw values | Derivation / interpretation |
|---|---|---|
| `stat.cpu` | user/nice/system/idle/iowait/irq/softirq/steal ticks | Percent of sum of first eight deltas, aggregate guest capacity 0–100. Guest/guest_nice duplicate fields omitted. Active = user+nice+system+irq+softirq. |
| `stat.ctxt` | System context switches | Delta/actual monotonic seconds |
| `stat.procs_running/blocked` | Instantaneous task counts | System-wide, not app threads or throughput |
| `mem_kib` | All numeric meminfo fields | Primary MemTotal/Available/Free/Cached/SwapTotal/Free; KiB/1024 = MiB |
| `vmstat` | All cumulative kernel counters | pswpin/out pages/s, pgmajfault events/s; pages × recorded page size = bytes |
| `pressure` | some/full avg10/60/300 %, total microseconds for CPU/memory/I/O | Delta total/(elapsed seconds ×10000) = interval stall %. System CPU full retained raw, ignored in derivation. Missing resource/kind is NA. |
| `net` | rx/tx bytes and packets on selected interface | Delta/actual interval, includes all interface traffic |
| `disk` | Whole-device reads/writes, merged ops, sectors, time ms, in-flight, io/weighted ms | Sectors ×512 bytes, no partition/mapper double count; virtual disk activity, not physical SSD latency |
| `app_pids` | Current master and descendants | Observe changes/restarts, not a permanently assumed worker PID |
| `app_pss_kib` | Sum smaps_rollup Pss for current app tree, every fifth sample | NA if not sampled or permission denied, never summed RSS mislabeled PSS |

Negative deltas/reset/missing fields produce missing derived values plus errors.
CPU seconds = active tick delta/CLK_TCK, across event+drain interval endpoints,
then divided by successful event sessions. Includes OS/background/collector work.
Intervals crossing event boundaries have ~1-s resolution. Gaps >2 s prevent this
ratio. `guest_coverage` estimates observed interval coverage capped at 1.5 s per
sample, and reports max actual gap separately. <95% or long gaps limit mechanism
inference. Collector reads may take time; timestamps are sample-start times.

`system-info.txt`: one-time kernel config if accessible, sanitized cmdline UUIDs,
package versions, swap/filesystem, running services, session type/state, process
names/counts/resources. It does not store full command arguments or environment.
`server-errors.log`: Gunicorn errors/start/worker/shutdown observations, no access
log. `app-state.json`: own PID/start ticks for safe stop, not machine identity.
`monitor-errors.log`: collector stderr.
`kernel-events.log` records only a bounded, unprivileged kernel OOM-event query
since this run began, including permission/empty-query status; unavailable logs
are not evidence that no OOM occurred. Review incidental user IDs before sharing.
`guest-lifecycle.json` records actual guest preparation time and run provenance.

`guest-receipt.json` contains SHA256 for every
exported guest-local file (including baseline/app logs), verified after scp.

## Windows host CSV

`epoch_s`, UTC, elapsed `monotonic_s`; `host_cpu_pct` (all logical processors,
0–100), `available_mib`, `total_mib`, `disk_free_mib`. CIM class names avoid
localized performance-counter paths. Missing measurements are empty with an
`errors` reason. Critical memory/disk counter failure aborts for safety.
`route_interface` and `route_next_hop` retain the per-sample best route; a changed
interface or nonzero next hop stops traffic rather than following a new network.

For `k6` and `virtualbox`: stable `*_pids` (pipe-separated), cumulative
`*_cpu_seconds`, interval `*_cpu_pct` normalized by host logical processor count,
`*_working_mib`, `*_private_mib`. Newly started/terminated processes have no CPU
rate until a comparable interval. VirtualBox VM/headless PIDs are captured at
collector start; generator PID follows only runner-owned k6. VM Manager GUI is
not assumed to be guest CPU. Aggregate host CPU still includes unrelated work.
`abort_reason` records low host memory for 10 s, disk <2 GiB or critical counter
unavailability. CPU saturation flags ambiguity, not a guest failure.

## Validation, derived tables and figures

`validation.json` inside raw is the initial report before sealing. External
validation checks all hashes, schema/accounting, summary agreement, clocks,
status, sampling, pairing and warnings. `valid` concerns verifiable customer
outcomes; mechanism warnings remain visible. It does not automatically prove
absence of host interference. Review flags before using trials as capacity evidence.

Derived CSVs: `per-trial` keeps each identity/status/outcome and NA reasons;
`windows` keeps 10 s start-cohort SLO/latency/drop counts plus actual completion
rates and planned mean arrivals; `stages` recomputes from underlying samples;
`guest-timeseries` aligns raw-derived intervals; `paired` gives Server−Desktop
absolute and percent differences; `summary` gives per-OS n/median/min/max/Q1/Q3.
`paired-summary` aggregates paired deltas with n/median/min/max/Q1/Q3.
External analysis reviews retain explicit comparison eligibility and reasons;
warning-bearing runs require review before paired summaries or comparison plots.
`secondary-<run>.json` retains HTTP/VU/byte summaries. Percentile interpolation is
linear at `(n−1)q`, p95 suppressed if n<20 and p99 if n<100. Not an average of
window p95s. Pairing requires same experiment, unique OS/run IDs and common
profile/commit/phase; incomplete/invalid pairs are reported. No imputation or
significance claim. `limitations.txt` is part of every analysis.

PNG/SVG plots show identical axes, individual idle memory points, trial counts,
median time series with observed trial range, and formal stage markers. Pressure
series are generated only where real values exist. Synthetic plots require
explicit `--fixtures` and conspicuous watermark. Demo/pilot/formal labels remain.

`checksums.sha256` contains every closed run file except itself; inventory and
content mismatch are errors. Validation writes externally after seal. Archive
index stores a second archive-level SHA256, source/retrieval path and counts.

## Configuration schema 2 and revised guest target (2026-12-04)

Each `guests.desktop` / `guests.server` record contains independent `ssh_user`,
`guest_repo`, `ip`, `guest_interface`, `guest_device`, `vm`, and `ip_assignment`.
The host has distinct `host_only_interface` (Windows alias **Ethernet 3**) and
`host_only_adapter_description` fields plus `host_only_ip`/subnet. The actual
configuration remains ignored. Connection usernames/paths are operational setup
information, not application branching; they are not copied into outcome metrics.
`observed_ubuntu` and `observed_python` in the example are evidence notes, not
flags that bypass compatibility checks.

Guest inventory now reports `python_implementation`, exact OS `VERSION`, all
installed runtime pins (missing packages are null), `compatibility_errors`,
`network_interfaces`, `root_disks` and `monitor_inventory_error`. The revised
approved target is Ubuntu **26.04.1 LTS / CPython 3.14.4**; other versions produce
explicit diagnostics before traffic. Root disk discovery follows inverse lsblk
through partitions/LVM to the unique whole disk; it does not add their counters.

New frozen profiles store common cadence in `freeze.monitoring` and complete
identifier/cadence records in `freeze.monitoring_by_os`, with each run compared
against its own OS entry. `freeze.targets_by_os` records per-OS host-only targets
and verified static/reserved assignment; actual monitoring cadence and traffic
remain common. Legacy profiles' single flat `freeze.monitoring` stays readable.
Per-run profile copies, existing-experiment profile-hash guards, and sealed raw
checksums preserve workload equality and modification detection.
