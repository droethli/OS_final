# Phase 3 implementation specification for Codex

Status: research complete enough to implement; no code, VM tests or benchmark results have been produced by this handoff. Defaults below are engineering proposals to validate in pilots. The user owns hardware setup and authorizes GitHub actions. Never create the slideshow until actual formal data has been reviewed.

## Owner-authorized revision — 2026-12-04

The owner explicitly authorized **Ubuntu Desktop and Ubuntu Server 26.04.1 LTS,
CPython 3.14.4 on both guests**, replacing the original 24.04 / Python 3.12 target.
Both installed guests were reported at that release/runtime. All research
hypotheses, one-laptop design, unchanged application/Gunicorn/workload, identical
scheduled arrivals, pilot criteria, data preservation and formal gates remain.
Per-guest SSH users/repositories/NIC names/disk identifiers are operational mappings,
not per-OS workload or resource tuning. Freeze each mapping with identical sampling
cadence. The owner reports equal 1 vCPU / 4 GiB / 25 GiB disks; confirm full hardware
with the authorized graphics exception below before calibration. Disable adapter 3,
disconnect NAT cable 1 for collection and run only the selected guest, including demo.
Preliminary pilots at the preceding revision have now been owner-reported; preserve
their original provenance and reanalyze externally. Never merge future formal results with
an earlier release, code or frozen profile. Record actual kernels; do not match them.

### Specific graphics-controller exception — authorized 2026-12-04

The owner requires **UBUNTUDESKTOP: VBoxSVGA** and **UBUNTUSERVER: VMSVGA** for
stable VM operation. This supersedes only graphics-controller equality. Both
retain **128 MiB VRAM and 3D acceleration off**; all other virtual hardware must
match. Validate both respective controllers in every mode. A local configuration
cannot authorize another mapping. The reviewed machine-readable contract is
`scripts/hardware_contract.json`, included in source hashes.

Record both sanitized observed VM fingerprints and the exact exception in every
successful preflight manifest. Pilot repeats must retain that pair; freeze both
per-OS fingerprints and the exception. Formal preflight and offline validation
compare each VM with its own frozen record and all shared fields with the common
record. Historical flat profiles remain strict and receive no retroactive
exception. Preserve failed smoke attempts and use new run IDs. Source/hardware
changes require new calibration before a new freeze.

The graphics controllers are a **potential confounding variable**. Their impact
is unknown and must not be assumed zero. Paired analysis is allowed for these
documented configurations, with the controllers disclosed in derived metadata,
trial/pair tables and limitations. The comparison cannot isolate an OS-edition
effect from a controller effect. No extra arm, graphics benchmark, application
change, workload change or hypothesis change is authorized.

### Final authorized protocol revision — 2026-12-04

Under the owner's time constraint, formal experimentation now uses **three pairs,
six trials**, ordered D/S, S/D, D/S. This supersedes the original five-pair design;
the event remains 300 seconds. Use individual paired differences and descriptive
median/range/IQR, disclose the very limited strength of n=3, and make no strong
significance/equivalence claim. All other controls and thresholds remain.

Actual arrival cohorts at/after event termination are retained as post-event
arrivals, not clamped into earlier cohorts. Count every session and drop for raw
summary reconciliation, but keep post-event arrivals separate from event-cohort
success/latency/recovery. Pre-end sessions completed in drain retain their original
event cohorts. Accept only bounded event/drain cohorts; malformed, missing or
out-of-budget records still fail. The generator already records actual cohorts;
the correction is in parsing/accounting, with its four customer operations unchanged.

Existing sealed pilots may be reanalyzed with explicit new analyzer provenance
and unchanged measurement SHA/source hashes. They are historical evidence, not
current-source freeze confirmations. Do not restart the lower calibration ladder:
confirm the candidate 80/s plateau twice on each OS at the final shared commit,
with unchanged VUs from the existing 80/s profile and a common rate cap of 80/s.
If all pass the existing criteria, use C=80 as an observed lower reference and
cap the formal peak at the tested 80/s. Do not claim maximum capacity or silently
test an unconfirmed 120/s peak. If criteria fail, retain the evidence and confirm
a lower shared rate. Source-integrity and two-passing-repeat gates stay intact.

