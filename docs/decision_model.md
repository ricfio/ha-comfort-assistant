# Decision Model & Priority Hierarchy

This document defines the unified decision-making engine and priority hierarchy for individual rooms within the `comfort` Home Assistant custom integration.

## 1. Core Principle

A room cannot execute conflicting actions simultaneously (e.g., advising to open windows while heating at maximum capacity due to cold ingress, or managing acute mold risks). To resolve this, `suggested_action` evaluates environmental factors against a strict **priority hierarchy** (from Level 1 to Level 5). 

The evaluation pipeline stops at the highest-priority triggered condition, ensuring that the resulting state is unique, deterministic, and unambiguous.

---

## 2. Priority Hierarchy Matrix

| Priority Level | Condition Category | Trigger Conditions | Suggested Action (`suggested_action`) | Description & Rationale |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Critical Mold Risk** | `mold_risk == "high"` (or severe indoor absolute humidity buildup) | `dehumidify_or_heat` | Immediate health and structural risk. Requires active intervention (dehumidifier, localized heating, or forced mechanical ventilation). |
| **2** | **Critical Temperature** | `temperature_status == "too_cold"` or `temperature_status == "too_hot"` with significant deviation | `heating` / `cooling` | Severe thermal discomfort or climate control requirement. |
| **3** | **Ventilation Advice** | `ventilation_advice == "open_windows"` (validated via psychrometric absolute humidity delta against external weather) | `ventilate` | Air exchange recommended to purge humidity, CO₂, or odors without worsening indoor moisture levels. |
| **4** | **Optimal Comfort** | `temperature_status == "comfortable"` AND `humidity_status == "comfortable"` AND `mold_risk == "none"` | `none` | Environment is within ideal comfort boundaries. No action required. |
| **5** | **Minor / Standby** | Minor deviations (e.g., slightly dry air or marginal humidity) that do not threaten structure or acute comfort | `monitor` / `none` | Stable or transitional state requiring passive monitoring. |

---

## 3. Transition Rules & Hysteresis

To prevent sensor state flickering (rapid toggling of `suggested_action` due to minor fluctuations around thresholds):
- **Debouncing / Time Window:** State changes in `suggested_action` should ideally persist for a minimum stabilization window (e.g., 5–10 minutes) unless a higher-priority safety condition (Level 1 or 2) triggers.
- **Priority Preemption:** A higher-priority rule immediately overrides any lower-priority active state (e.g., if a room is currently in `optimal` comfort but outdoor conditions shift making ventilation necessary or mold risk rises, Priority 1/3 instantly preempts Priority 4).
