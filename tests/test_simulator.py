from __future__ import annotations

from dram_hbm_sim.simulator import Simulator
from dram_hbm_sim.trace import generate_trace


def test_simulator_completes_all_requests(small_config) -> None:
    trace = generate_trace("sequential", 100, small_config)
    result = Simulator(small_config).run(trace)

    assert len(result.completed_requests) == 100
    assert all(request.completed for request in result.completed_requests)
    assert result.total_cycles > 0


def test_metrics_return_valid_values(small_config) -> None:
    trace = generate_trace("mixed", 100, small_config, seed=11)
    result = Simulator(small_config).run(trace)
    metrics = result.metrics

    assert metrics.reads + metrics.writes == 100
    assert metrics.average_latency_cycles > 0
    assert metrics.p95_latency_cycles >= metrics.average_latency_cycles
    assert 0.0 <= metrics.row_buffer_hit_rate <= 1.0
    assert 0.0 <= metrics.row_buffer_miss_rate <= 1.0
    assert metrics.bank_conflict_count >= 0
    assert metrics.effective_bandwidth_gb_s > 0
