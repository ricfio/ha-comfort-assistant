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

- [x] **5. Custom Services / Actions (`services.yaml`)**
  - **Description**: Register custom Home Assistant services (e.g., `comfort.force_refresh` or manual recalibration triggers).
  - **Impact**: Provides advanced automation hooks for power users.
  - **Note**: `comfort.force_refresh` implemented — forces an immediate recalculation on every active coordinator, bypassing the debounce cooldown (useful in automations that need fresh data right now, e.g. on arrival home). Manual recalibration triggers deferred until the thermal engine exposes calibration state.

---

## BACKLOG

- [ ] DERIV-TRENDS: Calcolare la derivata delle tre rilevazioni ambientali: temperatura, umiditá, co2, per osservare le variazioni cioé l'andamento dell'ultima finestra temporale
- [ ] DEVICE-NAMES: Valutare nomi device localizzati o con il nome del raggruppamento (es. "Casa — Indoor Comfort"). Oggi i nomi device ("Indoor Comfort", "Outdoor Comfort", "Area X Comfort") sono stringhe letterali inglesi in `device_info`, non traducibili.

---

## Appendix

### DERIV-TRENDS: Derivatives & Trends

**Utilità**: utile sia per l'utente sia per l'engine. Il rate of change di temperatura, umidità e CO₂ permette di rilevare non solo lo stato attuale, ma anche la sua evoluzione (es. CO₂ in rapida crescita → ventilare prima del superamento della soglia; temperatura in rapida diminuzione → possibile finestra aperta).

Home Assistant offre già `derivative` e `trend`, ma Comfort Assistant non dovrebbe dipenderne: il trend è parte del modello decisionale e deve quindi essere disponibile internamente all'engine.

**Implementazione**: il coordinator manterrà un buffer temporale limitato per area/metrica e calcolerà la pendenza tramite regressione lineare sulla finestra temporale, evitando la semplice differenza tra gli ultimi due campioni. La finestra dovrà essere configurabile per metrica, con valori predefiniti sensati.

Il calcolo dovrà gestire campionamento irregolare, dati insufficienti dopo il riavvio e sensori opzionali (es. CO₂ assente in alcune aree).

Il risultato interno dovrà fornire almeno:

- `slope`: variazione normalizzata per ora;
- `direction`: `rising`, `falling`, `stable`;
- affidabilità/dati sufficienti per determinare se il trend è utilizzabile.

**Esposizione HA**: gli stessi dati potranno essere esposti opzionalmente come sensori informativi (`temperature_trend`, `humidity_trend`, `co2_trend`), ma le entità HA saranno una proiezione del modello interno e non la fonte utilizzata dall'engine.

**Engine**: il trend sarà un input complementare a valore corrente, soglie e durata dell'esposizione, permettendo advice/alert predittivi.

**Conclusione**: implementare una singola pipeline interna di trend analysis, riutilizzata sia dall'engine sia dalle eventuali entità HA. Non utilizzare direttamente le piattaforme native `derivative`/`trend` come dipendenza dell'integrazione.
