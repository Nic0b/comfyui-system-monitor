"""Backend API for system monitoring stats."""

import asyncio
import atexit
import os
import re
import select
import subprocess
import threading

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


class Gddr6Monitor:
    """Persistent background monitor for GDDR6 memory junction temperature.

    Keeps a single gddr6 process running and continuously parses its output
    to maintain an up-to-date temperature reading.
    """

    def __init__(self):
        self._temp = None
        self._proc = None
        self._thread = None
        self._stop = threading.Event()

    def start(self):
        if not os.path.isfile(GDDR6_BIN):
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        atexit.register(self.stop)

    def stop(self):
        self._stop.set()
        if self._proc and self._proc.poll() is None:
            self._proc.kill()
            self._proc.wait()

    def _run(self):
        while not self._stop.is_set():
            try:
                self._proc = subprocess.Popen(
                    ["sudo", "-n", GDDR6_BIN],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                )
                buf = ""
                while not self._stop.is_set():
                    ready, _, _ = select.select([self._proc.stdout], [], [], 1.0)
                    if ready:
                        chunk = self._proc.stdout.read(512)
                        if not chunk:
                            break
                        buf += chunk
                        # Parse all temps, keep the last one
                        matches = re.findall(r"(\d+)\s*°C", buf)
                        if matches:
                            self._temp = int(matches[-1])
                            # Keep only the tail to avoid unbounded growth
                            buf = buf[-64:]
            except Exception:
                pass
            finally:
                if self._proc and self._proc.poll() is None:
                    self._proc.kill()
                    self._proc.wait()
            # If process died, restart after a short delay
            if not self._stop.is_set():
                self._stop.wait(5)

    @property
    def temperature(self):
        return self._temp


# Start the persistent monitor
_gddr6_monitor = Gddr6Monitor()
_gddr6_monitor.start()


@PromptServer.instance.routes.get("/system-monitor/stats")
async def get_system_stats(request):
    loop = asyncio.get_event_loop()
    cpu_stats, gpu_stats = await asyncio.gather(
        loop.run_in_executor(None, _get_cpu_stats),
        loop.run_in_executor(None, _get_gpu_stats),
    )

    result = {**cpu_stats, **gpu_stats}
    vram_temp = _gddr6_monitor.temperature
    if vram_temp is not None:
        result["vram_temp"] = vram_temp

    return web.json_response(result)