## 1. Repository deliverables

Use this minimal structure (equivalent small changes allowed with documentation):

```text
server-vs-desktop-os/
  AGENTS.md
  README.md
  .gitignore
  .gitattributes
  .github/workflows/ci.yml
  requirements.txt                 # exact guest runtime dependency lock (including transitives)
  requirements-dev.txt             # exact test/analysis dependencies
  application/
    app.py
    gunicorn.conf.py
    templates/index.html
    fixtures/catalog.json
  workload/
    product_launch.js
    profile.template.json          # dimensionless stages, not measured data
    profiles/                      # frozen profiles generated after pilots
  monitoring/
    collect_metrics.py
    system_info.sh
  scripts/
    setup.sh
    start_server.sh
    stop_server.sh
    reset_experiment.sh
    preflight.ps1
    run_benchmark.ps1
    collect_host_metrics.ps1
    freeze_profile.py
  analysis/
    validate.py
    analyze.py
    graphs.py
  tests/
    fixtures/                      # explicitly synthetic
    test_app.py
    test_profile.py
    test_monitoring.py
    test_analysis.py
  docs/
    RESEARCH.md
    IMPLEMENTATION_SPEC.md
    DECISIONS.md
    METHODOLOGY.md
    VIRTUALBOX_SETUP.md
    RUNBOOK.md
    DATA_DICTIONARY.md
    DEMO_GUIDE.md
  data/README.md                    # local data paths, artifact policy
  results/README.md                 # no results until measured
```

`README.md`: question, scope, architecture, requirements, installation, exact smoke/pilot/freeze/formal commands, troubleshooting, paths and limitations. `DECISIONS.md`: date, decision, rationale, effects, commit. `METHODOLOGY.md`: frozen protocol plus pilot decision record. No need to copy professor's repo, no code from it required. Use Markdown, shell, PowerShell, Python and k6 JavaScript; avoid Docker/Make as mandatory Windows tooling. Use `.gitattributes` LF for shell and consistent text; setup should not require executable bits on Windows.

## 2. Host/guest setup

Windows host: Git, VirtualBox, k6, Python for analysis, SSH client and sufficient SSD space. Confirm actual CPU model/cores/logical processors, RAM, disk free, power plan, virtualization backend, VirtualBox version. No automatic disabling Hyper-V, VBS or other security features. Provide manual VM setup instructions and optional read-only `VBoxManage showvminfo <VM> --machinereadable` export; do not programmatically modify VMs by default.

Proposed same VM settings (adjust both if laptop requires): 2 vCPU, 4 GiB RAM, 40 GiB dynamically provisioned VDI on same SSD, ext4, same storage controller, execution cap 100%, same NIC types, same Guest Additions policy. The sole graphics exception is Desktop VBoxSVGA / Server VMSVGA, both 128 MiB VRAM and 3D off. No snapshots active during measurement if avoidable; if present record and use consistent policy. Install normal Ubuntu Desktop 26.04.1 LTS default app selection and normal Ubuntu Server 26.04.1 LTS (not specialized/minimized variant). Record ISO point release/checksum and installer choices. Update both in the same preparation window, reboot, record actual versions. Preserve default swap, services, scheduler and kernel. Guest tools: git, python3, python3-venv, openssh-server (installed on both if missing) and minimal package prerequisites. No extra runtime tools unless necessary. SSH is only for private host-only management.

