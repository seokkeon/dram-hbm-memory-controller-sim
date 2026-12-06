# DRAM / HBM Memory Controller Simulator

Built a simplified memory controller simulator to study DRAM and HBM-style memory behavior, including banks, rows, columns, row-buffer hits and misses, read/write latency, refresh timing, and bandwidth calculation. Used the project to analyze how memory organization and access patterns affect performance in high-bandwidth memory systems.


## Open the interactive explorer

From the repository root, use Python 3.10 or later:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python examples/build_explorer.py
```

The last command runs both policies on six workloads for each memory profile and opens `results/explorer.html` in your browser. Start with DDR5-like and Random. Compare FIFO and FR-FCFS, then switch the policy in **Trace a request** to see how long the same request waited and spent in service. All displayed results come from the Python simulator.

The generated HTML works offline and can be shared as a single file. To build a different trace without opening the browser, run `python examples/build_explorer.py --requests 128 --seed 3 --no-open`.

## Overview

`dram-hbm-memory-controller-sim` is a portfolio-quality Python project that models how memory organization and access patterns affect latency, row-buffer hit rate, refresh overhead, bank conflicts, and effective bandwidth.

The simulator is not JEDEC-cycle-accurate. It is designed to be technically credible, easy to inspect, and useful in interviews for explaining DRAM and HBM controller concepts.

## Why This Matters For Memory / HBM Roles

Modern accelerators and CPUs are often limited by memory movement rather than compute. HBM improves throughput by exposing much more parallelism through channels and pseudo-channels, but real performance still depends on locality, scheduling, bank conflicts, refresh overhead, and access pattern quality.

This project demonstrates:

- How row-buffer locality reduces access latency.
- Why random or hostile access patterns increase misses and bank conflicts.
- How HBM-like channel and pseudo-channel parallelism improves bandwidth.
- How a controller policy such as FR-FCFS can improve service order by prioritizing row hits.
- How to turn low-level memory behavior into measurable metrics.

## What The Simulator Models

- Channels and HBM-style pseudo-channels
- Banks, rows, columns, and row-buffer state
- Read and write requests
- Row-buffer hits and misses
- Bank conflicts
- Refresh events and refresh delay
- Per-pseudo-channel data-bus transfer occupancy
- Basic DRAM timing concepts:
  - `t_rcd`: activate-to-read/write delay
  - `t_cl`: CAS latency
  - `t_rp`: precharge delay
  - `t_ras`: minimum row active time
  - `t_burst`: burst transfer time
  - `t_refi`: refresh interval
  - `t_rfc`: refresh cycle time
- FIFO and simplified FR-FCFS scheduling
- Effective bandwidth and channel utilization estimates

## What Is Simplified

The model intentionally omits many production controller details: ranks, bank groups, command/address bus conflicts, read/write turnaround penalties, refresh postponement limits, power states, ECC, thermal throttling, training, and vendor-specific timing tables.

The provided DDR5-like and HBM3-like configurations are educational profiles. They are not official specifications.

## Architecture

```text
Trace generator
      |
      v
+-------------------+       +-------------------+
| MemoryRequest list| ----> | AddressMapper     |
+-------------------+       | channel/pc/bank   |
                            | row/column        |
                            +---------+---------+
                                      |
                                      v
                            +-------------------+
                            | MemoryController  |
                            | FIFO / FR-FCFS    |
                            +---------+---------+
                                      |
                    +-----------------+-----------------+
                    v                                   v
             Bank row buffers                    Refresh model
             busy cycles                         t_refi / t_rfc
                    |                                   |
                    +-----------------+-----------------+
                                      v
                            +-------------------+
                            | Metrics + CSV     |
                            +-------------------+
```

## How DRAM Row Buffers Work

A DRAM bank stores data in rows. Before reading or writing a column, the controller activates the row into the bank's row buffer.

If the next request accesses the same open row, it is a row-buffer hit and can avoid activate/precharge overhead. If it accesses a different row in the same bank, the controller must wait for timing constraints, precharge the old row, activate the new row, and then perform the read or write.

That is why sequential or row-friendly access patterns can be much faster than random row-thrashing patterns.

## Why HBM Improves Bandwidth

HBM stacks memory close to the compute die and exposes many channels or pseudo-channels. In this simulator, the HBM3-like config has more channels, more pseudo-channels, and a wider aggregate interface than the DDR5-like config.

This gives the controller more independent banks to keep busy and more bytes transferred per cycle. The result is higher effective bandwidth, especially when the access pattern can use the available parallelism.

## Install

```bash
cd dram-hbm-memory-controller-sim
python -m pip install -e .[dev]
```

## Run Examples

```bash
python -m dram_hbm_sim.cli run --config configs/hbm3_like.yaml --pattern sequential --requests 10000
python -m dram_hbm_sim.cli run --config configs/hbm3_like.yaml --pattern random --requests 10000
python -m dram_hbm_sim.cli compare --requests 10000
```

You can also run the Python examples:

```bash
python examples/run_sequential.py
python examples/run_random.py
python examples/compare_ddr5_vs_hbm3.py
```

## Trace Patterns

- `sequential`: contiguous burst-sized reads
- `random`: random reads across the configured capacity
- `strided`: fixed-distance access pattern
- `mixed`: random read/write mix
- `row_friendly`: repeatedly accesses columns in the same open row
- `row_hostile`: repeatedly switches rows within the same bank

## Example Output

```text
Config    : HBM3-like educational
Pattern   : sequential
Scheduler : fr_fcfs

Total simulated cycles : 10251
Reads                  : 10000
Writes                 : 0
Average latency        : 68.38 cycles
p95 latency            : 319.00 cycles
Row-buffer hit rate    : 94.88%
Row-buffer miss rate   : 5.12%
Bank conflicts         : 803
Refresh events         : 1
Effective bandwidth    : 124.87 GB/s
Channel utilization    : 24.39%
```

Exact values may differ if you change the config, scheduler, trace pattern, or request count.

## Metrics

- `total_cycles`: final simulated completion cycle.
- `reads` / `writes`: completed request counts.
- `average_latency_cycles`: mean completion minus arrival latency.
- `p95_latency_cycles`: 95th percentile latency.
- `row_buffer_hit_rate`: fraction of requests served from an already-open row.
- `row_buffer_miss_rate`: fraction requiring activate or precharge plus activate.
- `bank_conflict_count`: requests delayed by a busy target bank.
- `refresh_event_count`: number of inserted refresh operations.
- `effective_bandwidth_gb_s`: completed bytes divided by simulated elapsed time.
- `channel_utilization`: effective bandwidth divided by simplified peak bandwidth.

## Project Layout

```text
dram-hbm-memory-controller-sim/
|-- README.md
|-- AGENTS.md
|-- pyproject.toml
|-- requirements.txt
|-- configs/
|   |-- ddr5_like.yaml
|   `-- hbm3_like.yaml
|-- src/
|   `-- dram_hbm_sim/
|       |-- address_mapping.py
|       |-- config.py
|       |-- controller.py
|       |-- memory_system.py
|       |-- metrics.py
|       |-- request.py
|       |-- scheduler.py
|       |-- simulator.py
|       |-- trace.py
|       `-- cli.py
|-- tests/
|-- examples/
`-- results/
```


## Future Improvements

- Add bank groups and ranks.
- Model command bus limits and read/write turnaround penalties.
- Add fairness limits to FR-FCFS.
- Add separate read and write queues.
- Support real trace-file input.
- Add optional matplotlib plots for latency distributions and bandwidth comparisons.
- Calibrate configs against published educational timing examples while still avoiding unsupported JEDEC accuracy claims.
