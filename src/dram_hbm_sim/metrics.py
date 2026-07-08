"""Metric calculation and CSV export."""

from __future__ import annotations

import csv
import math
from dataclasses import asdict, dataclass
from pathlib import Path

from dram_hbm_sim.config import MemoryConfig
from dram_hbm_sim.controller import ControllerStats
from dram_hbm_sim.request import MemoryRequest


@dataclass(frozen=True)
class SimulationMetrics:
    total_cycles: int
    reads: int
    writes: int
    average_latency_cycles: float
    p95_latency_cycles: float
    row_buffer_hit_rate: float
    row_buffer_miss_rate: float
    bank_conflict_count: int
    refresh_event_count: int
    refresh_cycles: int
    effective_bandwidth_gb_s: float
    channel_utilization: float

    def to_dict(self) -> dict[str, int | float]:
        return asdict(self)

    def format_table(self) -> str:
        rows = [
            ("Total simulated cycles", f"{self.total_cycles}"),
            ("Reads", f"{self.reads}"),
            ("Writes", f"{self.writes}"),
            ("Average latency", f"{self.average_latency_cycles:.2f} cycles"),
            ("p95 latency", f"{self.p95_latency_cycles:.2f} cycles"),
            ("Row-buffer hit rate", f"{self.row_buffer_hit_rate:.2%}"),
            ("Row-buffer miss rate", f"{self.row_buffer_miss_rate:.2%}"),
            ("Bank conflicts", f"{self.bank_conflict_count}"),
            ("Refresh events", f"{self.refresh_event_count}"),
            ("Effective bandwidth", f"{self.effective_bandwidth_gb_s:.2f} GB/s"),
            ("Channel utilization", f"{self.channel_utilization:.2%}"),
        ]
        width = max(len(label) for label, _ in rows)
        return "\n".join(f"{label:<{width}} : {value}" for label, value in rows)


def calculate_metrics(
    requests: list[MemoryRequest],
    total_cycles: int,
    stats: ControllerStats,
    config: MemoryConfig,
) -> SimulationMetrics:
    completed = [request for request in requests if request.completed]
    latencies = [request.latency_cycles or 0 for request in completed]
    reads = sum(1 for request in completed if request.operation == "READ")
    writes = sum(1 for request in completed if request.operation == "WRITE")
    total_row_events = stats.row_hits + stats.row_misses
    total_bytes = sum(request.size_bytes for request in completed)

    average_latency = sum(latencies) / len(latencies) if latencies else 0.0
    p95_latency = _percentile(latencies, 0.95)
    hit_rate = stats.row_hits / total_row_events if total_row_events else 0.0
    miss_rate = stats.row_misses / total_row_events if total_row_events else 0.0

    elapsed_ns = total_cycles * config.cycle_time_ns
    effective_bandwidth = total_bytes / elapsed_ns if elapsed_ns > 0 else 0.0
    peak_bandwidth = config.peak_bandwidth_gb_s
    utilization = effective_bandwidth / peak_bandwidth if peak_bandwidth > 0 else 0.0

    return SimulationMetrics(
        total_cycles=total_cycles,
        reads=reads,
        writes=writes,
        average_latency_cycles=average_latency,
        p95_latency_cycles=p95_latency,
        row_buffer_hit_rate=hit_rate,
        row_buffer_miss_rate=miss_rate,
        bank_conflict_count=stats.bank_conflicts,
        refresh_event_count=stats.refresh_events,
        refresh_cycles=stats.refresh_cycles,
        effective_bandwidth_gb_s=effective_bandwidth,
        channel_utilization=utilization,
    )


def export_metrics_csv(
    path: str | Path,
    rows: list[dict[str, str | int | float]],
) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError("rows must not be empty")

    fieldnames = list(rows[0].keys())
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return output_path


def _percentile(values: list[int], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return float(ordered[index])
