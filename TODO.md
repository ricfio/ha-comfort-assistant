# Roadmap & Task Tracker (Comfort Integration)

This document outlines recommended tasks and future improvements for the **Comfort** Home Assistant custom integration, categorized and ordered by priority.

---

## 🔴 High Priority (Core Usability & Reliability)

- [x] **1. UI Configuration Flow (`config_flow.py`)**
  - **Description**: Implement a standard Home Assistant `config_flow` allowing users to set up and configure the integration (selecting/filtering areas, configuring thresholds, and linking weather/external sensors) directly through the UI (Settings -> Devices & Services) instead of relying solely on `configuration.yaml`.
  - **Impact**: Dramatically improves user onboarding and accessibility.

- [x] **2. Automated Test Suite (`tests/`)**
  - **Description**: Create a robust `tests/` directory using `pytest-homeassistant-custom-component`. Add unit tests for:
    - Psychrometric calculations (`psychrometrics.py`).
    - Evaluation rules and decision model (`engine.py`).
    - Coordinator state updates and entity registry mapping (`coordinator.py`).
  - **Impact**: Ensures long-term code correctness and prevents regressions during refactoring.

---

## 🟡 Medium Priority (Advanced Features & Diagnostics)

- [x] **3. Options Flow (`config_flow.py`)**
  - **Description**: Implement an options flow handler allowing users to modify temperature/humidity thresholds, toggle specific areas, or change external sensors dynamically after initial setup.
  - **Impact**: Eliminates the need to restart Home Assistant or manually edit configuration files when tuning comfort parameters.

- [x] **4. Diagnostics Support (`diagnostics.py`)**
  - **Description**: Implement Home Assistant diagnostics support (`async_get_config_entry_diagnostics`) to let users easily download anonymized state and configuration snapshots for troubleshooting and bug reporting.
  - **Impact**: Simplifies support and issue triage.

---

## 🟢 Low Priority (Polish & Enhancements)

- [ ] **5. Custom Services / Actions (`services.yaml`)**
  - **Description**: Register custom Home Assistant services (e.g., `comfort.force_refresh` or manual recalibration triggers).
  - **Impact**: Provides advanced automation hooks for power users.

---

## BACKLOG

- [ ] CONTROLS-MOVE: Spostare i sensori "Controlli" da "Indoor Comfort" a "Home"
- [ ] DERIVATIVES: Calcolare la derivata di temperatura, umiditá, co2, etc. per osservare le variazioni sulle rilevazioni ambientali cioé l'andamento dell'ultima finestra temporale?
- [ ] DEVICE-NAMES: Valutare nomi device localizzati o con il nome del raggruppamento (es. "Casa — Indoor Comfort"). Oggi i nomi device ("Indoor Comfort", "Outdoor Comfort", "Area X Comfort") sono stringhe letterali inglesi in `device_info`, non traducibili.
