"""Request scheduling policies for the simplified memory controller."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from dram_hbm_sim.request import MemoryRequest


@dataclass
class BankStateView:
    open_row: int | None
    next_available_cycle: int


class Scheduler(Protocol):
    name: str

    def choose(
        self,
        ready: list[MemoryRequest],
        bank_states: dict[tuple[int, int, int], BankStateView],
        current_cycle: int,
    ) -> MemoryRequest | None:
        ...


class FIFOScheduler:
    name = "fifo"

    def choose(
        self,
        ready: list[MemoryRequest],
        bank_states: dict[tuple[int, int, int], BankStateView],
        current_cycle: int,
    ) -> MemoryRequest | None:
        if not ready:
            return None
        request = min(ready, key=lambda req: (req.arrival_cycle, req.request_id))
        state = bank_states[request.mapped.bank_key]  # type: ignore[union-attr]
        if state.next_available_cycle > current_cycle:
            return None
        return request


class FRFCFSScheduler:
    """Simplified first-ready, first-come-first-served scheduler.

    Real FR-FCFS controllers also consider command bus timing, read/write turn
    around, ranks, and starvation prevention. Here we keep the educational core:
    among requests that can issue now, serve row-buffer hits before misses.
    """

    name = "fr_fcfs"

    def choose(
        self,
        ready: list[MemoryRequest],
        bank_states: dict[tuple[int, int, int], BankStateView],
        current_cycle: int,
    ) -> MemoryRequest | None:
        candidates: list[tuple[int, int, int, MemoryRequest]] = []
        for request in ready:
            state = bank_states[request.mapped.bank_key]  # type: ignore[union-attr]
            if state.next_available_cycle > current_cycle:
                continue
            is_hit = state.open_row == request.mapped.row  # type: ignore[union-attr]
            hit_priority = 0 if is_hit else 1
            candidates.append(
                (hit_priority, request.arrival_cycle, request.request_id, request)
            )
        if not candidates:
            return None
        return min(candidates, key=lambda item: item[:3])[3]


def make_scheduler(policy: str) -> Scheduler:
    normalized = policy.lower().replace("-", "_")
    if normalized == "fifo":
        return FIFOScheduler()
    if normalized in {"fr_fcfs", "frfcfs"}:
        return FRFCFSScheduler()
    raise ValueError("scheduler must be 'fifo' or 'fr_fcfs'")