Network: NAT for clone/install only, disconnect its virtual cable during formal test. Host-only for HTTP/SSH. Example host 192.168.56.1, Desktop 192.168.56.101, Server 192.168.56.102, /24; examples only, verify actual subnet and avoid DHCP conflict. Provide setup steps with stable reservations or static configuration appropriate to each edition; do not rewrite network config blindly. No default route on the host-only NIC. Bind Gunicorn specifically to verified host-only guest IPv4 port 8000 (not wildcard if practical). Make SSH access and health checks work offline before formal trials. Use known-host verification and normal user key-based SSH; no passwords in Git. Host preflight allowlist the two exact local IPs, check routing via the expected host-only interface, validate HTTP target uses that IP/port and refuses external redirects, and verify other VM is powered off for formal mode. Do not target any public site even for smoke tests.

Both guests clone the same repository at the same full commit hash; host runs same commit. Fail formal preflight on tracked changes, mismatched commit, dependency lock, Python runtime/version, VM settings or profile hash; allow expected differences in distro-specific installed packages/kernel, hostname, IP, run label. Use explicit source file/config checksums and a clean checkout; store results outside tracked files. Record actual CPython version/build and package lock; resolve matching versions before freeze. `setup.sh` creates local venv and installs pinned versions only during prep, does not tune system. Document host k6 exact version and install method. Offline test must need no package installation or network beyond host-only.

## 3. Application: intentionally small, fixed work

Build Flask application with local deterministic catalog (one fictional product/SKU, fixed price and available status, fixed feature list). No remote assets or APIs. The homepage is a simple HTML product-launch page; optional minimal embedded CSS, no frontend framework. No user account, payment, actual order or inventory depletion.

| Method/path | Expected behavior |
|---|---|
| GET `/` | 200, HTML contains fixed product marker and title. |
| GET `/product` | 200, deterministic JSON SKU, price, product details. |
| GET `/availability` | 200, JSON matching SKU and fixed available=true. |
| POST `/reserve` | 200, validate JSON `{session_id, sku, quantity}` (quantity=1, bounded ID, correct SKU); deterministic confirmation JSON containing matching session_id, SKU, quantity and quoted total, explicitly `simulated: true`. No durable reservation. Invalid input returns 400. |
| GET `/health` | 200 small JSON status=ok; optionally version in preflight metadata, not edition-dependent output. |

All customers follow this exact same four-request sequence (health is preflight only). Unique synthetic session IDs generated from run ID and k6 scenario iteration index; no PII. Validate semantic responses, not only status. Fixed fixture read/parse policy across guests, no mutable state, random computation, artificial sleeps, global request lock, unbounded logging, or synthetic CPU/memory stress endpoints. No database; report storage metrics as observed system activity, not a transaction-storage benchmark. `reset_experiment.sh` verifies fixture hash and cleans only explicitly designated disposable run state; no destructive general cleanup. If the simple workload cannot reach saturation before host limits, pilot may justify a more substantial fixed product-response workload applied identically to both (e.g. realistic catalog serialization), or equal VM allocation changes. Record rationale and repilot both before freezing; do not add scenarios or intentionally inflate artificial work. Otherwise report no observed guest saturation.

Gunicorn starting configuration: `gthread`, 2 workers, 4 threads per worker, explicit backlog 256, keepalive 5 s, timeout 30 s, graceful timeout 30 s, no reload, no worker recycling during normal operation (max_requests=0), no access logging during timed interval, errors retained. These are pilot defaults, not required industry settings. A threaded worker supports keep-alive without a separate proxy for this local experiment. One fixed configuration for both guests; changing it during pilot requires retesting both. Document effective settings and version; ensure user can stop only the process group started by the script. Use PID file or tracked process handle, fail on stale/conflicting ports rather than killing arbitrary processes. No root server. Do not use Flask dev server in measurements. Tests: all endpoints, deterministic expected body, invalid input, matching confirmations and independent worker behavior; verify live Gunicorn via smoke test.

## 4. Workload: release event and pilot calibration

### Fixed formal workload shape

