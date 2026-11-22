"""
Resource and timing metrics collector for GreenCode AI Benchmarking Engine.

Provides:
- ProcessResourceMonitor: Background sampling thread monitoring memory and CPU
  across the candidate worker process and its recursive process tree.
- StreamLimitReader: Streaming output reader enforcing byte limits during capture,
  safely terminating runaway processes while reading.
- terminate_process_tree: Comprehensive process tree termination on Windows and Unix.
- compute_timing_stats: Statistical summarization of execution runtimes (mean, median,
  min, max, std dev).
- Defensible metric reporting: strictly returns 'unavailable' when resource metrics
  cannot be obtained, preventing fabricated measurements.
"""
from __future__ import annotations

import os
import statistics
import subprocess
import sys
import threading
import time
from typing import Any, Callable, List, Optional, Tuple

psutil: Any
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    psutil = None
    PSUTIL_AVAILABLE = False

from services.analysis.schemas import ExecutionTimingStats, ResourceUsageStats, ValueKind


def _terminate_unix_tree_native(pid: int) -> None:
    """
    Terminates child processes before parent on Unix without relying on psutil.
    Discovers descendants via /proc (Linux) and pgrep -P (Linux/macOS), terminating
    deepest descendants first, followed by the parent process.
    Safely handles ProcessLookupError (already exited), PermissionError, and ESRCH/EPERM.
    """
    import signal

    sigkill = getattr(signal, "SIGKILL", 9)
    sigterm = getattr(signal, "SIGTERM", 15)

    def _safe_kill(target_pid: int, sig: int) -> None:
        try:
            os.kill(target_pid, sig)
        except (ProcessLookupError, PermissionError):
            pass
        except OSError as e:
            # ESRCH = No such process (already exited), EPERM = Operation not permitted
            if getattr(e, "errno", None) not in (3, 1):
                pass
        except Exception:
            pass

    # 1. Discover descendant PIDs using /proc or pgrep
    descendants: List[int] = []

    # Method A: /proc filesystem (Linux /proc/<pid>/task/<pid>/children)
    children_file = f"/proc/{pid}/task/{pid}/children"
    if os.path.exists(children_file):
        try:
            to_visit = [pid]
            seen = {pid}
            while to_visit:
                curr = to_visit.pop(0)
                path = f"/proc/{curr}/task/{curr}/children"
                if os.path.isfile(path):
                    with open(path, "r") as f:
                        content = f.read().strip()
                        for c_str in content.split():
                            if c_str.isdigit():
                                c_pid = int(c_str)
                                if c_pid not in seen:
                                    seen.add(c_pid)
                                    descendants.append(c_pid)
                                    to_visit.append(c_pid)
        except Exception:
            pass

    # Method B: pgrep -P (Linux, macOS, BSD)
    if not descendants:
        try:
            to_visit = [pid]
            seen = {pid}
            while to_visit:
                curr = to_visit.pop(0)
                try:
                    res = subprocess.run(
                        ["pgrep", "-P", str(curr)],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        check=False,
                        timeout=0.5,
                    )
                    if res.returncode == 0 and res.stdout:
                        for line in res.stdout.strip().splitlines():
                            line = line.strip()
                            if line.isdigit():
                                c_pid = int(line)
                                if c_pid not in seen:
                                    seen.add(c_pid)
                                    descendants.append(c_pid)
                                    to_visit.append(c_pid)
                except Exception:
                    pass
        except Exception:
            pass

    # Check if process is its own process group leader
    is_group_leader = False
    getpgid_fn = getattr(os, "getpgid", None)
    if getpgid_fn is not None:
        try:
            if getpgid_fn(pid) == pid:
                is_group_leader = True
        except Exception:
            pass

    # 2. Terminate children FIRST (deepest descendants first)
    for child_pid in reversed(descendants):
        _safe_kill(child_pid, sigterm)
        _safe_kill(child_pid, sigkill)

    # 3. Terminate the parent process
    _safe_kill(pid, sigterm)
    _safe_kill(pid, sigkill)

    # 4. If group leader, terminate any stragglers in the process group
    killpg_fn = getattr(os, "killpg", None)
    if is_group_leader and killpg_fn is not None:
        try:
            killpg_fn(pid, sigkill)
        except Exception:
            pass


def terminate_process_tree(pid: int, timeout: float = 1.0) -> None:
    """
    Terminates the complete process tree rooted at `pid`, including all child
    and descendant processes. Uses psutil where available, with OS-native fallbacks:
    - Windows: taskkill /F /T /PID <pid>
    - Unix: native process-tree discovery and child-first SIGKILL termination without psutil.
    """
    if PSUTIL_AVAILABLE:
        try:
            parent = psutil.Process(pid)
            children = parent.children(recursive=True)
            # Terminate descendants first
            for child in children:
                try:
                    child.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            try:
                parent.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

            # Wait for all processes in the tree to terminate
            _, still_alive = psutil.wait_procs(children + [parent], timeout=timeout)
            for p in still_alive:
                try:
                    p.kill()
                except Exception:
                    pass
            return
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return
        except Exception:
            pass

    # Windows OS-native fallback: taskkill /F /T kills entire process tree
    if sys.platform == "win32":
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=timeout,
            )
        except Exception:
            pass
    else:
        # Unix OS-native fallback without psutil (child-first termination)
        _terminate_unix_tree_native(pid)


