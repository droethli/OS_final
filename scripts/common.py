"""Small shared data/safety contract; no benchmark work happens on import."""
import hashlib
import ipaddress
import json
import math
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DURATIONS = [30, 60, 10, 60, 60, 60, 20]
FACTORS = [.05, .25, 1.5, 1.5, .25, .05, .05]
STAGES = ["baseline", "pre_release", "launch", "peak", "decline", "recovery", "normal"]
PHASES = {"smoke", "pilot", "formal", "demo"}
FORMAL_ORDER = ['desktop-server', 'server-desktop', 'desktop-server']


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path, value, exclusive=True):
    with Path(path).open("x" if exclusive else "w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("IDs must be 1–64 ASCII letters, digits, underscores or hyphens")
    return value


def target(ip, allowed, subnet):
    address = ipaddress.IPv4Address(ip)
    network = ipaddress.IPv4Network(subnet, strict=True)
    for candidate in allowed:
        member=ipaddress.IPv4Address(candidate)
        if (str(member) != candidate or member not in network
                or member in (network.network_address,network.broadcast_address)
                or not any(member in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))):
            raise ValueError('both allowlisted guests must be canonical private addresses in the host-only subnet')
    rfc1918 = any(address in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))
    if (len(allowed) != 2 or len(set(allowed)) != 2 or str(address) != ip or ip not in allowed or not rfc1918
            or address.is_loopback or address.is_link_local or address.is_multicast
            or address not in network or address in (network.network_address, network.broadcast_address)):
        raise ValueError("target must be an exact approved host-only guest IPv4")
    return f"http://{address}:8000"


def integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"invalid {name}: expected integer {low}..{high}")
    return value


def validate_profile(p, phase=None):
    if not isinstance(p,dict):
        raise ValueError('profile must be an object')
    if p.get("schema_version") != 1 or p.get("phase") not in PHASES:
        raise ValueError("profile schema/phase")
    if phase and phase != p["phase"]:
        raise ValueError("profile phase differs from requested mode")
    cap = integer(p["safety"]["max_rate"], 1, 10000, "safety rate cap")
    integer(p["safety"]["max_vus"], 1, 10000, "safety VU cap")
    integer(p["vus"], 1, p["safety"]["max_vus"], "VUs")
    integer(p["start_rate"], 1, cap, "start rate")
    if p["request_timeout_s"] != 2 or p["graceful_stop_s"] != 15:
        raise ValueError("request/drain timeout differs from contract")
    stages = p["stages"]
    if not stages:
        raise ValueError("no stages")
    for s in stages:
        integer(s["duration_s"], 1, 300, "duration")
        integer(s["target"], 1, cap, "rate")
    duration = sum(s["duration_s"] for s in stages)
    if duration != p["duration_s"] or duration > 300:
        raise ValueError("invalid total duration")
    if p["phase"] == "formal":
        integer(p.get('capacity'),1,10000,'reference capacity')
        if ([s["duration_s"] for s in stages] != DURATIONS or not p.get("frozen")
                or [s["name"] for s in stages] != STAGES):
            raise ValueError("formal shape must be frozen exact 300 seconds")
        f = p["freeze"]
        for key in ("commit", "source_hashes", "hardware", "software", "pilot_evidence", "protocol"):
            if not f.get(key):
                raise ValueError(f"missing freeze {key}")
        if len(f["commit"]) != 40:
            raise ValueError("full frozen commit required")
        if f['protocol'].get('minimum_pairs') != 3 or f['protocol'].get('order') != FORMAL_ORDER:
            raise ValueError('formal protocol requires exactly three predeclared alternating pairs')
        expected = [min(cap, max(1, math.floor(p["capacity"] * v + .5))) for v in FACTORS]
        if [s["target"] for s in stages] != expected or p["start_rate"] != expected[0]:
            raise ValueError("rates differ from common reference capacity")
    return p


def planned(p, start=0, end=None):
    """Integral of piecewise linear integer rates, optionally within a cohort window."""
    end = p["duration_s"] if end is None else end
    total, t, rate = 0., 0., p["start_rate"]
    for stage in p["stages"]:
        duration, next_rate = stage["duration_s"], stage["target"]
        lo, hi = max(t, start), min(t + duration, end)
        slope = (next_rate - rate) / duration
        if hi > lo:
            total += rate * (hi - lo) + slope / 2 * ((hi - t) ** 2 - (lo - t) ** 2)
        t, rate = t + duration, next_rate
    return total


def source_hashes():
    files = ["requirements.txt", "requirements-dev.txt"]
    for folder in ("application", "workload", "monitoring", "scripts", "analysis"):
        files += [str(p.relative_to(ROOT)).replace("\\", "/") for p in (ROOT / folder).rglob("*")
                  if p.is_file() and "__pycache__" not in p.parts and p.suffix in {".py", ".js", ".sh", ".ps1", ".json", ".html"}
                  and "profiles" not in p.parts]
    return {f: sha(ROOT / f) for f in sorted(files)}


def git_state():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    return {"commit": git("rev-parse", "HEAD"), "clean": not bool(git("status", "--porcelain"))}


def seal(directory):
    directory = Path(directory)
    lines = []
    for file in sorted(directory.rglob("*")):
        if file.is_symlink():
            raise ValueError("symlinks forbidden in raw artifacts")
        if file.is_file() and file.name != "checksums.sha256":
            lines.append(f"{sha(file)}  {file.relative_to(directory).as_posix()}\n")
    (directory / "checksums.sha256").write_text("".join(lines), encoding="utf-8")


def check_seal(directory):
    directory = Path(directory)
    errors, listed = [], set()
    for line in (directory / "checksums.sha256").read_text(encoding="utf-8-sig").splitlines():
        digest, name = line.split("  ", 1)
        file = directory / name
        if file.is_symlink() or not file.resolve().is_relative_to(directory.resolve()):
            raise ValueError("unsafe checksum path")
        listed.add(name)
        if not file.is_file() or sha(file) != digest:
            errors.append(f"hash mismatch: {name}")
    actual = {p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file() and p.name != "checksums.sha256"}
    if actual != listed:
        errors.append("checksum inventory mismatch")
    return errors


def frozen_monitoring(freeze, os_label):
    """New profiles retain each guest's identifiers; historical flat profiles remain readable."""
    return freeze['monitoring_by_os'][os_label] if 'monitoring_by_os' in freeze else freeze['monitoring']
