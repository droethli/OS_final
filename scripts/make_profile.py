"""Finite smoke/pilot profiles; demo can only be derived from a frozen profile."""
import argparse
import json
from pathlib import Path
from scripts.common import validate_profile, write_json


def make(phase, rate, vus, cap, vu_cap):
    duration = 60 if phase == "pilot" else 10
    p = dict(schema_version=1, phase=phase, frozen=False, start_rate=rate, vus=vus,
             duration_s=duration, request_timeout_s=2, graceful_stop_s=15,
             safety=dict(max_rate=cap, max_vus=vu_cap),
             stages=[dict(name=phase, duration_s=duration, target=rate)])
    return validate_profile(p)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["smoke", "pilot", "demo"])
    parser.add_argument("--rate", type=int)
    parser.add_argument("--vus", type=int)
    parser.add_argument("--max-rate", type=int)
    parser.add_argument("--max-vus", type=int)
    parser.add_argument("--frozen", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    if a.phase == "demo":
        p = validate_profile(json.loads(a.frozen.read_text()), "formal")
        p["phase"], p["frozen"], p["duration_s"] = "demo", False, 30
        for stage, duration in zip(p["stages"], [3, 6, 1, 6, 6, 6, 2]):
            stage["duration_s"] = duration
    else:
        p = make(a.phase, a.rate, a.vus, a.max_rate, a.max_vus)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(a.out, p)


if __name__ == "__main__":
    main()
