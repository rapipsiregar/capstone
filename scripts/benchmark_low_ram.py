"""
Memory and Response Time of the Dashboard without a GPU (CD-2: 8 GB RAM laptop) (<= 256 LOC).
Starts a separate server with CUDA hidden, opens pages whose results are stored, then forces live analysis.
Windows only, because the peak memory is read from the Windows process counters.

  python scripts/benchmark_low_ram.py
"""

import ctypes
from ctypes import wintypes
import json
import os
import socket
import statistics
import subprocess
import sys
import time
from typing import Any, Dict, List
from urllib.parse import urlencode
from urllib.request import urlopen

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scripts.benchmark_efficiency import DEFAULT_BENCHMARK_JSON  # noqa: E402

PRODUCT = {"brand": "Envygreen", "product": "Comedo Mask"}
REPEATS = 10
SERVER_CODE = (
    "import torch, uvicorn, sys; assert not torch.cuda.is_available(), 'CUDA masih aktif'; "
    "uvicorn.run('backend.main:app', host='127.0.0.1', port=int(sys.argv[1]), log_level='error')"
)


class _MemoryCounters(ctypes.Structure):
    """Windows PROCESS_MEMORY_COUNTERS."""

    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
        (name, ctypes.c_size_t) for name in (
            "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
            "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage",
        )
    ]


def current_process_handle() -> int:
    """Returns the Windows handle of this process."""
    ctypes.windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    return ctypes.windll.kernel32.GetCurrentProcess()


def peak_memory_mb(handle: int) -> float:
    """Reads the highest amount of RAM a process has used so far."""
    counters = _MemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    read = ctypes.windll.psapi.GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MemoryCounters), wintypes.DWORD]
    if not read(handle, ctypes.byref(counters), counters.cb):
        raise ctypes.WinError()
    return round(counters.PeakWorkingSetSize / 1024 ** 2, 1)


def installed_memory_gb() -> float:
    """Reads the RAM installed in this computer."""
    kilobytes = ctypes.c_ulonglong()
    if not ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kilobytes)):
        raise ctypes.WinError()
    return round(kilobytes.value / 1024 ** 2, 1)


def summarise_times(seconds: List[float]) -> Dict[str, Any]:
    """Reports the median and the slowest response of repeated requests."""
    return {"requests": len(seconds), "median_sec": round(statistics.median(seconds), 3), "max_sec": round(max(seconds), 3)}


def save_result(result: Dict[str, Any], path: str = DEFAULT_BENCHMARK_JSON) -> None:
    """Stores the no-GPU result next to the existing benchmark results."""
    data: Dict[str, Any] = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    data["tanpa_gpu"] = result
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)


def _get(base: str, path: str, params: Dict[str, Any]) -> Any:
    """Requests one API answer and returns it together with the time it took."""
    started = time.perf_counter()
    with urlopen(f"{base}{path}?{urlencode(params)}", timeout=300) as res:
        body = json.load(res)
    return body, time.perf_counter() - started


def _stored_pages(base: str) -> Dict[str, Any]:
    """Opens the three pages repeatedly; a page counts as slow as its slowest API request."""
    pages = {
        "beranda": [("/brands", {"page": 1})],
        "brand": [("/products", {"brand": PRODUCT["brand"], "limit": 10}), ("/brand-reviews", {"brand": PRODUCT["brand"], "limit": 4})],
        "produk": [("/product-detail", {**PRODUCT, "limit": 8})],
    }
    return {name: summarise_times([max(_get(base, *call)[1] for call in calls) for _ in range(REPEATS)]) for name, calls in pages.items()}


def _live_analysis(base: str) -> Dict[str, Any]:
    """Explains two reviews with the sentiment and aspect models, so all models are loaded on the CPU."""
    body, first_page = _get(base, "/product-detail", {**PRODUCT, "limit": 8, "page": 9})
    words = [_get(base, "/review-words", {"review_id": r["review_id"]})[1] for r in body["reviews"][:2]]
    return {"halaman_9_produk_sec": round(first_page, 3), "kata_penentu_sec": [round(s, 3) for s in words]}


def run_benchmark() -> Dict[str, Any]:
    """Measures peak RAM and response times on a server that cannot see the GPU."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": "-1", "APP_MODE": "development"}
    server = subprocess.Popen([sys._base_executable, "-c", SERVER_CODE, str(port)], env={**env, "PYTHONPATH": os.pathsep.join(["."] + sys.path[1:])})
    base, started = f"http://127.0.0.1:{port}/api/v1", time.perf_counter()
    try:
        while True:
            try:
                _get(base, "/health", {})
                break
            except OSError:
                if server.poll() is not None or time.perf_counter() - started > 120:
                    raise RuntimeError("Server uji tidak menyala.")
                time.sleep(0.2)
        startup = time.perf_counter() - started
        handle = int(server._handle)
        first = {"beranda_sec": round(_get(base, "/brands", {"page": 1})[1], 3)}
        stored = _stored_pages(base)
        peak_stored = peak_memory_mb(handle)
        live = _live_analysis(base)
        peak_live = peak_memory_mb(handle)
    finally:
        server.terminate()
        server.wait(timeout=20)
    ram = installed_memory_gb()
    return {
        "cuda_available": False, "tanggal": time.strftime("%Y-%m-%d"), "installed_ram_gb": ram, "cpu_threads": os.cpu_count(),
        "produk_uji": PRODUCT, "server_menyala_sec": round(startup, 2), "permintaan_pertama": first,
        "halaman_tersimpan": stored, "analisis_langsung": live,
        "peak_ram_mb": {"halaman_tersimpan": peak_stored, "setelah_analisis_langsung": peak_live},
        "catatan": f"Diukur di laptop dengan RAM terpasang {ram:g} GB dan CUDA dimatikan, bukan perangkat 8 GB sungguhan."
        " RAM hanya menghitung proses server, tidak termasuk browser dan sistem operasi. Waktu adalah waktu jawaban API, bukan waktu gambar halaman.",
    }


if __name__ == "__main__":
    outcome = run_benchmark()
    save_result(outcome)
    print(json.dumps(outcome, indent=2, ensure_ascii=False), flush=True)
