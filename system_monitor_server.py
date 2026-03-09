"""Backend API for system monitoring stats."""

import asyncio
import os
import re
import subprocess

import psutil
from aiohttp import web
from server import PromptServer

GDDR6_BIN = "/tmp/gddr6/build/bin/gddr6"


def _get_cpu_stats():
    cpu_percent = psutil.cpu_percent(interval=None)
    temps = {}
    try:
        sensor_temps = psutil.sensors_temperatures()
        if "coretemp" in sensor_temps:
            pkg = [s for s in sensor_temps["coretemp"] if "Package" in s.label]
            if pkg:
                temps["cpu"] = pkg[0].current
    except Exception:
        pass

    if "cpu" not in temps:
        # Fallback: parse sensors command
        try:
            out = subprocess.check_output(["sensors"], text=True, timeout=2)
            match = re.search(r"Package id \d+:\s+\+([\d.]+)", out)
            if match:
                temps["cpu"] = float(match.group(1))
        except Exception:
            pass

    mem = psutil.virtual_memory()

    return {
        "cpu_percent": cpu_percent,
        "cpu_temp": temps.get("cpu"),
        "mem_used_gb": round(mem.used / (1024 ** 3), 1),
        "mem_total_gb": round(mem.total / (1024 ** 3), 1),
        "mem_percent": mem.percent,
    }


def _get_gpu_stats():
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw,fan.speed,name",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=3,
        )
        parts = [p.strip() for p in out.strip().split(",")]
        return {
            "gpu_temp": int(parts[0]),
            "gpu_util": int(parts[1]),
            "vram_used_mb": int(parts[2]),
            "vram_total_mb": int(parts[3]),
            "power_w": float(parts[4]),
            "fan_percent": int(parts[5]),
            "gpu_name": parts[6],
        }
    except Exception:
        return {}


def _get_vram_temp():
    """Get GDDR6 memory junction temperature via gddr6 tool.

    gddr6 runs in a continuous loop, so we start it, read the first
    temperature value from its output, then kill it.
    """
    if not os.path.isfile(GDDR6_BIN):
        return None
    try:
        proc = subprocess.Popen(
            ["sudo", "-n", GDDR6_BIN],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        # Read output until we get a temperature match
        buf = ""
        import select
        import time
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            ready, _, _ = select.select([proc.stdout], [], [], 0.5)
            if ready:
                chunk = proc.stdout.read(512)
                if not chunk:
                    break
                buf += chunk
                # Format: "VRAM Temps: |  86°C |"
                match = re.search(r"(\d+)\s*°C", buf)
                if match:
                    proc.kill()
                    proc.wait()
                    return int(match.group(1))
        proc.kill()
        proc.wait()
    except Exception:
        pass
    return None


@PromptServer.instance.routes.get("/system-monitor/stats")
async def get_system_stats(request):
    loop = asyncio.get_event_loop()
    cpu_stats, gpu_stats, vram_temp = await asyncio.gather(
        loop.run_in_executor(None, _get_cpu_stats),
        loop.run_in_executor(None, _get_gpu_stats),
        loop.run_in_executor(None, _get_vram_temp),
    )

    result = {**cpu_stats, **gpu_stats}
    if vram_temp is not None:
        result["vram_temp"] = vram_temp

    return web.json_response(result)
