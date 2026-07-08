"""Convenience facade for loading configs, generating traces, and running sims."""

from __future__ import annotations

from pathlib import Path

from dram_hbm_sim.config import MemoryConfig, load_config
from dram_hbm_sim.metrics import export_metrics_csv
from dram_hbm_sim.simulator import SimulationResult, Simulator
from dram_hbm_sim.trace import generate_trace


class MemorySystem:
    def __init__(self, config: MemoryConfig) -> None:
        self.config = config

    @classmethod
    def from_yaml(cls, path: str | Path) -> "MemorySystem":
        return cls(load_config(path))

    def run_pattern(
        self,
        pattern: str,
        requests: int,
        scheduler: str | None = None,
        seed: int = 1,
        export_path: str | Path | None = None,
    ) -> SimulationResult:
        trace = generate_trace(pattern, requests, self.config, seed=seed)
        result = Simulator(self.config, scheduler=scheduler).run(trace)
        if export_path is not None:
            row = {
                "config": self.config.name,
                "pattern": pattern,
                "scheduler": scheduler or self.config.scheduler,
                **result.metrics.to_dict(),
            }
            export_metrics_csv(export_path, [row])
        return result
