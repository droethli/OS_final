# Implementation checklist

- [x] Deterministic application, pinned dependencies, correctness and live worker tests.
- [x] Shared arrival-rate profile design, local guards, pilot evaluation and freeze gate.
- [x] Linux/Windows collectors and orchestration implemented; native laptop execution pending.
- [x] Data contracts, hashes, validation, paired analysis and graphs tested with labeled fixtures.
- [x] CI configuration, exact laptop runbook, export, demo and acceptance/blocker account.

Formal trials require actual laptop hardware, both pilots and a frozen common profile.
See VERIFICATION.md for observed test results and explicit native-platform blockers.

Graphics exception follow-up (2026-12-04):

- [x] Enforce only Desktop VBoxSVGA / Server VMSVGA, 128 MiB VRAM, 3D off; retain other equality checks.
- [x] Preserve both observed hardware records through pilot/freeze/formal/validation/paired analysis.
- [x] Document the confound and update setup commands; preserve failed smoke attempts.
- [x] Run applicable Python/PowerShell tests locally.
- [x] Verify Linux/Windows CI, commit and push the test record (see VERIFICATION.md and Actions).

Final reliability pass (2026-12-04, owner-authorized three-pair protocol):

- [x] Correct late-cohort accounting and exact Windows/Linux k6 version parsing.
- [x] Apply three-pair order to freeze, observations, validation, analysis and figures.
- [x] Exercise the complete synthetic pipeline and preserve raw/reanalysis provenance.
- [x] Document four targeted 80/s confirmations, unique paths and all six formal commands.
- [x] Run Python/PowerShell tests, verify Linux/Windows CI, commit and push (see VERIFICATION.md and Actions).