One k6 `ramping-arrival-rate` scenario, `timeUnit: 1s`. Each iteration is a customer; no retry or pacing sleep. Every request has the same fixed 2 s timeout (proposed); fail-fast on semantic/network failure; count failure explicitly. This bounds most started sessions to about 8 s plus overhead, not a strict guarantee. Use fixed connection reuse, no redirects, no external targets, exact same headers and bodies. Record request counts and outcomes, avoid high-cardinality metric tags (no session IDs in URL/tag labels). Use `scenario.iterationInTest` for unique per-scenario IDs. Start with preAllocatedVUs=maxVUs from pilot (same both), ample headroom without exhausting Windows memory; log VUs and dropped iterations. No auto-aborting threshold for expected overload; safety guardrails can stop a run and mark incomplete.

| Start/end elapsed | Duration | Target rate at end |
|---|---:|---:|
| 0–30 s baseline traffic | 30 s | 0.05 C |
| 30–90 s pre-release | 60 s | 0.25 C |
| 90–100 s launch | 10 s | 1.50 C |
| 100–160 s peak | 60 s | 1.50 C |
| 160–220 s decline | 60 s | 0.25 C |
| 220–280 s recovery | 60 s | 0.05 C |
| 280–300 s normal | 20 s | 0.05 C |

Start at max(1, round-half-up(0.05 C)); round all stages consistently and store final integer arrival rates. C is shared reference capacity, not a measured industrial value. Rate interpolation is linear within each stage. Planned total = integral (trapezoids) of final stage rates; k6 scheduling may differ slightly due to integer/time boundaries; keep calculated planned arrivals separate from observed started+dropped counts. Keep offered schedule independent of server responses. Formal traffic exactly 300 seconds; set gracefulStop=15 s and continue monitoring until all work drains or the grace period expires. Record interrupted sessions and tail separately. Keep event vs drain vs baseline separate.

### Pilot protocol (not part of formal results)

1. Verify the same software/hardware and smoke test on each guest. Run idle/warm-up and confirm host resource counters and output overhead are acceptable. Verify clock alignment and monitor availability.
2. Use the same session code with constant arrival rate plateaus (e.g. start 5 sessions/s, then 10, 20, 40, 80, etc.; stop before unsafe host exhaustion). Each plateau 60 s, assess last 40 s plus session outcomes for starts in that interval after drain; reset/recover between tests. Pilot search is calibration, not another presentation scenario. Keep pilot raw data and config. Test both guests; refine near first failure with intermediate rates if practical. Repeat boundary pass at least twice before setting C. Do not extrapolate beyond observed passing rates.
3. Proposed sustainable criterion to freeze before calibration: >=99% of scheduled customer sessions complete successfully, p95 successful session wall time <=500 ms, drops <=0.5% of observed offered starts+drops, no client/host bottleneck evidence, no server crash. Use observed starts+drops as denominator and check against planned count. These are classroom performance criteria, not universal production standards. If no rate passes, investigate rather than redefining thresholds after looking at formal data. If no overload seen before safety cap, report capacity lower bound and run the highest common safe profile (cap peak if necessary, document it).
4. C = minimum of the highest confirmed sustainable rates on Desktop and Server. Freeze exact profile (rates, durations, VU allocation, request timeouts, server settings, seed/fixture hash, thresholds, monitoring interval, VM spec, software versions, commit). Use the lower reference only to scale both guests identically; never normalize separate per-OS workloads. A 150% peak may overload only one guest, or neither.
5. VU sizing: estimate from peak arrival rate × high-percentile session duration plus margin; check actual VU use, memory and dropped counts on both. If preallocated VUs are insufficient, increase jointly before freeze if host permits; do not hide drops. Generator drop classification requires evidence (VU limit/host pressure/long guest responses). If host prevents offered load, mark capacity as unestablished; don't force unsafe traffic.

Guardrails: explicit max local rate/VU caps set from host pilot, finite durations/timeouts, free disk check and monitoring. Proposed abort when host available memory is below 512 MiB or 5% for 10 s, host volume has <2 GiB free, target leaves approved network, or operator stops. Host CPU saturation alone flags a suspect run, not automatic guest failure. Confirm practical cap on this laptop; document thresholds before formal use. Never bypass host protections. Only local permitted VMs.

