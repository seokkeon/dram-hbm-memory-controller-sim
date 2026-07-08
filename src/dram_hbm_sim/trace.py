"""Synthetic memory trace generators."""

from __future__ import annotations

import random
from collections.abc import Iterable

from dram_hbm_sim.address_mapping import AddressMapper
from dram_hbm_sim.config import MemoryConfig
from dram_hbm_sim.request import MemoryRequest, Operation


SUPPORTED_PATTERNS = {
    "sequential",
    "random",
    "strided",
    "mixed",
    "row_friendly",
    "row_hostile",
}


def generate_trace(
    pattern: str,
    count: int,
    config: MemoryConfig | None = None,
    seed: int = 1,
    size_bytes: int | None = None,
    arrival_gap: int = 1,
) -> list[MemoryRequest]:
    normalized = pattern.lower().replace("-", "_")
    if normalized == "sequential":
        return generate_sequential(count, config, size_bytes, arrival_gap)
    if normalized == "random":
        return generate_random(count, config, seed, size_bytes, arrival_gap)
    if normalized == "strided":
        return generate_strided(count, config, stride_bursts=16, size_bytes=size_bytes)
    if normalized == "mixed":
        return generate_mixed_read_write(count, config, seed, size_bytes, arrival_gap)
    if normalized in {"row_friendly", "row_buffer_friendly"}:
        return generate_row_buffer_friendly(count, config, size_bytes, arrival_gap)
    if normalized in {"row_hostile", "row_buffer_hostile"}:
        return generate_row_buffer_hostile(count, config, size_bytes, arrival_gap)
    raise ValueError(f"pattern must be one of {sorted(SUPPORTED_PATTERNS)}")


def generate_sequential(
    count: int,
    config: MemoryConfig | None = None,
    size_bytes: int | None = None,
    arrival_gap: int = 1,
    operation: Operation = "READ",
) -> list[MemoryRequest]:
    burst = _burst_size(config, size_bytes)
    return [
        MemoryRequest(
            address=index * burst,
            operation=operation,
            arrival_cycle=index * arrival_gap,
            size_bytes=burst,
            request_id=index,
        )
        for index in range(count)
    ]


def generate_random(
    count: int,
    config: MemoryConfig | None = None,
    seed: int = 1,
    size_bytes: int | None = None,
    arrival_gap: int = 1,
    operation: Operation = "READ",
) -> list[MemoryRequest]:
    rng = random.Random(seed)
    burst = _burst_size(config, size_bytes)
    max_address = _max_trace_address(config, count, burst)
    max_line = max(1, max_address // burst)
    return [
        MemoryRequest(
            address=rng.randrange(max_line) * burst,
            operation=operation,
            arrival_cycle=index * arrival_gap,
            size_bytes=burst,
            request_id=index,
        )
        for index in range(count)
    ]


def generate_strided(
    count: int,
    config: MemoryConfig | None = None,
    stride_bursts: int = 16,
    size_bytes: int | None = None,
    arrival_gap: int = 1,
    operation: Operation = "READ",
) -> list[MemoryRequest]:
    burst = _burst_size(config, size_bytes)
    max_address = _max_trace_address(config, count, burst)
    stride = stride_bursts * burst
    return [
        MemoryRequest(
            address=(index * stride) % max_address,
            operation=operation,
            arrival_cycle=index * arrival_gap,
            size_bytes=burst,
            request_id=index,
        )
        for index in range(count)
    ]


def generate_mixed_read_write(
    count: int,
    config: MemoryConfig | None = None,
    seed: int = 1,
    size_bytes: int | None = None,
    arrival_gap: int = 1,
    write_ratio: float = 0.3,
) -> list[MemoryRequest]:
    rng = random.Random(seed)
    burst = _burst_size(config, size_bytes)
    max_address = _max_trace_address(config, count, burst)
    max_line = max(1, max_address // burst)
    requests: list[MemoryRequest] = []
    for index in range(count):
        operation: Operation = "WRITE" if rng.random() < write_ratio else "READ"
        requests.append(
            MemoryRequest(
                address=rng.randrange(max_line) * burst,
                operation=operation,
                arrival_cycle=index * arrival_gap,
                size_bytes=burst,
                request_id=index,
            )
        )
    return requests


def generate_row_buffer_friendly(
    count: int,
    config: MemoryConfig | None,
    size_bytes: int | None = None,
    arrival_gap: int = 1,
) -> list[MemoryRequest]:
    burst = _burst_size(config, size_bytes)
    addresses = _addresses_in_same_open_row(config)
    return _requests_from_addresses(addresses, count, burst, arrival_gap)


def generate_row_buffer_hostile(
    count: int,
    config: MemoryConfig | None,
    size_bytes: int | None = None,
    arrival_gap: int = 1,
) -> list[MemoryRequest]:
    burst = _burst_size(config, size_bytes)
    addresses = _addresses_same_bank_different_rows(config)
    return _requests_from_addresses(addresses, count, burst, arrival_gap)


def _requests_from_addresses(
    addresses: Iterable[int],
    count: int,
    size_bytes: int,
    arrival_gap: int,
) -> list[MemoryRequest]:
    address_list = list(addresses)
    if not address_list:
        raise ValueError("address list must not be empty")
    return [
        MemoryRequest(
            address=address_list[index % len(address_list)],
            operation="READ",
            arrival_cycle=index * arrival_gap,
            size_bytes=size_bytes,
            request_id=index,
        )
        for index in range(count)
    ]


def _addresses_in_same_open_row(config: MemoryConfig | None) -> list[int]:
    if config is None:
        return [index * 64 for index in range(32)]
    mapper = AddressMapper(config)
    return [
        mapper.representative_address(0, 0, 0, 0, column)
        for column in range(min(config.columns_per_row, 64))
    ]


def _addresses_same_bank_different_rows(config: MemoryConfig | None) -> list[int]:
    if config is None:
        row_stride = 1024 * 64
        return [row * row_stride for row in range(32)]
    mapper = AddressMapper(config)
    rows = min(config.rows_per_bank, 64)
    return [mapper.representative_address(0, 0, 0, row, 0) for row in range(rows)]


def _burst_size(config: MemoryConfig | None, size_bytes: int | None) -> int:
    if size_bytes is not None:
        return size_bytes
    if config is not None:
        return config.burst_size_bytes
    return 64


def _max_trace_address(config: MemoryConfig | None, count: int, burst: int) -> int:
    if config is not None:
        return max(burst, config.capacity_bytes)
    return max(burst, count * burst * 16)