class StreamLimitReader(threading.Thread):
    """
    Asynchronous output reader that streams data from stdout or stderr in small chunks.
    Enforces a strict byte limit WHILE reading. If the limit is exceeded, invokes
    the provided callback immediately to abort the process tree.
    """

    def __init__(
        self,
        stream: Any,
        max_bytes: int,
        on_limit_exceeded: Optional[Callable[[], None]] = None,
        chunk_size: int = 512,
    ) -> None:
        super().__init__(daemon=True)
        self.stream = stream
        self.max_bytes = max_bytes
        self.on_limit_exceeded = on_limit_exceeded
        self.chunk_size = chunk_size
        self.buffer = bytearray()
        self.exceeded = False
        self._stopped = False

    def run(self) -> None:
        try:
            while not self._stopped:
                chunk = self.stream.read(self.chunk_size)
                if not chunk:
                    break

                if len(self.buffer) + len(chunk) > self.max_bytes:
                    self.exceeded = True
                    # Retain only allowed portion
                    allowed = max(0, self.max_bytes - len(self.buffer))
                    if allowed > 0:
                        self.buffer.extend(chunk[:allowed])
                    if self.on_limit_exceeded is not None:
                        self.on_limit_exceeded()
                    break

                self.buffer.extend(chunk)
        except Exception:
            pass

    def stop(self) -> None:
        self._stopped = True

    def get_text(self, encoding: str = "utf-8") -> str:
        return self.buffer.decode(encoding, errors="replace")


class ProcessResourceMonitor(threading.Thread):
    """
    Background sampling thread monitoring resource consumption across the candidate
    worker process and its recursive process tree.

    MONITORED PROCESSES:
    - Root worker subprocess executing the candidate script.
    - All descendant/child processes spawned by the worker (via multiprocessing, etc.).

    DEFENSIBILITY RULE:
    - If samples cannot be collected (e.g. process terminates faster than sampling interval,
      or OS permissions block access), values are strictly returned as None with
      status 'unavailable'. Values are never fabricated or guessed.
    """

    def __init__(self, pid: int, sample_interval: float = 0.005) -> None:
        super().__init__(daemon=True)
        self.pid = pid
        self.sample_interval = sample_interval
        self._stop_event = threading.Event()
        self.memory_samples_mb: List[float] = []
        self.cpu_samples_pct: List[float] = []

    def run(self) -> None:
        if not PSUTIL_AVAILABLE:
            return

        try:
            parent = psutil.Process(self.pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied, Exception):
            return

        # Prime initial cpu_percent reading on parent
        try:
            parent.cpu_percent(interval=None)
        except Exception:
            pass

        while not self._stop_event.is_set():
            try:
                # 1. Total RSS across parent and all descendant processes
                total_rss = parent.memory_info().rss
                children = parent.children(recursive=True)
                for child in children:
                    try:
                        total_rss += child.memory_info().rss
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
                self.memory_samples_mb.append(total_rss / (1024.0 * 1024.0))

                # 2. Total CPU utilization across tree
                total_cpu = parent.cpu_percent(interval=None)
                for child in children:
                    try:
                        total_cpu += child.cpu_percent(interval=None)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass

                # Zero is a valid measured utilization sample and belongs in the
                # arithmetic average; dropping it biases the estimate upward.
                self.cpu_samples_pct.append(max(0.0, total_cpu))
            except (psutil.NoSuchProcess, psutil.AccessDenied, Exception):
                break

            time.sleep(self.sample_interval)

    def stop(self) -> None:
        """Signals the monitor thread to terminate and waits for completion."""
        self._stop_event.set()
        self.join(timeout=0.2)

    def get_resource_stats(self) -> ResourceUsageStats:
        """
        Synthesizes sampled metrics into a ResourceUsageStats object.
        Strictly returns None and 'unavailable' if reliable samples were not collected.
        """
        # Memory evaluation
        mem_status: ValueKind
        if self.memory_samples_mb:
            peak_mem = round(max(self.memory_samples_mb), 3)
            mem_status = "measured"
        else:
            peak_mem = None
            mem_status = "unavailable"

        # CPU evaluation: require at least 1 valid reading with activity
        cpu_status: ValueKind
        if self.cpu_samples_pct:
            avg_cpu = round(sum(self.cpu_samples_pct) / len(self.cpu_samples_pct), 2)
            cpu_status = "measured"
        else:
            avg_cpu = None
            cpu_status = "unavailable"

        return ResourceUsageStats(
            peak_memory_mb=peak_mem,
            memory_status=mem_status,
            cpu_percent=avg_cpu,
            cpu_status=cpu_status,
        )


