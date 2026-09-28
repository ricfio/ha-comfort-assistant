# Decision Model & Priority Hierarchy

This document defines the unified decision-making engine and priority hierarchy for individual rooms within the `comfort` Home Assistant custom integration, following the engine redesign specifications.

## 1. Core Principle & Architecture

The comfort engine evaluates room conditions into a pure, deterministic `AreaEvaluation`, featuring a central 0-100 `score`, `level`, safety evaluation, and a prioritized `suggested_action`.

To avoid conflicting recommendations, `suggested_action` evaluates environmental factors against a strict **priority hierarchy (0 to 5)**. The evaluation pipeline stops at the highest-priority triggered condition, ensuring a unique, deterministic, and unambiguous outcome.

---

## 2. Priority Hierarchy Matrix (`suggested_action`, 7.8)

| Priority Level | Condition Category | Trigger Conditions | Suggested Action (`suggested_action`) | Description & Rationale |
| :---: | :--- | :--- | :--- | :--- |
| **Guard** | Missing Data | `temperature` and `humidity` both `None` | `unknown` | Insufficient core sensory data to evaluate comfort. |
| **1** | **Critical Mold Risk** | `safety.mold_risk == "high"` (exposure integral $\ge 60\%\cdot\text{h}$) | `dehumidify_or_heat` | Acute structural health risk. Requires active intervention. (Note: fast path from high RH leads at most to `MEDIUM`, so P1 triggers exclusively via the exposure integral). |
| **2** | **Critical Temperature** | `temp < min_critical_temp` or `temp > max_critical_temp` | `heating` / `cooling` | Severe thermal deviation requiring immediate climate control. |
| **3** | **Ventilation Advice** | `ventilation_advice == "ventilate"` (absolute humidity delta or CO₂ beyond threshold, modulated by presence D12) | `ventilate` | Air exchange recommended to purge moisture or CO₂. |
| **4** | **Optimal Comfort** | Temperature and humidity both present and within comfortable bands, and mold risk is `LOW` | `none` | Environment is within ideal comfort boundaries. |
| **5** | **Monitor / Standby** | All other normal or transitional states | `monitor` | Stable or transitional state requiring passive monitoring. |

---

## 3. Key Rules & Distinctions

- **`suggested_action` vs `AreaAdvice` (Rule D16):** `suggested_action` reflects the true environmental intent/need and is **not** suppressed by HVAC state (e.g. if heating is needed and room is cold, `suggested_action` is `"heating"` even if heating is already ON). In contrast, `AreaAdvice` (`AreaAdvice.heating`, etc.) suppresses active advice if the corresponding HVAC device is already ON (`HeatingState.ON`, etc.).
- **Presence Modulation (D12):** When `presence is True`, the CO₂ threshold for ventilation advice is multiplied by `0.8` (e.g., $1000 \times 0.8 = 800\text{ ppm}$). Presence does not alter scores, pillars, or alert priorities.
- **Mold Fast Path (D15):** RH > `mold_high` triggers a fast path to `MEDIUM` mold risk immediately, but HIGH risk requires reaching the exposure integral threshold ($\ge 60\%\cdot\text{h}$).
