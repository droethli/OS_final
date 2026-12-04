# Protocol and pilot decision record

Target revision authorized 2026-12-04: both guests use Ubuntu 26.04.1 LTS / CPython 3.14.4.

Status: proposed protocol implemented; **not frozen, no measured capacity or OS
comparison yet**. Default updated 26.04.1 installations are the treatments, including
their actual default kernel/service/swap choices. No GUI-off or matched-kernel arm.
One physical Windows laptop, equal VirtualBox hardware with the specific graphics
exception below, one guest at a time.

The owner authorized **UBUNTUDESKTOP: VBoxSVGA / UBUNTUSERVER: VMSVGA** on
2026-12-04 because those respective controllers are required for stable operation.
Both retain **128 MiB VRAM, 3D off**. Every other checked virtual hardware field
remains equal. Preflight enforces the exact mapping; pilot repeats, profile freeze
and formal validation retain both observed fingerprints. Paired comparisons
describe these two documented deployment configurations. The controller difference
is a potential confounding variable with unknown performance impact, which is not
assumed zero. The design cannot isolate an OS-edition effect from a controller
effect. Analysis records the exception and repeats this limitation; no third arm
or graphics-specific workload is added.

Final revision authorized 2026-12-04: **three formal pairs, six runs, D/S, S/D,
D/S**. Owner-reported smoke/preliminary pilot success informs a targeted 80/s
confirmation, not a maximum-capacity claim. Full raw files were not supplied to
Codex. Reanalyze them externally while retaining the original measurement SHA;
two current-source passing 80/s repeats per OS are the minimum under the retained
freeze gate. No lower-rate ladder restart is needed if 80/s passes. A common
80/s cap keeps the formal peak inside the newly confirmed range (C=80 if all pass).

The parser retains actual boundary/late cohorts and reports post-event arrivals
separately. Primary outcomes use starts before event termination, with outcomes
through drain. Global `all_sessions` counters reconcile every raw/summary session;
`late_arrivals` and `late-arrival-windows.csv` retain the post-event work. A late
session is neither discarded nor moved into an earlier cohort. Dropped iterations
stay separate and use their original emission timestamps; post-event drops are
reported separately. Only valid bounded event/drain cohorts are accepted.

Hardware is established by actual host CIM output, common read-only VirtualBox
settings, guest inventory and an operator review of ISO/installer, disk/controller,
SSD location, snapshot/Guest Additions and virtualization backend policy. Check
all these before calibration. Desktop remains logged in and idle. Use AC and the
same Windows power plan, close host applications, preserve host security settings.

Every customer follows GET `/`, GET `/product`, GET `/availability`, POST
`/reserve`, without retry, think time or external redirects. Each request times
out at 2 s, fails fast with a bounded reason, and checks semantic contents. A
session is successful only if all four operations pass. Raw failed-session latency
and dropped/unfinished counts remain separate from successful latency.

Pilot identical 60 s constant-arrival plateaus on both guests: initially 5, 10,
20, 40, 80 sessions/s as host limits permit, with explicit finite rate and VU caps
chosen after smoke and host resource inspection. Assess starts in seconds 20–60
and their outcomes through drain. Recover or reboot between plateaus. Refine near
the first failed plateau; confirm the selected passing boundary at least twice
per edition. Do not extrapolate beyond passing observations. VU estimate is peak
rate × high session duration in seconds plus a documented margin; verify actual
VUs, host RAM/CPU and drops on both. Change VUs/configuration jointly and repilot
both. The simple app may not saturate before host caps; record that limit.

A passing pilot has success/offered >=.99, successful-session p95 <=500 ms with
at least 20 successful samples, drops/offered <=.005, schedule reconciliation
within max(2,1% planned), complete accounting/monitors, no server crash, and
reviewed evidence excluding host/generator limitation. Offered = started+dropped;
scheduled traffic is the reference and may not all be sent. Record all failed
plateaus, long sessions and VU-limit evidence. A review is an explicit observation,
not an automatic claim of capacity. CPU >=95% for ten host samples flags suspicion;
inspect whether consecutive, k6 usage, VM usage, and host work. Do not classify
unsent iterations as guest HTTP errors.

