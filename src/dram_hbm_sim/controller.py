"""Simplified DRAM/HBM memory controller."""

from __future__ import annotations

import math
from dataclasses import dataclass

from dram_hbm_sim.address_mapping import AddressMapper
from dram_hbm_sim.config import MemoryConfig
from dram_hbm_sim.request import MemoryRequest
from dram_hbm_sim.scheduler import BankStateView, Scheduler, make_scheduler


@dataclass
class BankState:
    open_row: int | None = None
    active_since: int = 0
    next_available_cycle: int = 0

    def as_view(self) -> BankStateView:
        return BankStateView(
            open_row=self.open_row,
            next_available_cycle=self.next_available_cycle,
        )


@dataclass
class ControllerStats:
    row_hits: int = 0
    row_misses: int = 0
    bank_conflicts: int = 0
    refresh_events: int = 0
    refresh_cycles: int = 0


@dataclass
class ControllerResult:
    completed_requests: list[MemoryRequest]
    total_cycles: int
    stats: ControllerStats


class MemoryController:
    """A small event-driven memory controller.

    The controller models one issue slot per cycle. Once a request is issued,
    its target bank remains busy until the simplified activate/precharge/CAS/
    burst sequence completes. Other banks may accept requests in later cycles.
    """

    def __init__(
        self,
        config: MemoryConfig,
        scheduler: str | Scheduler | None = None,
    ) -> None:
        self.config = config
        self.mapper = AddressMapper(config)
        if scheduler is None:
            self.scheduler = make_scheduler(config.scheduler)
        elif isinstance(scheduler, str):
            self.scheduler = make_scheduler(scheduler)
        else:
            self.scheduler = scheduler
        self.bank_states = self._create_bank_states()
        self.data_bus_available = self._create_data_bus_states()

    def run(self, requests: list[MemoryRequest]) -> ControllerResult:
        self.bank_states = self._create_bank_states()
        self.data_bus_available = self._create_data_bus_states()
        stats = ControllerStats()

        incoming = [self._prepare_request(req, index) for index, req in enumerate(requests)]
        incoming.sort(key=lambda req: (req.arrival_cycle, req.request_id))

        ready: list[MemoryRequest] = []
        completed: list[MemoryRequest] = []
        current_cycle = incoming[0].arrival_cycle if incoming else 0
        next_refresh_cycle = self.config.timing.t_refi if self.config.timing.t_refi else None

        while incoming or ready:
            while incoming and incoming[0].arrival_cycle <= current_cycle:
                ready.append(incoming.pop(0))

            if next_refresh_cycle is not None and current_cycle >= next_refresh_cycle:
                current_cycle = self._perform_refresh(current_cycle, stats)
                next_refresh_cycle += self.config.timing.t_refi
                continue

            issued = self.scheduler.choose(
                ready,
                {key: state.as_view() for key, state in self.bank_states.items()},
                current_cycle,
            )

            if issued is not None:
                self._issue_request(issued, current_cycle, stats)
                ready.remove(issued)
                completed.append(issued)
                current_cycle += 1
                continue

            current_cycle = self._next_interesting_cycle(
                current_cycle=current_cycle,
                ready=ready,
                incoming=incoming,
                next_refresh_cycle=next_refresh_cycle,
            )

        total_cycles = max(
            [current_cycle, *(req.completion_cycle or 0 for req in completed)],
            default=0,
        )
        completed.sort(key=lambda req: req.request_id)
        return ControllerResult(
            completed_requests=completed,
            total_cycles=total_cycles,
            stats=stats,
        )

    def _create_bank_states(self) -> dict[tuple[int, int, int], BankState]:
        states: dict[tuple[int, int, int], BankState] = {}
        for channel in range(self.config.channels):
            for pseudo_channel in range(self.config.pseudo_channels_per_channel):
                for bank in range(self.config.banks_per_pseudo_channel):
                    states[(channel, pseudo_channel, bank)] = BankState()
        return states

    def _create_data_bus_states(self) -> dict[tuple[int, int], int]:
        states: dict[tuple[int, int], int] = {}
        for channel in range(self.config.channels):
            for pseudo_channel in range(self.config.pseudo_channels_per_channel):
                states[(channel, pseudo_channel)] = 0
        return states

    def _prepare_request(self, request: MemoryRequest, fallback_id: int) -> MemoryRequest:
        if request.request_id == 0 and fallback_id != 0:
            request.request_id = fallback_id
        request.mapped = self.mapper.map(request.address)
        request.start_service_cycle = None
        request.completion_cycle = None
        request.row_buffer_hit = None
        return request

    def _issue_request(
        self,
        request: MemoryRequest,
        current_cycle: int,
        stats: ControllerStats,
    ) -> None:
        assert request.mapped is not None
        state = self.bank_states[request.mapped.bank_key]
        timing = self.config.timing

        if state.next_available_cycle > request.arrival_cycle:
            stats.bank_conflicts += 1

        start_cycle = max(current_cycle, state.next_available_cycle)
        request.start_service_cycle = start_cycle

        if state.open_row == request.mapped.row:
            request.row_buffer_hit = True
            stats.row_hits += 1
            data_ready_cycle = start_cycle + timing.t_cl
        else:
            request.row_buffer_hit = False
            stats.row_misses += 1
            if state.open_row is None:
                activation_cycle = start_cycle
                data_ready_cycle = activation_cycle + timing.t_rcd + timing.t_cl
            else:
                earliest_precharge = state.active_since + timing.t_ras
                precharge_cycle = max(start_cycle, earliest_precharge)
                activation_cycle = precharge_cycle + timing.t_rp
                data_ready_cycle = activation_cycle + timing.t_rcd + timing.t_cl

            state.open_row = request.mapped.row
            state.active_since = activation_cycle

        transfer_cycles = self._transfer_cycles(request)
        bus_key = (request.mapped.channel, request.mapped.pseudo_channel)
        burst_start_cycle = max(data_ready_cycle, self.data_bus_available[bus_key])
        completion_cycle = burst_start_cycle + transfer_cycles
        self.data_bus_available[bus_key] = completion_cycle

        state.next_available_cycle = completion_cycle
        request.completion_cycle = completion_cycle

    def _transfer_cycles(self, request: MemoryRequest) -> int:
        size_based_cycles = math.ceil(request.size_bytes / self.config.bus_width_bytes)
        return max(self.config.timing.t_burst, size_based_cycles)

    def _perform_refresh(
        self,
        current_cycle: int,
        stats: ControllerStats,
    ) -> int:
        refresh_start = max(
            [current_cycle, *(state.next_available_cycle for state in self.bank_states.values())]
        )
        refresh_end = refresh_start + self.config.timing.t_rfc
        for state in self.bank_states.values():
            state.open_row = None
            state.next_available_cycle = max(state.next_available_cycle, refresh_end)
            state.active_since = refresh_end
        stats.refresh_events += 1
        stats.refresh_cycles += self.config.timing.t_rfc
        return refresh_end

    def _next_interesting_cycle(
        self,
        current_cycle: int,
        ready: list[MemoryRequest],
        incoming: list[MemoryRequest],
        next_refresh_cycle: int | None,
    ) -> int:
        candidates: list[int] = []
        if incoming:
            candidates.append(incoming[0].arrival_cycle)
        if next_refresh_cycle is not None:
            candidates.append(next_refresh_cycle)
        if ready:
            for request in ready:
                assert request.mapped is not None
                bank_cycle = self.bank_states[request.mapped.bank_key].next_available_cycle
                if bank_cycle > current_cycle:
                    candidates.append(bank_cycle)

        future = [cycle for cycle in candidates if cycle > current_cycle]
        if not future:
            return current_cycle + 1
        return min(future)