## 5. Data collection contracts

### Time and alignment

Record unique run ID, pair ID, OS label, phase (`smoke|pilot|formal|demo`), UTC timestamps and elapsed monotonic guest time. Time sync before NAT disconnect; estimate host/guest clock offset via multiple SSH time queries (midpoint of minimum RTT), record RTT, offset and uncertainty before and after. Use k6 scenario start epoch (emit in start custom metric or metadata) for t=0, align host and corrected guest time to it; retain originals. If drift/uncertainty >1 s, mark temporal correlation unreliable and repeat/repair before formal use. Do not use nominal sample count as time; monitor actual elapsed intervals. Sample guest/host at ~1 s; PSS every 5 s optional. Start collectors before idle baseline, stop after drain/tail. Missing data is null/NA with reason, not zero. Avoid per-request logs on guest or repeated SSH per sample.

### Client metrics (k6)

Save gzip JSON point output (`k6 run --out json=<path>.json.gz ...`) and summary via handleSummary; preserve stdout/stderr and exit code. Stream parse JSON lines offline; retain raw metric points. Implement custom Counters for `session_started`, `session_completed`, `session_success`, `session_failure`; `session_duration_ms` Trend and `successful_session_duration_ms` Trend; optionally `session_outcome` Rate for completed sessions. Record each session outcome once, durations from wall-clock start through final check, and use low-cardinality stage/endpoint tags only. Add arrival cohort tag derived from start time (phase or 10-s bucket) to outcome and latency metrics so late completions can be attributed to their start cohort. Built-in `http_reqs`, `http_req_duration`, `http_req_failed`, `http_req_blocked`, `http_req_connecting`, `http_req_waiting`, `checks`, `dropped_iterations`, `vus`, `vus_max`, `iterations`, bytes sent/received. Record timeout and semantic failure separately (bounded reason categories). k6 HTTP duration excludes connection setup; primary latency is successful session wall time, not HTTP duration. Record failed-session durations separately; do not obscure survivorship bias.

Reconcile scheduled approximation, observed offered = started + dropped; completed = success + failure; unfinished/interrupted = started - completed (with run marked incomplete if aborted; report counts explicitly). Do not assume k6 `iterations` is a start counter. Successful fraction = successful / observed offered (NA if no offered). Show dropped separately; they are unsent, not server HTTP errors. HTTP error fraction uses actual issued requests as denominator. Report planned schedule and started/dropped separately if they differ. Cohort attribution vs completion timestamps are different: throughput by actual completion timestamp, SLO/latency by start cohort. For dropped iterations, use emitted timestamp to bin and flag approximate cohort alignment. Do not infer exact individual dropped session IDs.

### Guest monitor (Python standard library)

Store raw timestamped JSONL or CSV with documented columns. Read kernel files via `/proc`, no root if feasible. Capture snapshots for:
- `/proc/stat`: aggregate CPU tick fields, context switches, runnable/blocked counts. Delta percentages over actual intervals, exclude guest/guest_nice duplicate accounting; active CPU = user+nice+system+irq+softirq (separate idle/iowait/steal). CPU seconds = active tick delta / `SC_CLK_TCK`; guest total active CPU seconds per successful session over explicitly defined event+drain window. If zero successes, NA. Note this includes background work, not per-request app CPU. Context switches/sec from delta, not process count.
- `/proc/meminfo`: MemTotal, MemAvailable, MemFree, Cached, SwapTotal, SwapFree; KiB to MiB. `/proc/vmstat`: pswpin/pswpout, pgmajfault; record page size and units. Optional app master+worker PSS from smaps_rollup, or separately labeled RSS; permission errors are NA. Track worker PIDs/restarts from process tree, never assume fixed PID. Keep PSS sampling identical.
- `/proc/pressure/cpu`, memory, io: retain raw some/full totals and averages; derive interval stall % from microsecond deltas / elapsed microseconds. CPU full system-level ignored. If unavailable, report missing.
- `/proc/diskstats`: identify root virtual block device once, avoid double-counting partitions/device mapper. Read/write sectors delta × 512 bytes for Linux diskstats, operation counts, read/write time deltas; optionally derived virtual-device mean I/O completion time when operations >0. No claim of physical SSD latency. Network `/proc/net/dev` host-only NIC bytes/packets; rate by actual elapsed time. Optional `ss` listener queue evidence sampled at low fixed frequency only if useful.
- Baseline snapshot: number of process IDs (not threads), thread count, systemd running service units (`systemctl list-units --type=service --state=running`), top process summary, kernel/runtime versions, swap, filesystem, memory/vCPU, package versions, default target, session status. Installed packages/services inventory only once, not each second. Avoid storing secrets/full environment or machine IDs.

