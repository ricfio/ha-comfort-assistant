# Task: Integrazione Sensore CO₂ Opzionale per Area (`entities/area/co2.py`)

## 🎯 Obiettivo
Estendere la configurazione di ciascuna area dell'integrazione Comfort Assistant per supportare l'indicazione opzionale di un sensore di anidride carbonica (CO₂ in ppm), introducendo una nuova entità sensore dedicata (`ComfortAreaCo2Sensor`) e integrando i dati di CO₂ nella logica di valutazione della qualità dell'aria, negli avvisi (alerts) e nei suggerimenti di ventilazione.

---

## 🏗️ Architettura & Principi di Riferimento
1. **Estendibilità & Consistenza**: Seguire esattamente il pattern già adottato per il sensore finestra/porta (`window_sensor_entity_id`, `ComfortAreaWindowSensor`, step di configurazione guidata in `config_flow.py`, parsing in `helpers.py`, e gestione nello stato in `AreaComfortData`).
2. **Home Assistant Best Practices**: Utilizzare il device class corretto (`SensorDeviceClass.CARBON_DIOXIDE`), unità di misura (`CONCENTRATION_PARTS_PER_MILLION` / `ppm`), e categoria diagnostica/misurazione appropriata.
3. **Integrazione Decision Model**: Utilizzare i livelli di CO₂ per influenzare i consigli di ventilazione (`ventilation_advice`), gli avvisi (`alerts`) e le azioni suggerite (`actions`).

---

## 📂 Componenti da Modificare / Aggiungere

1. **Configurazione & Flow (`config_flow.py`, `helpers.py`, `translations/*.json`)**:
   - Aggiungere il campo opzionale `co2_sensor` (o `co2_sensor_entity_id`) nei flussi di configurazione e opzioni per ciascuna area.
   - Aggiornare `parse_area_config` in `helpers.py` e `async_get_target_areas` per estrarre il sensore CO₂.
   - Aggiornare i file di traduzione (`en.json`, `it.json`) con le relative etichette e descrizioni.

2. **Coordinator & Engine (`coordinator.py`, `engine.py`)**:
   - Aggiungere `co2_sensor_entity_id: str | None = None` e `co2_ppm: float | None = None` (oltre a metriche derivate di stato CO₂) nella dataclass `AreaComfortData`.
   - Nel coordinator, tracciare lo stato del sensore CO₂ (`async_track_state_change_event`) ed estrarre il valore numerico in ppm.
   - Integrare la valutazione della CO₂ nel motore decisionale (`engine.py`) o nelle regole di ventilazione/allerta.

3. **Nuova Entità Sensore (`custom_components/comfort/entities/area/co2.py`)**:
   - Creare `ComfortAreaCo2Sensor` ereditando da `ComfortAreaBaseSensor`.
   - Esporre il valore nativo (ppm) o lo stato descrittivo, insieme agli attributi di stato (`co2_ppm`, `source_entity`, `co2_status`).
   - Esportare la nuova entità in `custom_components/comfort/entities/area/__init__.py`, `entities/__init__.py` e registrarla in `sensor.py`.

---

## 🛠️ Attività Dettagliate da Eseguire

1. **Aggiornare Helpers e Config Flow**:
   - Modificare `parse_area_config` per leggere `co2_sensor` / `co2`.
   - Aggiungere lo step o campo `co2_sensor` nella configurazione area (step `area_co2` o integrazione nello step esistente / sequenziale delle aree).
2. **Estendere Coordinator & Dataclass**:
   - Aggiungere `co2_sensor_entity_id` e `co2_ppm` in `AreaComfortData`.
   - Inserire il tracking dello stato in `_setup_listeners` e `_async_update_data`.
3. **Implementare la Logica di Utilizzo della CO₂**:
   - Definire le soglie standard di qualità dell'aria per la CO₂ (es. Ottimale < 800 ppm, Accettabile 800-1000 ppm, Elevata 1000-1500 ppm, Critica > 1500 ppm).
   - Integrare il superamento delle soglie nella generazione di `ventilation_advice` (es. `open_windows` se CO₂ > 1000 ppm) e nei flag di `alerts` (`co2_high`).
4. **Creare l'Entità Sensore Area CO₂**:
   - Implementare `custom_components/comfort/entities/area/co2.py`.
   - Aggiornare registrazioni ed esportazioni in `entities/area/__init__.py` e `sensor.py`.
5. **Aggiornare Traduzioni e Test**:
   - Aggiornare `en.json` e `it.json`.
   - Scrivere test unitari dedicati in `tests/` per verificare la configurazione, l'aggiornamento dei dati tramite coordinator e il comportamento dell'entità CO₂.

---

## ✅ Criteri di Accettazione
- [ ] Ciascuna area può configurare opzionalmente un sensore di CO₂ tramite Config Flow / Options Flow.
- [ ] L'entità `ComfortAreaCo2Sensor` viene correttamente creata ed esposta per le aree con sensore CO₂ configurato.
- [ ] Il coordinator legge e aggiorna correttamente il livello di CO₂ in ppm.
- [ ] Il sistema utilizza la CO₂ per attivare avvisi e suggerimenti di ventilazione quando i livelli superano le soglie di sicurezza/comfort.
- [ ] Tutti i test (`make test`) e i controlli di qualità (`make lint`) passano con successo.
