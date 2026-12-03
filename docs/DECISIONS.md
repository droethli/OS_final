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
| Host-only private IPv4 and exact two-address allowlist, direct Windows route verification, no redirects | No public target or scanning. No wildcard app listener. IPv4 only. All non-demo measurements require the second VM powered off. |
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
| Deterministic percentile interpolation, p95 min 20, p99 min 100; descriptive paired differences | Per-trial samples, then trial medians/ranges/IQR. No p-values or request-level independence assumptions at n=5. Recovery stays fixed at 10 s windows; insufficient n remains insufficient. |
| Guest monitor gaps limit mechanisms without automatically excluding customer outcomes | Cleanup/export-only failures may retain complete client outcomes. Aborted client sessions remain incomplete. Corrupt client files or unknown host limits block comparisons. |
| Manual VM power operations, reboot/login, security/backend, storage policy and thermal observations | Avoid changing host state. Per-run observation records supplement read-only automated checks. Other VM state and common VM settings are checked automatically. |

The implementation adds small helpers (`common.py`, guest lifecycle/metadata,
`make_profile.py`, `export_data.py`, `metrics.py`) to keep the prescribed scripts
auditable. The original contract and research text are retained, with one trailing
space in the handoff contract normalized for Git whitespace checks. No other
scenario, OS tuning, presentation or infrastructure was added.

Official implementation references: [k6 execution API](https://grafana.com/docs/k6/latest/javascript-api/k6-execution/),
[k6 gzip JSON output](https://grafana.com/docs/k6/latest/results-output/real-time/json/),
[Flask package release](https://pypi.org/project/Flask/3.1.3/),
and the original research reference register. These document APIs, not experiment findings.