Monitor errors, counter resets/negative deltas, process restarts, missing intervals recorded; never fill fabricated data. Use raw counters for recomputation. Guest collector should be lightweight and buffer output reasonably; test overhead in pilot. A full VM may fail to sample on time; record gaps instead of hiding them. Collect guest logs relevant to crash/OOM if accessible, no privileged broad log scraping.

### Host monitor (Windows PowerShell)

Capture aggregate host CPU %, available RAM, k6 process CPU seconds and working set/private bytes, VirtualBox process CPU and memory where available, free storage and optional disk activity. Use stable process IDs (include child processes where appropriate), timestamps, and supported counters; account for locale/counter availability; record missing counters. Normalize process CPU rate by logical processor count or label per-core units explicitly. Optional thermal data only if reliable; record host thermal/power observations otherwise. Keep host browser/IDE/background work closed during formal runs, laptop on AC and same power policy. Monitor output writer overhead and host resource utilization; no dashboards during formal trials. Capture versions and hardware metadata without serials, user identifiers, tokens, or SSH keys.

## 6. Orchestration, repetition and validity

PowerShell `run_benchmark.ps1` should accept mode, guest IP/SSH user, OS label, run/pair IDs, profile path and output directory, with validated allowlist. It can guide manual VM start/shutdown rather than automating power operations. Preflight must check health, host-only target, other VM powered off in formal mode, matching commit, profile hash, free storage, dependency versions, collectors and clocks. Use exit codes, `try/finally`, stop only own collectors/app if required, flush outputs, preserve partial data, and show useful error messages. Export guest data via scp after timed work (not during), verify file counts/checksums. Avoid raw per-request network streaming during benchmark. Do not leave background processes behind. Provide exact manual equivalents if orchestration is unavailable.

Formal protocol per guest: clean reboot; confirm no pending package installs/reboots; log into Desktop idle session (no app interaction), Server console idle; stabilize 120 s after boot/login; start app; run fixed 20 s low-rate warm-up (same both), wait 30 s; start collectors for 30 s idle baseline with app running, then 300 s release event, up to 15 s k6 drain and 15 s post-drain observation. Collectors stay on throughout baseline/event/tail. No external browser requests during measurement. Save logs and data, shutdown guest cleanly; allow host at least 60 s cooldown and verify stable conditions before next guest. Timing defaults may be revised jointly during pilot, then frozen. Record actual timings. If idle baseline shows ongoing transient update or excessive host load, delay/restart per documented criteria rather than tuning services away. Do not disable default services to improve results.

Three valid pairs (six formal trials), alternate order D/S, S/D, D/S (owner-authorized before formal data). Same shared profile/commit for all. If changes required after freeze, increment experiment version, repeat both configurations, keep old data separate. Reboot each trial. Record deviations, invalidation reasons and replacement pair IDs. Valid poor performance, worker failures, genuine guest OOM or slow recovery are outcomes, not automatic exclusions. Host/generator bottleneck, wrong target/config, missing critical outcome data, unrelated host interference or aborted collection can prevent specific comparisons; preserve and flag. A failed guest should be documented even if collector gaps limit analysis. Never silently omit runs. Three pairs provide very limited statistical strength; report individual differences and descriptive summaries, with no strong significance/equivalence claims or optional stopping.

