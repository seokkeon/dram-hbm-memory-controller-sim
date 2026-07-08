from __future__ import annotations

from dram_hbm_sim.address_mapping import AddressMapper

from conftest import make_config


def test_row_bank_column_mapping_walks_columns_then_banks_then_channels() -> None:
    config = make_config(mapping="row_bank_column", channels=2, pseudo_channels=2, banks=4)
    mapper = AddressMapper(config)

    assert mapper.map(0).column == 0
    assert mapper.map(config.burst_size_bytes).column == 1

    first_address_in_next_bank = config.columns_per_row * config.burst_size_bytes
    assert mapper.map(first_address_in_next_bank).bank == 1

    first_address_in_next_channel = (
        config.columns_per_row
        * config.banks_per_pseudo_channel
        * config.pseudo_channels_per_channel
        * config.burst_size_bytes
    )
    assert mapper.map(first_address_in_next_channel).channel == 1


def test_channel_bank_row_column_interleaves_sequential_bursts() -> None:
    config = make_config(mapping="channel_bank_row_column", channels=2, pseudo_channels=2, banks=4)
    mapper = AddressMapper(config)

    first_eight = [
        mapper.map(index * config.burst_size_bytes)
        for index in range(8)
    ]
    assert {item.channel for item in first_eight} == {0, 1}
    assert {item.pseudo_channel for item in first_eight} == {0, 1}
    assert {item.bank for item in first_eight} == {0, 1}


def test_representative_address_round_trips_for_both_mappings() -> None:
    for mapping in ["row_bank_column", "channel_bank_row_column"]:
        config = make_config(mapping=mapping)
        mapper = AddressMapper(config)
        address = mapper.representative_address(
            channel=1,
            pseudo_channel=1,
            bank=2,
            row=3,
            column=4,
        )
        mapped = mapper.map(address)
        assert mapped.channel == 1
        assert mapped.pseudo_channel == 1
        assert mapped.bank == 2
        assert mapped.row == 3
        assert mapped.column == 4
