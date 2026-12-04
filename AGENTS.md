# AGENTS.md — Operating Systems product-launch comparison

## Mission
Implement a reproducible, local experiment comparing standard Ubuntu Desktop and Ubuntu Server 26.04.1 LTS installations with CPython 3.14.4 during one simulated product release. The owner explicitly authorized this revision from 24.04 LTS / Python 3.12 on 2026-12-04 after confirming both installed guests. This is a senior university OS project, not an e-commerce engineering project. The user will configure VirtualBox on one Windows laptop, clone this Git repository to the host and both guests, execute experiments, and return actual data for interpretation and slides.

Read `docs/RESEARCH.md` and `docs/IMPLEMENTATION_SPEC.md` before editing. The latter is the implementation contract; if any conflict is discovered, report it, make the smallest justified change and document it before formal runs. Research notes are evidence and hypotheses, not benchmark results. Do not redesign the experiment or tune one OS differently from the other.

## Non-negotiable constraints
- Two VMs, one physical laptop, same virtual hardware; formal runs sequential, not simultaneous. Default updated Ubuntu installations: preserve kernel choices, default services and logged-in idle desktop. No matched-kernel/GUI-off third configuration.
- One application, one release event, identical code, fixed dependency versions and server settings. Target address, run ID, OS label and explicitly configured per-guest SSH/repository/NIC/disk identifiers may differ; operational names do not alter workload or sampling cadence. No OS-specific application branching.
- Python/Flask + Gunicorn directly on guests; k6 on Windows host. One shared arrival-rate profile determined by pilot. No NGINX, Docker, database, production infrastructure, cloud, real transactions, load balancer, separate stress benchmarks, security audit or presentation creation.
- Restrict all traffic to explicitly configured local VirtualBox host-only guest IPv4 addresses. No public target, no scanning, no network expansion, no NAT port-forward or bridged exposure. Validate targets and avoid redirecting to external hosts. Use unprivileged application user.
- No fabricated data, graphs, test results, screenshots or completion claims. Fixtures and smoke runs are labeled and segregated from formal data. Never discard failed runs silently, overwrite a trial directory, or impute missing measurements as zero. Never present generator limits as guest performance.
- Don't change host security settings, install global dependencies or change OS kernel settings automatically. Scripts must be transparent, documented, safe and idempotent where appropriate. Don't publish credentials, SSH keys, machine identifiers or private course material. Don't create a public repo or push without user authorization; respect existing Git history.
- Keep implementation lean and auditable. Prefer standard library and simple scripts; avoid unnecessary frameworks, architecture and dashboard. Record exact versions, commands and environment. The same guest commands must work on both.

## Workflow
1. Inspect current repository and Git status. If a blank repository, scaffold the specified layout. Preserve unrelated files and existing history. Write a short implementation checklist; work in small commits/changes with actual verification.
2. Build app, deterministic fixture and correctness tests; then k6 profile validation and smoke test; then guest monitoring, host orchestration and result validation; then analysis, documentation and short demo mode. Use the exact protocol in the implementation spec. Record deviations in `docs/DECISIONS.md`.
3. Run available tests locally. If Windows, VirtualBox, Linux guests or k6 are unavailable, say so explicitly; give commands to run there. Never manufacture host/guest test evidence. CI tests code and fixtures, not the user's benchmark.
4. Stop before formal experiments until hardware and pilot data are available and the shared manifest is frozen. Help the user perform pilots and freeze it. If actual runs cannot be executed in the current environment, provide a manual runbook and pending checklist.
5. Deliver exact Git commands for a new private remote if requested (reuse existing remote if present), matching-commit clone/setup commands for both guests, host commands, runbook, tests and output locations. Return measured results only after actual data collection. No slides yet.

## Definition of done for development
All acceptance criteria in the implementation specification are addressed or explicitly blocked; README provides a clean install-to-run path; tests verify correctness, input safety, metrics and failure handling; raw-data export and checksums work; formal results cannot be confused with fixtures/demo/pilot results; Git working tree status and exact tested commands reported. The actual VM trials and presentation are separate milestones.