Suggested pilot/formal validity check: offered count reconciles to schedule within documented integer tolerance (start with max(2,1% planned)), completed counts reconcile, k6 raw output complete, matching manifests, aligned timestamps, usable host/guest data (at least 95% expected intervals for primary mechanism plots; do not invalidate customer outcomes solely because guest sampling failed during overload), no evidence client/host was limiting unless explicitly reported. A VU cap due to slow guest is informative but delivered load differs; report unsent arrivals and treat conclusions about equal actual offered work carefully. Formal workload equality = identical scheduled arrivals, not guaranteed delivered requests.

## 7. Artifact layout and GitHub policy

Each run gets a unique immutable directory outside Git-tracked working files, e.g. `data/raw/formal/<experiment_id>/<pair_id>/<os>-<run_id>/`:

```text
manifest.json           # schema version, identifiers, status, commit, hashes, VM/app/host config, UTC, offsets
profile.json            # exact frozen config copy
host.csv                # raw timestamped counters
guest.jsonl            # raw timestamped guest data
k6.json.gz              # raw k6 metric points
k6-summary.json
baseline.json
system-info.txt
server-errors.log
runner.log
validation.json
checksums.sha256
```

Manifest records phase, start/end, OS label, order, pair ID, experiment ID, Git SHA, clean status, software versions, fixture/config/profile hashes, guest/host hardware (sanitized), actual rate/VU cap, monitor intervals, clock offset, errors, exit codes, validation and deviations. Define schemas and units in `docs/DATA_DICTIONARY.md`. Never overwrite a run directory, even on failure. Keep separate `pilot`, `smoke`, `demo`, `formal`; fixtures never written to formal path. Store hashes after files close; detect modification during analysis.

Track source, locks, docs, profiles and small anonymized derived tables/plots in Git. Ignore `.venv`, VM images/ISOs, raw traces, logs, credentials, local IP config if private, transient files. Keep compressed raw dataset locally with a backup; publish sanitized archive as authorized private GitHub Release asset or other approved storage, with checksum and manifest. GitHub regular Git blocks files >100 MiB; do not commit raw bulk logs or use LFS unless user explicitly wants it. Include data index with retrieval path and hash; no raw data lost merely because ignored. No GitHub secrets in script. If repo is absent, provide `git init`, first commit and private remote creation commands (e.g. `gh repo create ... --private --source . --remote origin --push`) only for user execution/authorization; don't assume `gh` auth. Use branch/PR or normal commits as appropriate; no force pushes. Tag frozen code/profile version before formal runs and results commit afterward (user authorization for pushes). Supply exact `git clone`, `git checkout --detach <SHA>`, `git rev-parse HEAD` on both guests and host; placeholder SHA until actual commit exists.

CI: Python unit tests, shell syntax checks, profile validation, analysis fixture tests and PowerShell syntax validation on Windows if feasible; optional local loopback smoke of Gunicorn and k6 in CI with explicitly synthetic data. Do not pretend CI runs the physical experiment. No VM images or external load tests in CI.

## 8. Analysis requirements

CLI `analysis/validate.py` checks schema, time alignment, hashes, pairing, workload accounting, critical missing fields and run quality; emits machine-readable diagnostics. `analyze.py` reads actual data only, aggregates 10-second windows and event stages, produces per-trial CSV, paired summary, aligned time-series CSV and limitations report. Allow explicit fixture mode for tests only; never default to synthetic. `graphs.py` renders readable PNG/SVG with axis units, stage markers, trial counts and no invented values.

