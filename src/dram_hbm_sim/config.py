"""Configuration objects for simplified DRAM/HBM systems."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


SUPPORTED_ADDRESS_MAPPINGS = {"row_bank_column", "channel_bank_row_column"}
SUPPORTED_SCHEDULERS = {"fifo", "fr_fcfs"}


@dataclass(frozen=True)
class TimingConfig:
    """Basic timing knobs expressed in simulated controller cycles.

    The simulator intentionally uses a compact timing model. These values are
    not JEDEC timing tables; they are educational approximations that make row
    hits, row misses, refresh, and bank conflicts visible in the metrics.
    """

    t_rcd: int
    t_cl: int
    t_rp: int
    t_ras: int
    t_burst: int
    t_refi: int
    t_rfc: int

    def validate(self) -> None:
        for field_name, value in self.__dict__.items():
            if not isinstance(value, int):
                raise TypeError(f"{field_name} must be an integer cycle count")
            if field_name == "t_refi":
                if value < 0:
                    raise ValueError("t_refi must be >= 0")
            elif value <= 0:
                raise ValueError(f"{field_name} must be > 0")


@dataclass(frozen=True)
class MemoryConfig:
    """Memory organization and bus model used by the simulator."""

    name: str
    description: str
    channels: int
    pseudo_channels_per_channel: int
    banks_per_pseudo_channel: int
    rows_per_bank: int
    columns_per_row: int
    burst_size_bytes: int
    bus_width_bytes: int
    cycle_time_ns: float
    address_mapping: str
    scheduler: str
    timing: TimingConfig

    @property
    def total_pseudo_channels(self) -> int:
        return self.channels * self.pseudo_channels_per_channel

    @property
    def total_banks(self) -> int:
        return self.total_pseudo_channels * self.banks_per_pseudo_channel

    @property
    def row_size_bytes(self) -> int:
        return self.columns_per_row * self.burst_size_bytes

    @property
    def capacity_bytes(self) -> int:
        return (
            self.channels
            * self.pseudo_channels_per_channel
            * self.banks_per_pseudo_channel
            * self.rows_per_bank
            * self.columns_per_row
            * self.burst_size_bytes
        )

    @property
    def peak_bandwidth_gb_s(self) -> float:
        # Decimal GB/s: bytes per ns has the same numeric value as GB/s.
        return (
            self.bus_width_bytes
            * self.channels
            * self.pseudo_channels_per_channel
            / self.cycle_time_ns
        )

    def validate(self) -> None:
        int_fields = [
            "channels",
            "pseudo_channels_per_channel",
            "banks_per_pseudo_channel",
            "rows_per_bank",
            "columns_per_row",
            "burst_size_bytes",
            "bus_width_bytes",
        ]
        for field_name in int_fields:
            value = getattr(self, field_name)
            if not isinstance(value, int) or value <= 0:
                raise ValueError(f"{field_name} must be a positive integer")

        if self.cycle_time_ns <= 0:
            raise ValueError("cycle_time_ns must be > 0")
        if self.address_mapping not in SUPPORTED_ADDRESS_MAPPINGS:
            raise ValueError(
                f"address_mapping must be one of {sorted(SUPPORTED_ADDRESS_MAPPINGS)}"
            )
        if self.scheduler not in SUPPORTED_SCHEDULERS:
            raise ValueError(f"scheduler must be one of {sorted(SUPPORTED_SCHEDULERS)}")
        self.timing.validate()


def load_config(path: str | Path) -> MemoryConfig:
    """Load a memory configuration from a YAML file.

    PyYAML is the declared dependency. A tiny fallback parser is included so
    the project still works in very constrained Python environments for the
    simple flat YAML files shipped with this repository.
    """

    config_path = Path(path)
    raw = config_path.read_text(encoding="utf-8")
    data = _load_yaml_text(raw)
    return config_from_dict(data)


def config_from_dict(data: dict[str, Any]) -> MemoryConfig:
    timing = TimingConfig(
        t_rcd=int(data["t_rcd"]),
        t_cl=int(data["t_cl"]),
        t_rp=int(data["t_rp"]),
        t_ras=int(data["t_ras"]),
        t_burst=int(data["t_burst"]),
        t_refi=int(data["t_refi"]),
        t_rfc=int(data["t_rfc"]),
    )
    config = MemoryConfig(
        name=str(data["name"]),
        description=str(data.get("description", "")),
        channels=int(data["channels"]),
        pseudo_channels_per_channel=int(data["pseudo_channels_per_channel"]),
        banks_per_pseudo_channel=int(data["banks_per_pseudo_channel"]),
        rows_per_bank=int(data["rows_per_bank"]),
        columns_per_row=int(data["columns_per_row"]),
        burst_size_bytes=int(data["burst_size_bytes"]),
        bus_width_bytes=int(data["bus_width_bytes"]),
        cycle_time_ns=float(data["cycle_time_ns"]),
        address_mapping=str(data["address_mapping"]),
        scheduler=str(data.get("scheduler", "fr_fcfs")),
        timing=timing,
    )
    config.validate()
    return config


def _load_yaml_text(raw: str) -> dict[str, Any]:
    try:
        import yaml  # type: ignore[import-untyped]

        loaded = yaml.safe_load(raw)
        if not isinstance(loaded, dict):
            raise ValueError("YAML config must contain a mapping at the top level")
        return loaded
    except ModuleNotFoundError:
        return _load_flat_yaml_without_dependency(raw)


def _load_flat_yaml_without_dependency(raw: str) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for line_number, raw_line in enumerate(raw.splitlines(), start=1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if ":" not in line:
            raise ValueError(f"Invalid YAML line {line_number}: {raw_line}")
        key, value = line.split(":", 1)
        data[key.strip()] = _parse_scalar(value.strip())
    return data


def _parse_scalar(value: str) -> Any:
    if not value:
        return ""
    if value[0] in {"'", '"'} and value[-1:] == value[0]:
        return value[1:-1]
    lowered = value.lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value