Freeze C as the lower of the two highest rates confirmed by two passing repeats.
The profile contains final integer rates (half-up, minimum 1), common VUs/caps,
software and source hashes, physical/virtual hardware, pilot evidence/reviews,
monitor settings and the complete protocol. The peak can be capped jointly to
the predeclared host safety limit. C is an observed sustainable reference, not
a proven maximum. If no rate passes or host limitation prevents calibration,
capacity stays unestablished. No formal run is justified.

| Event seconds | End target | Duration |
|---|---:|---:|
| 0–30 initial plateau | .05 C | 30 s |
| 30–90 pre-release ramp | .25 C | 60 s |
| 90–100 launch ramp | 1.50 C | 10 s |
| 100–160 peak plateau | 1.50 C | 60 s |
| 160–220 decline | .25 C | 60 s |
| 220–280 recovery | .05 C | 60 s |
| 280–300 normal plateau | .05 C | 20 s |

Start rate equals the rounded .05 C rate. Ramp interpolation is linear; planned
arrivals are the trapezoidal integral of rounded rates. The schedule is identical
for both guests even when delivered HTTP request counts differ during failure.

For each formal trial: reboot, log in idle, confirm no pending updates/reboot and
stable host; stabilize 120 s; start app; 20 s warm-up at rounded .05 C; wait 30 s;
collect a 30 s idle baseline; run 300 s event; allow 15 s drain; observe another
15 s. The runner handles timed phases and records actual UTC boundaries. Collect
at ~1 s, PSS every fifth sample. Observe lag/gaps and pilot monitor overhead.
Shutdown cleanly and cool host at least 60 s before the next guest. Both VM NAT
cables remain disconnected. No browser requests during measurement.

Predeclare three pairs: p01 D/S, p02 S/D, p03 D/S. Six valid trials
are the pragmatic minimum, not a power guarantee. No optional stopping after a
favorable result. Use replacement pair IDs tied to the original pair index and
document cause before rerunning both. Additional trials require a predeclared
variability rule or are explicitly exploratory. Any source, profile or hardware
change after freeze starts a new experiment version and requires both editions
again. Preserve the previous artifacts and frozen file.

Clock offset is guest minus host, estimated from five SSH midpoint queries using
minimum RTT before/after each run. Record uncertainty = RTT/2. Analysis subtracts
interpolated offset from guest UTC; t=0 is the emitted k6 scenario epoch. Offset
drift or uncertainty >1 s invalidates temporal comparison until repaired. Actual
monotonic intervals drive counter rates. Missing/null data are never zero-filled.

Primary outcomes: success/offered over event start cohorts with drain outcomes;
peak successful-session p95 (100–160 s start cohorts), n, failure/drop fractions;
successful completions/s by actual timestamp; recovery. Recovery is the first
three consecutive complete 10 s start-cohort windows after 160 s meeting >=99%
success, <=.5% drops and <=500 ms p95 with >=20 successes/window. Report time
relative to peak end and 30 s confirmation delay. Healthy peak windows yield
`not needed`; no qualifying streak yields right-censored `not recovered within
event`. Sparse windows cannot establish recovery. A jointly changed bin rule
would require implementation review and repiloting before freeze.

Secondary outcomes: idle median MemAvailable, processes/threads/services, CPU
components/PSI, memory PSI, swap/major faults, context switches, network/block I/O,
worker PID changes and PSS. System-wide active CPU seconds per successful session
uses event+drain intervals and includes background work. It is unavailable on
missing/reset/gapped CPU intervals or zero success. End boundaries have sample
resolution. Iowait is contextual; CPU full PSI is ignored; storage is virtual.

Quality review distinguishes guest failure (an outcome) from missing client data,
aborted work, host interference or generator limits (comparison restrictions).
Guest sampling gaps limit mechanism plots, not automatically customer outcomes.
Never discard poor but valid results. Validate hashes and accounting, keep invalid
rows and reasons, and report incomplete pairs rather than pairing unrelated runs.
Use Server minus Desktop paired effects, per-trial percentiles, individual points
and median/range/IQR; avoid significance/equivalence claims from three pairs; their statistical strength is very limited.

Pilot/freeze decision record location: `data/local/pilot-reviews.json` and frozen
`data/local/<experiment>-frozen.json`, then copied verbatim into each formal run.
They do not exist yet. Actual hardware, pilot decisions, caps, measured collector
overhead and frozen profile hash must be recorded there before formal execution.