Primary outcomes: successful sessions/observed offered (event arrivals with completion through drain), p95 successful session wall-clock duration at peak (start cohorts 100–160 s; report n and failure/drop fraction), successful sessions/sec by completion time, and recovery. Secondary: idle median MemAvailable and process/service counts, CPU active utilization/user/system/pressure, memory pressure and swap, context switches, network/disk throughput, guest CPU seconds per successful session; p50/p99 HTTP/session latency and timeout details as applicable. P99 with few samples is unstable; report n and suppress/flag sparse bins (e.g. fewer than 20 successes for p95, fewer than 100 for p99). Do not treat failed fast responses as good performance. Report both absolute deltas and relative differences where denominator nonzero; label direction.

Recovery definition (proposed, freeze before formal): first three consecutive 10 s start-cohort windows after peak end (t=160 s) with >=99% successful of observed offered, <=0.5% dropped, p95 successful session <=500 ms and enough observations (at least 20 successful sessions/window); use the start of first qualifying window as recovery time and document confirmation delay of 30 s. If low rates produce too few sessions, set longer window jointly before freeze, not after seeing formal results. If no degradation occurred during peak, label `not needed` instead of claiming instantaneous recovery; if not observed through t=300 s, label `not recovered within event` (right-censored) and report drain separately. For sessions started near end, allow outcomes through drain. A missing window breaks the streak. Use agreed classroom thresholds, not claims of industry standards.

Per trial: compute percentiles from raw samples, not average of window percentiles; aggregate per trial then across pairs, median/range or IQR, show individual points. Pair desktop/server by pair_id; calculate paired effect (Server minus Desktop for latency, memory, etc.; label signs); report incomplete pairs rather than silently pairing unrelated runs. Avoid strong significance claims with n=3 and autocorrelated request samples. Plot median across trials at each aligned bin with range or IQR where meaningful, not just a single best run. Never fabricate pressure/latency values for missing windows. Compare both OSs on common scales. Suggested figures: baseline available memory (individual points); scheduled vs successful sessions over time; p95 latency over time; CPU/PSI or memory pressure aligned to peak (choose based on evidence); compact summary of successes/errors/recovery. Save all secondary metrics for professor Q&A, but no slides until data returned to research/presentation workflow.

## 9. Practical demo (same experiment, not extra scenario)

Create a compressed 20–30 s version of same shape for class, using fixed pilot-derived safe rates, explicit demo mode, separate output. Show both guest systems and health/product page, run short event sequentially against each if time and RAM permit, display concise results and baseline memory. Both guests may be booted for illustrative demo only; label shared-hardware run non-formal. Do not claim short demo reproduces rigorous results. Offline, no Git pull or installs. Document backup using actual saved formal figures and terminal capture if live run fails. Total demonstration 3 min within 10 min presentation. No fancy UI/dashboard or slides.

## 10. Acceptance checklist and handback

- Clean host/guest setup documented and dependency versions pinned. Same Git SHA and app/config work on both actual VMs (user verifies if Codex lacks VMs).
- Local app contract and semantic assertions pass; invalid inputs fail correctly; no real transactions or external network.
- k6 smoke verifies session/accounting and raw outputs; open profile validated (exact 300 s, same rates, correct stage transitions, integer rounding); guards reject public/invalid targets and unsafe configs.
- Collectors record actual timestamps and raw counters, validate units, monotonic deltas, missing values; parser tests cover malformed data, duplicate run IDs, zero denominators, incomplete sessions, low n, drop accounting and recovery.
- Host orchestration handles normal completion, failure/interrupt cleanup, no overwrite and artifact transfer/checksums; can run offline on private network.
- CI status and exact tests honestly reported, including untested components; no fixture data mislabeled formal.
- Pilot commands and freeze workflow ready. Formal runs await actual hardware, pilot capacity and frozen config. Hand back user-facing runbook with copy-paste commands for Windows and both guests.
- After real runs: return archive of manifests, profiles, raw data, validity report, summary tables and figures, SHA and known issues to ChatGPT Work. Do not create presentation, invent findings or claim unobserved saturation.
