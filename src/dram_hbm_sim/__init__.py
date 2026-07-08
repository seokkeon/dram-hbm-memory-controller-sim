"""Educational DRAM/HBM memory controller simulator."""

from dram_hbm_sim.config import MemoryConfig, TimingConfig, load_config
from dram_hbm_sim.request import MemoryRequest
from dram_hbm_sim.simulator import SimulationResult, Simulator

__all__ = [
    "MemoryConfig",
    "MemoryRequest",
    "SimulationResult",
    "Simulator",
    "TimingConfig",
    "load_config",
]

__version__ = "0.1.0"
