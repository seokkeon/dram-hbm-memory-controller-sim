# AGENTS.md

This repository is an educational DRAM / HBM memory controller simulator for a semiconductor portfolio.

## Install Dependencies

Use Python 3.10 or newer.

```bash
python -m pip install -e .[dev]
```

If your shell does not like extras syntax, install the package and test tools separately:

```bash
python -m pip install -e .
python -m pip install pytest
```

## Run Tests

```bash
pytest
```

## Run The Simulator

```bash
python -m dram_hbm_sim.cli run --config configs/hbm3_like.yaml --pattern sequential --requests 10000
python -m dram_hbm_sim.cli run --config configs/hbm3_like.yaml --pattern random --requests 10000
python -m dram_hbm_sim.cli compare --requests 10000
```

The CLI writes CSV summaries into `results/` by default.

## Design Principles

- Keep the simulator modular and readable.
- Prefer dataclasses and type hints for concepts such as configs, requests, metrics, and controller state.
- Model the important educational behaviors: channels, pseudo-channels, banks, rows, columns, row buffers, bank conflicts, refresh overhead, latency, and bandwidth.
- Do not overclaim JEDEC accuracy. This project is technically credible, but intentionally simplified.
- Keep explanations semiconductor-portfolio friendly: show the tradeoffs, assumptions, and why HBM-style organization improves effective bandwidth.
- Keep dependencies light. PyYAML is used for configs; pytest is used for tests.
- Add tests when changing scheduling, mapping, refresh, or metrics behavior.

## Accuracy Boundaries

This project does not model ranks, bank groups, command bus contention, read/write turnaround penalties, training, ECC, thermal throttling, or vendor-specific HBM/DDR timing tables. Treat the configs as simplified educational profiles, not datasheets.
