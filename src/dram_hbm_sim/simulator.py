"""High-level simulator interface."""

from __future__ import annotations

from dataclasses import dataclass

from dram_hbm_sim.config import MemoryConfig
from dram_hbm_sim.controller import ControllerResult, ControllerStats, MemoryController
from dram_hbm_sim.metrics import SimulationMetrics, calculate_metrics
from dram_hbm_sim.request import MemoryRequest


@dataclass(frozen=True)
class SimulationResult:
    completed_requests: list[MemoryRequest]
    total_cycles: int
    stats: ControllerStats
    metrics: SimulationMetrics

    @classmethod
    def from_controller_result(
        cls,
        controller_result: ControllerResult,
        config: MemoryConfig,
    ) -> "SimulationResult":
        metrics = calculate_metrics(
            controller_result.completed_requests,
            controller_result.total_cycles,
            controller_result.stats,
            config,
        )
        return cls(
            completed_requests=controller_result.completed_requests,
            total_cycles=controller_result.total_cycles,
            stats=controller_result.stats,
            metrics=metrics,
        )


class Simulator:
    def __init__(self, config: MemoryConfig, scheduler: str | None = None) -> None:
        self.config = config
        self.scheduler = scheduler

    def run(self, requests: list[MemoryRequest]) -> SimulationResult:
        controller = MemoryController(self.config, scheduler=self.scheduler)
        controller_result = controller.run(requests)
        return SimulationResult.from_controller_result(controller_result, self.config)
