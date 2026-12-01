"""Build a self-contained browser view from real simulator runs."""
import argparse
import json
import webbrowser
from dataclasses import asdict
from pathlib import Path

from dram_hbm_sim.config import load_config
from dram_hbm_sim.simulator import Simulator
from dram_hbm_sim.trace import SUPPORTED_PATTERNS, generate_trace

ROOT = Path(__file__).resolve().parents[1]


def build(count, seed):
    experiments = {}
    for profile in ("ddr5", "hbm3"):
        config = load_config(ROOT / "configs" / f"{profile}_like.yaml")
        experiments[profile] = {}
        for pattern in sorted(SUPPORTED_PATTERNS):
            comparison = {}
            for policy in ("fifo", "fr_fcfs"):
                trace = generate_trace(pattern, count, config, seed=seed)
                result = Simulator(config, scheduler=policy).run(trace)
                comparison[policy] = {
                    "metrics": result.metrics.to_dict(),
                    "requests": [
                        {
                            "id": r.request_id, "address": hex(r.address),
                            "operation": r.operation, "mapped": asdict(r.mapped),
                            "arrival": r.arrival_cycle, "start": r.start_service_cycle,
                            "end": r.completion_cycle, "hit": r.row_buffer_hit,
                        }
                        for r in result.completed_requests
                    ],
                }
            experiments[profile][pattern] = comparison
    return {"count": count, "seed": seed, "experiments": experiments}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=256)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.requests <= 1024:
        parser.error("Choose 1 to 1024 requests per workload.")
    data = build(args.requests, args.seed)
    template = Path(__file__).with_name("explorer.html").read_text(encoding="utf-8")
    payload = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    output = ROOT / "results" / "explorer.html"
    output.parent.mkdir(exist_ok=True)
    output.write_text(template.replace("__SIMULATION_DATA__", payload), encoding="utf-8")
    print(output)
    if not args.no_open:
        webbrowser.open(output.as_uri())


if __name__ == "__main__":
    main()
