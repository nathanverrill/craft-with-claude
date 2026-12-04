"""Sample the computer while a test runs: memory, swap, CPU, the model in Ollama, the
Minecraft container and the server's ticks per second.

    with Monitor() as m:
        ...                       # the test
    m.summary()                   # peaks and averages

Everything is read with ordinary macOS and Docker commands (vm_stat, sysctl, ps, ollama ps,
docker stats) and the bridge's own RCON connection, once a second (the slower ones every 5 s).
"""
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run(*cmd: str, timeout: float = 10) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def total_memory_gb() -> float:
    return int(run("sysctl", "-n", "hw.memsize") or 0) / 2**30


def memory() -> dict:
    """Used memory as Activity Monitor counts it (app + wired + compressed), swap and free %."""
    vm = run("vm_stat")
    page = int(re.search(r"page size of (\d+)", vm)[1]) if "page size" in vm else 16384
    pages = {k.strip(): int(v.strip().rstrip(".")) for k, v in re.findall(r"^(.+?):\s+(\d+)\.?$", vm, re.M)}
    gb = lambda *keys: sum(pages.get(k, 0) for k in keys) * page / 2**30  # noqa: E731
    app = gb("Anonymous pages") - gb("Pages purgeable")
    used = app + gb("Pages wired down") + gb("Pages occupied by compressor")
    swap = run("sysctl", "-n", "vm.swapusage")
    m = re.search(r"used = ([\d.]+)M", swap)
    level = run("sysctl", "-n", "kern.memorystatus_level").strip()
    return {"used_gb": round(used, 2), "swap_gb": round(float(m[1]) / 1024, 2) if m else None,
            "free_pct": int(level) if level.isdigit() else None}


def cpu_pct() -> float:
    """All processes' CPU, as a share of the whole machine."""
    total = sum(float(v) for v in run("ps", "-A", "-o", "%cpu=").split() if v.replace(".", "").isdigit())
    cores = int(run("sysctl", "-n", "hw.ncpu") or 1)
    return round(total / cores, 1)


def ollama_gb() -> float | None:
    """Memory of the loaded model(s), from `ollama ps`."""
    total = 0.0
    for line in run("ollama", "ps").splitlines()[1:]:
        m = re.search(r"([\d.]+) (GB|MB)", line)
        if m:
            total += float(m[1]) / (1024 if m[2] == "MB" else 1)
    return round(total, 2)


def server_gb() -> float | None:
    """The Minecraft container's memory, from `docker stats` (only names and memory are read)."""
    out = run("docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}")
    for line in out.splitlines():
        m = re.search(r"([\d.]+)(GiB|MiB)", line)
        if m and ("mc" in line.lower() or "minecraft" in line.lower() or "paper" in line.lower()):
            return round(float(m[1]) / (1024 if m[2] == "MiB" else 1), 2)
    return None


def server_tps() -> float | None:
    """The last minute's ticks per second (20 is full speed), from Paper's `tps` command."""
    out = subprocess.run([sys.executable, "-m", "bridge", "cmd", "tps"], cwd=ROOT, capture_output=True,
                         text=True, timeout=10).stdout
    m = re.search(r"([\d.]+)\*?,", re.sub(r"§.", "", out))
    return float(m[1]) if m else None


class Monitor:
    def __init__(self, every: float = 1.0):
        self.every, self.samples, self._stop = every, [], threading.Event()

    def __enter__(self):
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join(timeout=15)

    def _loop(self):
        n = 0
        while not self._stop.is_set():
            s = {"t": time.time(), "cpu_pct": cpu_pct(), **memory()}
            if n % 5 == 0:
                s.update(model_gb=ollama_gb(), server_gb=server_gb())
                try:
                    s["tps"] = server_tps()
                except (OSError, subprocess.TimeoutExpired):
                    pass
            self.samples.append(s)
            n += 1
            self._stop.wait(self.every)

    def summary(self) -> dict:
        def col(k):
            return [s[k] for s in self.samples if s.get(k) is not None]

        def peak(k):
            return max(col(k), default=None)

        def avg(k):
            v = col(k)
            return round(sum(v) / len(v), 1) if v else None

        return {"samples": len(self.samples), "total_gb": round(total_memory_gb(), 1),
                "used_gb_peak": peak("used_gb"), "used_gb_avg": avg("used_gb"),
                "swap_gb_peak": peak("swap_gb"), "free_pct_min": min(col("free_pct"), default=None),
                "cpu_pct_peak": peak("cpu_pct"), "cpu_pct_avg": avg("cpu_pct"),
                "model_gb": peak("model_gb"), "server_gb": peak("server_gb"),
                "tps_min": min(col("tps"), default=None)}


if __name__ == "__main__":
    with Monitor() as m:
        time.sleep(6)
    print(m.summary())