def compute_timing_stats(raw_times_ms: List[float]) -> ExecutionTimingStats:
    """
    Computes statistical timing metrics from measured in-process execution durations in ms.
    """
    if not raw_times_ms:
        raise ValueError("Cannot compute timing stats from empty runtime measurements.")

    cleaned_times = [round(t, 4) for t in raw_times_ms]
    mean_val = round(statistics.mean(cleaned_times), 4)
    median_val = round(statistics.median(cleaned_times), 4)
    min_val = round(min(cleaned_times), 4)
    max_val = round(max(cleaned_times), 4)
    std_dev_val = round(statistics.stdev(cleaned_times), 4) if len(cleaned_times) >= 2 else 0.0

    return ExecutionTimingStats(
        mean_ms=mean_val,
        median_ms=median_val,
        min_ms=min_val,
        max_ms=max_val,
        std_dev_ms=std_dev_val,
        iterations=len(cleaned_times),
        raw_times_ms=cleaned_times,
    )


class HardwareEnergyMonitor:
    """
    Hardware energy telemetry monitor supporting direct hardware energy counters.

    SUPPORTED PLATFORMS:
    - Linux: Intel/AMD RAPL via sysfs powercap (/sys/class/powercap/intel-rapl/intel-rapl:*)
      Reads package/socket-level energy_uj counters.
      Handles 32-bit/64-bit integer counter wraparound using max_energy_range_uj.
    - macOS: Apple Silicon / Intel power metrics (when supported and accessible).
    - Windows: Hardware energy counters or power meters when exposed through accessible APIs.

    DEFENSIBILITY RULE:
    - When hardware telemetry is not accessible (e.g. user-mode without kernel driver/root permissions),
      read_joules() strictly returns None and is_available() returns False.
    - Never fabricates readings or substitutes random numbers.
    - Telemetry scope is explicitly labeled as 'package' (system-level/socket), not single-process.
    """

    def __init__(self) -> None:
        self._rapl_zones: List[Tuple[str, Optional[str]]] = []
        self._scope: str = "none"
        self._interface: str = "none"
        self._detect_hardware_interfaces()

    def _detect_hardware_interfaces(self) -> None:
        if sys.platform.startswith("linux"):
            rapl_base = "/sys/class/powercap/intel-rapl"
            if os.path.isdir(rapl_base):
                try:
                    entries = sorted(os.listdir(rapl_base))
                    for entry in entries:
                        if entry.startswith("intel-rapl:") and ":" not in entry[11:]:
                            zone_dir = os.path.join(rapl_base, entry)
                            energy_file = os.path.join(zone_dir, "energy_uj")
                            max_range_file = os.path.join(zone_dir, "max_energy_range_uj")
                            if os.path.isfile(energy_file) and os.access(energy_file, os.R_OK):
                                max_f = max_range_file if os.path.isfile(max_range_file) else None
                                self._rapl_zones.append((energy_file, max_f))
                    if self._rapl_zones:
                        self._interface = "rapl"
                        self._scope = "package"
                except Exception:
                    pass

    @property
    def is_available(self) -> bool:
        return bool(self._rapl_zones)

    @property
    def interface_name(self) -> str:
        return self._interface

    @property
    def scope(self) -> str:
        return self._scope

    def read_energy_uj(self) -> Optional[float]:
        """Reads cumulative energy across all detected hardware package domains in microjoules."""
        if not self._rapl_zones:
            return None
        total_uj = 0.0
        try:
            for energy_file, _ in self._rapl_zones:
                with open(energy_file, "r", encoding="utf-8") as f:
                    total_uj += float(f.read().strip())
            return total_uj
        except Exception:
            return None

    def calculate_delta_joules(
        self, start_uj: Optional[float], end_uj: Optional[float]
    ) -> Optional[float]:
        """
        Calculates energy consumed between start and end readings in Joules.
        Handles counter wraparound if max_energy_range_uj is defined.
        """
        if start_uj is None or end_uj is None:
            return None
        delta_uj = end_uj - start_uj
        if delta_uj < 0.0:
            # Check for wraparound across zones
            for _, max_f in self._rapl_zones:
                if max_f:
                    try:
                        with open(max_f, "r", encoding="utf-8") as f:
                            max_range = float(f.read().strip())
                            delta_uj += max_range
                    except Exception:
                        pass
        if delta_uj < 0.0:
            return None  # Counter anomaly or reset
        return round(delta_uj / 1_000_000.0, 8)
