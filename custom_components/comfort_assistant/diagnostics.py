"""Support for Comfort diagnostics."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

TO_REDACT: list[str] = []


def _area_evaluation_diagnostics(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    """Return the engine evaluation per area, without sensitive data.

    Read from the shared coordinator in ``hass.data``: score, level,
    confidence, issues, suggested action and the safety summary. Raw
    pillar details are included as machine-readable diagnostics.
    """
    coordinator = hass.data.get(DOMAIN, {}).get(entry_id, {}).get("coordinator")
    if coordinator is None or not coordinator.data:
        return {}

    evaluations: dict[str, Any] = {}
    for area_id, area_data in coordinator.data.items():
        evaluation = getattr(area_data, "evaluation", None)
        if evaluation is None:
            continue
        evaluations[area_id] = {
            "area_name": area_data.area_name,
            "score": evaluation.score,
            "score_raw": evaluation.score_raw,
            "level": evaluation.level.value,
            "confidence": evaluation.confidence,
            "issues": evaluation.issues,
            "suggested_action": evaluation.suggested_action,
            "temperature_status": evaluation.temperature_status,
            "humidity_status": evaluation.humidity_status,
            "co2_status": evaluation.co2_status,
            "safety": {
                "mold_risk": evaluation.safety.mold_risk.value,
                "mold_exposure": evaluation.safety.mold_exposure,
                "condensation_margin": evaluation.safety.condensation_margin,
                "applied_cap": evaluation.safety.applied_cap,
            },
            "pillars": {
                "thermal": {
                    "score": evaluation.thermal.score,
                    "available": evaluation.thermal.available,
                    "status": evaluation.thermal.status,
                },
                "humidity": {
                    "score": evaluation.humidity.score,
                    "available": evaluation.humidity.available,
                    "status": evaluation.humidity.status,
                    "details": evaluation.humidity.details,
                },
                "air_quality": {
                    "score": evaluation.air_quality.score,
                    "available": evaluation.air_quality.available,
                    "status": evaluation.air_quality.status,
                },
            },
        }
    return evaluations


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    entity_registry = er.async_get(hass)
    entries = er.async_entries_for_config_entry(entity_registry, entry.entry_id)

    entity_states = {}
    for entity_entry in entries:
        state = hass.states.get(entity_entry.entity_id)
        if state:
            entity_states[entity_entry.entity_id] = state.as_dict()

    return {
        "config_entry": {
            "entry_id": entry.entry_id,
            "version": entry.version,
            "domain": entry.domain,
            "title": entry.title,
            "source": entry.source,
            "data": async_redact_data(entry.data, TO_REDACT),
            "options": async_redact_data(entry.options, TO_REDACT),
        },
        "entity_states": entity_states,
        "evaluation": _area_evaluation_diagnostics(hass, entry.entry_id),
    }
