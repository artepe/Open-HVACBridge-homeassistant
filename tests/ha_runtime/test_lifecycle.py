"""Exercise Home Assistant's actual config-entry and entity registry lifecycle.

Only controller I/O is replaced. No physical devices or cloud calls.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.openlvi.profiles import Register


def make_entry(hass: HomeAssistant, writes: bool = False) -> MockConfigEntry:
    entry = MockConfigEntry(domain="openlvi", title="A203 test",
        data={"vendor": "Ouman", "model": "A203", "firmware": "2.0.2",
              "transport": "modbus_tcp", "host": "127.0.0.1",
              "port": 502, "unit_id": 1, "allow_writes": True},
        options={"allow_writes": writes})
    entry.add_to_hass(hass)
    return entry


def make_driver():
    return SimpleNamespace(
        data={"allow_writes": False},
        points=[
            Register("outdoor", "Outdoor test", 201),
            Register("l1_room_target", "Room target test", 818, "s16", 1,
                     "°C", 5, 50, True),
        ],
        async_connect=AsyncMock(),
        async_read=AsyncMock(return_value={"outdoor": -5.2, "l1_room_target": 21}),
        async_close=AsyncMock(),
        async_write=AsyncMock())


async def test_setup_readonly_entities_refresh_unload(hass: HomeAssistant) -> None:
    entry = make_entry(hass)
    driver = make_driver()
    with patch("custom_components.openlvi.make_transport", return_value=driver) as factory:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert factory.call_args.args[1]["allow_writes"] is False
        registry = er.async_get(hass)
        outdoor = registry.async_get_entity_id("sensor", "openlvi", f"{entry.entry_id}_outdoor_sensor")
        target = registry.async_get_entity_id("sensor", "openlvi", f"{entry.entry_id}_l1_room_target_sensor")
        assert outdoor and target
        assert hass.states.get(outdoor).state == "-5.2"
        assert hass.states.get(target).state == "21"
        assert registry.async_get_entity_id("number", "openlvi", f"{entry.entry_id}_l1_room_target_number") is None
        driver.async_read.side_effect = ConnectionError("disconnected")
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(outdoor).state == STATE_UNAVAILABLE
        driver.async_read.side_effect = None
        driver.async_read.return_value = {"outdoor": -4.1, "l1_room_target": 21}
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(outdoor).state == "-4.1"
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.NOT_LOADED
        driver.async_close.assert_awaited_once()
        driver.async_write.assert_not_awaited()


async def test_offline_start_is_retryable_and_closes_driver(hass: HomeAssistant) -> None:
    entry = make_entry(hass)
    driver = make_driver()
    driver.async_connect.side_effect = ConnectionError("offline")
    with patch("custom_components.openlvi.make_transport", return_value=driver):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.SETUP_RETRY
        driver.async_close.assert_awaited_once()
        driver.async_write.assert_not_awaited()
        await hass.config_entries.async_unload(entry.entry_id)


async def test_enabled_controls_use_effective_options(hass: HomeAssistant) -> None:
    entry = make_entry(hass, writes=True)
    driver = make_driver()
    driver.data["allow_writes"] = True
    with patch("custom_components.openlvi.make_transport", return_value=driver) as factory:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert factory.call_args.args[1]["allow_writes"] is True
        registry = er.async_get(hass)
        number = registry.async_get_entity_id("number", "openlvi", f"{entry.entry_id}_l1_room_target_number")
        assert number
        assert registry.async_get_entity_id("sensor", "openlvi", f"{entry.entry_id}_l1_room_target_sensor") is None
        driver.async_write.assert_not_awaited()
        assert await hass.config_entries.async_unload(entry.entry_id)
        driver.async_close.assert_awaited_once()
