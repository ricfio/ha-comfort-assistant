from __future__ import annotations

from types import SimpleNamespace

import pytest
from homeassistant.core import HomeAssistant

from custom_components.comfort_assistant import async_remove_config_entry_device
from custom_components.comfort_assistant.const import DOMAIN


@pytest.mark.parametrize(
    ("model", "identifiers", "area_slugs", "expected"),
    [
        (
            "Area Comfort Engine",
            {(DOMAIN, "entry_disimpegno")},
            set(),
            True,
        ),
        (
            "Area Comfort Engine",
            {(DOMAIN, "entry_disimpegno")},
            {"disimpegno"},
            False,
        ),
        (
            "Comfort Engine",
            {(DOMAIN, "entry")},
            set(),
            False,
        ),
        (
            "Area Comfort Engine",
            {(DOMAIN, "another_entry_disimpegno")},
            set(),
            False,
        ),
    ],
)
async def test_remove_config_entry_device(
    hass: HomeAssistant, model: str, identifiers: set, area_slugs: set, expected: bool
) -> None:
    """Only stale area devices from this entry can be removed."""
    entry = SimpleNamespace(entry_id="entry")
    hass.data[DOMAIN] = {
        "entry": {
            "coordinator": SimpleNamespace(
                data={slug: SimpleNamespace(area_slug=slug) for slug in area_slugs}
            )
        }
    }
    device = SimpleNamespace(model=model, identifiers=identifiers)

    assert await async_remove_config_entry_device(hass, entry, device) is expected
