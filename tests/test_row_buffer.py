from __future__ import annotations

from dram_hbm_sim.address_mapping import AddressMapper
from dram_hbm_sim.request import MemoryRequest
from dram_hbm_sim.simulator import Simulator

from conftest import make_config


def test_row_buffer_hit_detection() -> None:
    config = make_config(channels=1, pseudo_channels=1, banks=1, columns=8)
    mapper = AddressMapper(config)
    requests = [
        MemoryRequest(mapper.representative_address(0, 0, 0, 0, 0), request_id=0),
        MemoryRequest(mapper.representative_address(0, 0, 0, 0, 1), arrival_cycle=1, request_id=1),
    ]

    result = Simulator(config).run(requests)

    assert result.stats.row_misses == 1
    assert result.stats.row_hits == 1
    assert result.completed_requests[1].row_buffer_hit is True


def test_row_buffer_miss_detection_for_different_rows() -> None:
    config = make_config(channels=1, pseudo_channels=1, banks=1, columns=8)
    mapper = AddressMapper(config)
    requests = [
        MemoryRequest(mapper.representative_address(0, 0, 0, 0, 0), request_id=0),
        MemoryRequest(mapper.representative_address(0, 0, 0, 1, 0), arrival_cycle=1, request_id=1),
    ]

    result = Simulator(config).run(requests)

    assert result.stats.row_hits == 0
    assert result.stats.row_misses == 2
    assert result.completed_requests[1].row_buffer_hit is False
