"""Memory request data model."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from dram_hbm_sim.address_mapping import AddressComponents


Operation = Literal["READ", "WRITE"]


@dataclass
class MemoryRequest:
    address: int
    operation: Operation = "READ"
    arrival_cycle: int = 0
    size_bytes: int = 64
    request_id: int = 0
    mapped: "AddressComponents | None" = None
    start_service_cycle: int | None = None
    completion_cycle: int | None = None
    row_buffer_hit: bool | None = None

    def __post_init__(self) -> None:
        self.operation = self.operation.upper()  # type: ignore[assignment]
        if self.operation not in {"READ", "WRITE"}:
            raise ValueError("operation must be READ or WRITE")
        if self.address < 0:
            raise ValueError("address must be >= 0")
        if self.arrival_cycle < 0:
            raise ValueError("arrival_cycle must be >= 0")
        if self.size_bytes <= 0:
            raise ValueError("size_bytes must be > 0")

    @property
    def latency_cycles(self) -> int | None:
        if self.completion_cycle is None:
            return None
        return self.completion_cycle - self.arrival_cycle

    @property
    def completed(self) -> bool:
        return self.completion_cycle is not None
