"""Native Ouman relay, contact and sensor fault entities."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(
        NativeBinarySensor(coordinator, key, name, problem)
        for key, (name, problem) in coordinator.driver.binary_points.items()
    )


class NativeBinarySensor(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key, name, problem):
        super().__init__(coordinator)
        self.key = key
        self._attr_name = name
        self._attr_unique_id = f"{coordinator.config_entry.unique_id}_{key}"
        if problem:
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def device_info(self):
        entry = self.coordinator.config_entry
        return {"identifiers": {(DOMAIN, entry.entry_id)},
                "name": f"{entry.data['vendor']} {entry.data['model']}",
                "manufacturer": entry.data["vendor"], "model": entry.data["model"]}

    @property
    def is_on(self):
        return (self.coordinator.data or {}).get(self.key)

    @property
    def available(self):
        return super().available and self.is_on is not None
