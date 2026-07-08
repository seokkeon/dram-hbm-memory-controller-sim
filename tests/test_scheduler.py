from __future__ import annotations

from dram_hbm_sim.address_mapping import AddressMapper
from dram_hbm_sim.request import MemoryRequest
from dram_hbm_sim.simulator import Simulator

from conftest import make_config


def test_fifo_preserves_request_issue_order() -> None:
    config = make_config(
        scheduler="fifo",
        channels=1,
        pseudo_channels=1,
        banks=2,
        columns=8,
    )
    mapper = AddressMapper(config)
    requests = [
        MemoryRequest(mapper.representative_address(0, 0, 0, 0, 0), request_id=0),
        MemoryRequest(mapper.representative_address(0, 0, 1, 0, 0), request_id=1),
    ]

    result = Simulator(config, scheduler="fifo").run(requests)

    assert result.completed_requests[0].start_service_cycle == 0
    assert result.completed_requests[1].start_service_cycle == 1


def test_fr_fcfs_prioritizes_ready_row_hits_over_older_misses() -> None:
    config = make_config(
        scheduler="fr_fcfs",
        channels=1,
        pseudo_channels=1,
        banks=1,
        columns=8,
    )
    mapper = AddressMapper(config)
    open_row = mapper.representative_address(0, 0, 0, 0, 0)
    older_miss = mapper.representative_address(0, 0, 0, 1, 0)
    younger_hit = mapper.representative_address(0, 0, 0, 0, 1)
    requests = [
        MemoryRequest(open_row, arrival_cycle=0, request_id=0),
        MemoryRequest(older_miss, arrival_cycle=1, request_id=1),
        MemoryRequest(younger_hit, arrival_cycle=1, request_id=2),
    ]

    result = Simulator(config, scheduler="fr_fcfs").run(requests)
    by_id = {request.request_id: request for request in result.completed_requests}

    assert by_id[2].start_service_cycle is not None
    assert by_id[1].start_service_cycle is not None
    assert by_id[2].start_service_cycle < by_id[1].start_service_cycle
    assert by_id[2].row_buffer_hit is True
