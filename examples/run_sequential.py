"""Run a sequential access experiment."""

from pathlib import Path

from dram_hbm_sim.config import load_config
from dram_hbm_sim.simulator import Simulator
from dram_hbm_sim.trace import generate_trace


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    config = load_config(root / "configs" / "hbm3_like.yaml")
    trace = generate_trace("sequential", 10_000, config)
    result = Simulator(config).run(trace)
    print(result.metrics.format_table())


if __name__ == "__main__":
    main()
