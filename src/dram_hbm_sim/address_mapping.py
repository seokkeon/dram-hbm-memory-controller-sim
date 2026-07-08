"""Address mapping from byte addresses to DRAM/HBM organization fields."""

from __future__ import annotations

from dataclasses import dataclass

from dram_hbm_sim.config import MemoryConfig


@dataclass(frozen=True)
class AddressComponents:
    channel: int
    pseudo_channel: int
    bank: int
    row: int
    column: int

    @property
    def bank_key(self) -> tuple[int, int, int]:
        return (self.channel, self.pseudo_channel, self.bank)


class AddressMapper:
    """Map byte addresses into channel/pseudo-channel/bank/row/column fields."""

    def __init__(self, config: MemoryConfig) -> None:
        self.config = config

    def map(self, byte_address: int) -> AddressComponents:
        if byte_address < 0:
            raise ValueError("byte_address must be >= 0")

        line = byte_address // self.config.burst_size_bytes
        if self.config.address_mapping == "row_bank_column":
            return self._map_row_bank_column(line)
        if self.config.address_mapping == "channel_bank_row_column":
            return self._map_channel_bank_row_column(line)
        raise ValueError(f"Unsupported mapping mode: {self.config.address_mapping}")

    def _map_row_bank_column(self, line: int) -> AddressComponents:
        """Column bits are lowest, then bank/pseudo/channel, then row.

        This pattern is row-buffer friendly for sequential traffic because
        adjacent bursts stay in the same row until the column field rolls over.
        """

        column = line % self.config.columns_per_row
        line //= self.config.columns_per_row

        bank = line % self.config.banks_per_pseudo_channel
        line //= self.config.banks_per_pseudo_channel

        pseudo_channel = line % self.config.pseudo_channels_per_channel
        line //= self.config.pseudo_channels_per_channel

        channel = line % self.config.channels
        row = (line // self.config.channels) % self.config.rows_per_bank

        return AddressComponents(
            channel=channel,
            pseudo_channel=pseudo_channel,
            bank=bank,
            row=row,
            column=column,
        )

    def _map_channel_bank_row_column(self, line: int) -> AddressComponents:
        """Interleave adjacent bursts across channels and banks first.

        This exposes more parallelism for streaming access, similar to why HBM
        systems can keep many pseudo-channels busy at once.
        """

        channel = line % self.config.channels
        line //= self.config.channels

        pseudo_channel = line % self.config.pseudo_channels_per_channel
        line //= self.config.pseudo_channels_per_channel

        bank = line % self.config.banks_per_pseudo_channel
        line //= self.config.banks_per_pseudo_channel

        column = line % self.config.columns_per_row
        row = (line // self.config.columns_per_row) % self.config.rows_per_bank

        return AddressComponents(
            channel=channel,
            pseudo_channel=pseudo_channel,
            bank=bank,
            row=row,
            column=column,
        )

    def representative_address(
        self,
        channel: int,
        pseudo_channel: int,
        bank: int,
        row: int,
        column: int = 0,
    ) -> int:
        """Return a byte address that maps to the requested fields."""

        self._validate_components(channel, pseudo_channel, bank, row, column)
        if self.config.address_mapping == "row_bank_column":
            line = (
                (
                    ((row * self.config.channels + channel)
                    * self.config.pseudo_channels_per_channel
                    + pseudo_channel)
                    * self.config.banks_per_pseudo_channel
                    + bank
                )
                * self.config.columns_per_row
                + column
            )
        elif self.config.address_mapping == "channel_bank_row_column":
            line = (
                (
                    ((row * self.config.columns_per_row + column)
                    * self.config.banks_per_pseudo_channel
                    + bank)
                    * self.config.pseudo_channels_per_channel
                    + pseudo_channel
                )
                * self.config.channels
                + channel
            )
        else:
            raise ValueError(f"Unsupported mapping mode: {self.config.address_mapping}")
        return line * self.config.burst_size_bytes

    def _validate_components(
        self,
        channel: int,
        pseudo_channel: int,
        bank: int,
        row: int,
        column: int,
    ) -> None:
        checks = [
            ("channel", channel, self.config.channels),
            ("pseudo_channel", pseudo_channel, self.config.pseudo_channels_per_channel),
            ("bank", bank, self.config.banks_per_pseudo_channel),
            ("row", row, self.config.rows_per_bank),
            ("column", column, self.config.columns_per_row),
        ]
        for name, value, upper_bound in checks:
            if value < 0 or value >= upper_bound:
                raise ValueError(f"{name} must be in [0, {upper_bound})")
