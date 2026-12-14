"""Conservative capability detection for the first supported configuration."""

import os
import shutil
from pathlib import Path

BASE = Path("/sys/devices/platform/aorus_laptop")
HELPERS = Path("/usr/local/libexec/mochi-atelier")


def read(p):
    try:
        return p.read_text().strip()
    except OSError:
        return ""


MODEL = read(Path("/sys/class/dmi/id/product_name")) or "Unknown model"
VENDOR = read(Path("/sys/class/dmi/id/sys_vendor"))
KNOWN = (VENDOR.upper(), MODEL.upper()) == ("GIGABYTE", "AERO 15 XD")


def nodes(*keys):
    return KNOWN and all(
        (BASE / k).is_file() and os.access(BASE / k, os.W_OK) for k in keys
    )


def keyboard():
    return KNOWN and any(
        read(p / "idVendor") == "1044" and read(p / "idProduct") == "7a3b"
        for p in Path("/sys/bus/usb/devices").glob("*-*")
    )


def helper(name):
    exe = HELPERS / name
    try:
        return bool(
            KNOWN
            and shutil.which("pkexec")
            and exe.is_file()
            and os.access(exe, os.X_OK)
            and all(
                not p.is_symlink()
                and p.stat().st_uid == 0
                and not p.stat().st_mode & 0o022
                for p in [exe, *exe.parents]
            )
        )
    except OSError:
        return False


def capabilities():
    return dict(
        fans=nodes("fan_mode", "fan_custom_speed"),
        battery=nodes("charge_limit", "charge_mode"),
        boost=nodes("gpu_boost"),
        rgb=keyboard(),
        cpu=helper("cpu-limit")
        and Path("/sys/devices/system/cpu/intel_pstate/max_perf_pct").is_file(),
        game=helper("game-input"),
    )
