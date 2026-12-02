# Synthetic test fixtures only

`tests/support.py` creates deterministic counter streams in temporary directories.
They have `synthetic: true`, a pilot phase, fixed 2020 timestamps, and fictional
hardware metadata. They cannot be frozen or used as formal data. No checked-in
measured dataset, benchmark finding or example performance graph exists.

Local live software integration checks use loopback and temporary files marked
SYNTHETIC. They test software behavior, not Ubuntu edition performance.
