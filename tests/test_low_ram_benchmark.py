"""TDD tests for the no-GPU memory and response-time measurement (Task 5.2)."""

import json
import pathlib

from scripts import benchmark_low_ram as bench

STORED = pathlib.Path(__file__).resolve().parent.parent / "models" / "efficiency_benchmark.json"


def test_peak_memory_and_installed_memory_are_read_from_the_system():
    block = bytearray(50 * 1024 * 1024)
    assert bench.peak_memory_mb(bench.current_process_handle()) > 50 and len(block)
    assert 1 < bench.installed_memory_gb() < 4096


def test_response_times_are_summarised_without_hiding_the_slowest():
    out = bench.summarise_times([0.2, 0.1, 0.9])
    assert out == {"requests": 3, "median_sec": 0.2, "max_sec": 0.9}


def test_saving_keeps_the_other_benchmark_results(tmp_path):
    path = tmp_path / "bench.json"
    path.write_text(json.dumps({"device": "cuda"}), encoding="utf-8")
    bench.save_result({"cuda_available": False}, str(path))
    assert json.loads(path.read_text(encoding="utf-8")) == {"device": "cuda", "tanpa_gpu": {"cuda_available": False}}


def test_stored_result_is_a_cpu_run_and_names_the_real_device():
    out = json.loads(STORED.read_text(encoding="utf-8"))["tanpa_gpu"]
    assert out["cuda_available"] is False
    assert out["peak_ram_mb"]["halaman_tersimpan"] > 100
    assert out["peak_ram_mb"]["setelah_analisis_langsung"] >= out["peak_ram_mb"]["halaman_tersimpan"]
    assert set(out["halaman_tersimpan"]) == {"beranda", "brand", "produk"}
    assert all(page["requests"] >= 10 for page in out["halaman_tersimpan"].values())
    assert "bukan perangkat 8 GB" in out["catatan"] or out["installed_ram_gb"] <= 8.5
