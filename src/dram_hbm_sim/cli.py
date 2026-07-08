"""Command-line interface for the DRAM/HBM simulator."""

from __future__ import annotations

import argparse
from pathlib import Path

from dram_hbm_sim.config import load_config
from dram_hbm_sim.metrics import export_metrics_csv
from dram_hbm_sim.simulator import Simulator
from dram_hbm_sim.trace import SUPPORTED_PATTERNS, generate_trace


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dram-hbm-sim",
        description="Educational DRAM/HBM memory controller simulator",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="run one configuration and pattern")
    run_parser.add_argument("--config", required=True, help="YAML config path")
    run_parser.add_argument(
        "--pattern",
        default="sequential",
        choices=sorted(SUPPORTED_PATTERNS),
        help="trace pattern",
    )
    run_parser.add_argument("--requests", type=int, default=10_000)
    run_parser.add_argument("--scheduler", choices=["fifo", "fr_fcfs"], default=None)
    run_parser.add_argument("--seed", type=int, default=1)
    run_parser.add_argument("--output", default=None, help="CSV output path")
    run_parser.add_argument("--no-export", action="store_true", help="skip CSV export")
    run_parser.set_defaults(func=_run_command)

    compare_parser = subparsers.add_parser(
        "compare",
        help="compare DDR5-like and HBM3-like configs on common patterns",
    )
    compare_parser.add_argument("--requests", type=int, default=10_000)
    compare_parser.add_argument("--seed", type=int, default=1)
    compare_parser.add_argument(
        "--patterns",
        nargs="+",
        default=["sequential", "random", "row_friendly", "row_hostile"],
        choices=sorted(SUPPORTED_PATTERNS),
    )
    compare_parser.add_argument("--ddr5-config", default="configs/ddr5_like.yaml")
    compare_parser.add_argument("--hbm3-config", default="configs/hbm3_like.yaml")
    compare_parser.add_argument("--scheduler", choices=["fifo", "fr_fcfs"], default=None)
    compare_parser.add_argument("--output", default="results/compare.csv")
    compare_parser.set_defaults(func=_compare_command)

    args = parser.parse_args(argv)
    return args.func(args)


def _run_command(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    trace = generate_trace(args.pattern, args.requests, config, seed=args.seed)
    result = Simulator(config, scheduler=args.scheduler).run(trace)

    scheduler = args.scheduler or config.scheduler
    print(f"Config    : {config.name}")
    print(f"Pattern   : {args.pattern}")
    print(f"Scheduler : {scheduler}")
    print()
    print(result.metrics.format_table())

    if not args.no_export:
        output = Path(args.output) if args.output else _default_run_output(config.name, args.pattern)
        export_metrics_csv(
            output,
            [
                {
                    "config": config.name,
                    "pattern": args.pattern,
                    "scheduler": scheduler,
                    **result.metrics.to_dict(),
                }
            ],
        )
        print()
        print(f"CSV written to {output}")
    return 0


def _compare_command(args: argparse.Namespace) -> int:
    config_paths = [Path(args.ddr5_config), Path(args.hbm3_config)]
    rows: list[dict[str, str | int | float]] = []

    for config_path in config_paths:
        config = load_config(config_path)
        for pattern in args.patterns:
            trace = generate_trace(pattern, args.requests, config, seed=args.seed)
            result = Simulator(config, scheduler=args.scheduler).run(trace)
            rows.append(
                {
                    "config": config.name,
                    "pattern": pattern,
                    "scheduler": args.scheduler or config.scheduler,
                    **result.metrics.to_dict(),
                }
            )

    _print_compare_table(rows)
    output = export_metrics_csv(args.output, rows)
    print()
    print(f"CSV written to {output}")
    return 0


def _default_run_output(config_name: str, pattern: str) -> Path:
    safe_name = config_name.lower().replace(" ", "_").replace("/", "_")
    return Path("results") / f"{safe_name}_{pattern}.csv"


def _print_compare_table(rows: list[dict[str, str | int | float]]) -> None:
    headers = [
        "config",
        "pattern",
        "avg_lat",
        "p95",
        "hit_rate",
        "bandwidth",
        "util",
        "cycles",
    ]
    formatted_rows = []
    for row in rows:
        formatted_rows.append(
            [
                str(row["config"]),
                str(row["pattern"]),
                f"{float(row['average_latency_cycles']):.1f}",
                f"{float(row['p95_latency_cycles']):.1f}",
                f"{float(row['row_buffer_hit_rate']) * 100:.1f}%",
                f"{float(row['effective_bandwidth_gb_s']):.2f}",
                f"{float(row['channel_utilization']) * 100:.2f}%",
                str(row["total_cycles"]),
            ]
        )
    widths = [
        max(len(header), *(len(row[index]) for row in formatted_rows))
        for index, header in enumerate(headers)
    ]
    print("  ".join(header.ljust(widths[index]) for index, header in enumerate(headers)))
    print("  ".join("-" * width for width in widths))
    for row in formatted_rows:
        print("  ".join(value.ljust(widths[index]) for index, value in enumerate(row)))


if __name__ == "__main__":
    raise SystemExit(main())
