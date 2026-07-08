"""Compare simplified DDR5-like and HBM3-like configurations."""

from pathlib import Path

from dram_hbm_sim.config import load_config
from dram_hbm_sim.simulator import Simulator
from dram_hbm_sim.trace import generate_trace


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    patterns = ["sequential", "random", "row_friendly", "row_hostile"]
    configs = [
        load_config(root / "configs" / "ddr5_like.yaml"),
        load_config(root / "configs" / "hbm3_like.yaml"),
    ]

    print("config                   pattern       avg_lat  hit_rate  bandwidth")
    print("-----------------------  ------------  -------  --------  ---------")
    for config in configs:
        for pattern in patterns:
            trace = generate_trace(pattern, 5_000, config, seed=3)
            result = Simulator(config).run(trace)
            metrics = result.metrics
            print(
                f"{config.name:<23}  {pattern:<12}  "
                f"{metrics.average_latency_cycles:>7.1f}  "
                f"{metrics.row_buffer_hit_rate:>7.1%}  "
                f"{metrics.effective_bandwidth_gb_s:>8.2f}"
            )


if __name__ == "__main__":
    main()
