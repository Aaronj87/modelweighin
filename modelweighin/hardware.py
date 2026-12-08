"""Local machine hardware snapshot (the machine running ModelWeighIn).

CPU and RAM come from /proc on Linux, or psutil when it is installed.
GPU is reported only when nvidia-smi is present and answers; otherwise
gpu is None and the UI shows "not available". Numbers are never invented.
"""

import os
import shutil
import subprocess


def _cpu_percent_proc():
    try:
        import psutil  # type: ignore
        return round(float(psutil.cpu_percent(interval=0.1)), 1)
    except Exception:
        pass
    try:
        load1 = os.getloadavg()[0]
        count = os.cpu_count() or 1
        return round(min(100.0, 100.0 * load1 / count), 1)
    except OSError:
        return None


def _ram_proc():
    try:
        import psutil  # type: ignore
        vm = psutil.virtual_memory()
        return {"total_mb": round(vm.total / 1048576), "used_mb": round(vm.used / 1048576),
                "percent": round(float(vm.percent), 1)}
    except Exception:
        pass
    try:
        info = {}
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split(":")
                if len(parts) == 2:
                    info[parts[0].strip()] = int(parts[1].split()[0])  # kB
        total = info.get("MemTotal", 0)
        avail = info.get("MemAvailable", 0)
        if total:
            used = total - avail
            return {"total_mb": round(total / 1024), "used_mb": round(used / 1024),
                    "percent": round(100.0 * used / total, 1)}
    except OSError:
        pass
    return None


def _gpu_nvidia():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run(
            [exe, "--query-gpu=name,utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3)
        if out.returncode != 0:
            return None
        parts = [p.strip() for p in out.stdout.strip().split(",")]
        if len(parts) != 4:
            return None
        return {"name": parts[0], "util_percent": float(parts[1]),
                "mem_used_mb": float(parts[2]), "mem_total_mb": float(parts[3])}
    except Exception:
        return None


def snapshot():
    return {
        "cpu_percent": _cpu_percent_proc(),
        "cpu_count": os.cpu_count(),
        "ram": _ram_proc(),
        "gpu": _gpu_nvidia(),
        "note": "Local machine running ModelWeighIn, sampled at request time.",
    }
