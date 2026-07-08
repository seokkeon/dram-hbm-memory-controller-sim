from __future__ import annotations

import pytest

from dram_hbm_sim.config import MemoryConfig, TimingConfig


@pytest.fixture
def small_config() -> MemoryConfig:
    return make_config()


def make_config(
    *,
    mapping: str = "row_bank_column",
    scheduler: str = "fr_fcfs",
    channels: int = 2,
    pseudo_channels: int = 2,
    banks: int = 4,
    rows: int = 16,
    columns: int = 8,
) -> MemoryConfig:
    config = MemoryConfig(
        name="test config",
        description="small test memory system",
        channels=channels,
        pseudo_channels_per_channel=pseudo_channels,
        banks_per_pseudo_channel=banks,
        rows_per_bank=rows,
        columns_per_row=columns,
        burst_size_bytes=64,
        bus_width_bytes=8,
        cycle_time_ns=1.0,
        address_mapping=mapping,
        scheduler=scheduler,
        timing=TimingConfig(
            t_rcd=4,
            t_cl=4,
            t_rp=4,
            t_ras=10,
            t_burst=2,
            t_refi=0,
            t_rfc=20,
        ),
    )
    config.validate()
    return config
