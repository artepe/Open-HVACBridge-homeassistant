"""Native alarm state for the exact experimental Thermia profile."""
from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN

async def async_setup_entry(hass, entry, async_add_entities):
    if entry.data.get("transport") == "thermia_genesis_tcp":
        async_add_entities([ThermiaAlarm(entry.runtime_data)])

class ThermiaAlarm(CoordinatorEntity, BinarySensorEntity):
    _attr_name = "Controller alarm active"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator):
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_controller_alarm_active"

    @property
    def available(self):
        return super().available and "controller_alarm_active" in (self.coordinator.data or {})

    @property
    def is_on(self):
        return (self.coordinator.data or {}).get("controller_alarm_active")

    @property
    def device_info(self):
        entry = self.coordinator.config_entry
        return {"identifiers": {(DOMAIN, entry.entry_id)},
                "name": f"{entry.data['vendor']} {entry.data['model']}"}
